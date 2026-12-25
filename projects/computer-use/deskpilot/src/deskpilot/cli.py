"""deskpilot run | elements | bench | doctor"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

from . import __version__
from .act import winapi
from .config import Settings

COLORS = {"step": "\033[32m", "confirm": "\033[33m", "replan": "\033[36m", "noise": "\033[90m", "end": "\033[1m"}
RESET = "\033[0m"


def _use_color() -> None:
    """Colour only on a real terminal (Windows: switch the console to VT mode); plain text in logs and pipes."""
    global RESET
    if sys.stdout.isatty():
        if sys.platform == "win32":
            import os
            os.system("")
        return
    RESET = ""
    for k in COLORS:
        COLORS[k] = ""


def _print_event(kind: str, **d) -> None:
    c = COLORS.get(kind, "")
    if kind == "observe":
        print(f"{c}[turn {d['turn']}] {d['window'][:60]!r}: {d['elements']} elements ({d['ms']} ms){RESET}")
    elif kind == "step":
        mark = "ok " if d["ok"] else "-- "
        print(f"{c if d['ok'] else COLORS['confirm']}  {mark}{d['command']}   {d['note']} ({d['ms']} ms){RESET}")
    elif kind == "confirm":
        print(f"{c}  ?? {d['command']}: {d['reason']}{RESET}")
    elif kind == "replan":
        print(f"{c}  ~~ re-plan: {d['reason']} (skipped {d['skipped']}){RESET}")
    elif kind == "noise":
        print(f"{c}  .. ignored: {d['line']}{RESET}")
    elif kind == "ask":
        print(f"{COLORS['confirm']}  model asks: {d['question']}{RESET}")
    elif kind == "end":
        print(f"{c}{d['status'].upper()}: {d['summary']}  ({d['steps']} actions, {d['turns']} turns){RESET}")


def _confirm(cmd, decision, obs) -> bool:
    text = f"{cmd.raw}\n\nWhy this needs you: {decision.reason}\nWindow: {obs.window}"
    answer = winapi.confirm_box(text)
    if answer is None:
        answer = input(f"  allow {cmd.raw!r}? ({decision.reason}) [y/N] ").strip().lower() == "y"
    return answer


def _hand_back_focus() -> None:
    """The run starts in a terminal; the task is about the window the user was in before it."""
    target = winapi.previous_window(winapi.foreground())
    if target:
        winapi.focus(target)
        time.sleep(0.3)


def _build(args, settings: Settings):
    from .act import DesktopExecutor, DryRunExecutor, NoOverride, Override
    from .brain import OpenAICompatible
    from .perception import MssScreen, Perceiver, default_elements

    model = OpenAICompatible(args.base_url or settings.base_url, args.model or settings.model,
                             settings.api_key, max_tokens=args.max_tokens,
                             reasoning_effort=settings.reasoning if args.reasoning is None else args.reasoning)
    vision = settings.vision and not args.no_vision
    perceiver = Perceiver(MssScreen(), default_elements(), vision=vision)
    if args.dry_run:
        override, executor = NoOverride(), DryRunExecutor()
    else:
        override = Override().start()
        executor = DesktopExecutor(on_action=override.mine)
    return model, perceiver, executor, override, vision


def cmd_run(args) -> int:
    from .agent import Agent
    from .safety import SafetyGate
    from .telemetry import Trace

    settings = Settings.from_env()
    voice = None
    if args.voice:
        from .voice import PushToTalk
        voice = PushToTalk(settings.whisper_model)
    task = args.task
    if not task and voice:
        task = voice.listen("Say the task.")
        print(f"heard: {task!r} ({voice.last_timings.get('transcribe_ms', 0):.0f} ms to transcribe)")
    if not task:
        print("no task given", file=sys.stderr)
        return 2

    def ask(question: str) -> str:
        if voice:
            return voice.listen(f"The agent asks: {question}")
        return input("  answer (empty to stop): ").strip()

    model, perceiver, executor, override, vision = _build(args, settings)
    trace = Trace(Path(args.record or settings.runs_dir))
    recorder = None
    if args.record:
        from .record import Recorder
        recorder = Recorder(Path(args.record), trace.now_ms, perceiver.screen.grab)
    agent = Agent(model, perceiver, executor, SafetyGate(args.confirm or settings.confirm, args.allow_shell),
                  confirm=_confirm, ask=ask, override=override, refocus=winapi.focus, trace=trace, vision=vision,
                  max_steps=args.max_steps or settings.max_steps,
                  max_turns=args.turns or (1 if args.dry_run else 40), on_event=_print_event, recorder=recorder)
    print(f"deskpilot {__version__}: model {model.model} at {model.base_url}; vision {'on' if vision else 'off'}; "
          f"{'DRY RUN' if args.dry_run else 'move the mouse to pause, Esc Esc to stop'}")
    if not args.here:
        _hand_back_focus()
    try:
        result = agent.run(task)
    except KeyboardInterrupt:
        print("\ninterrupted")
        return 130
    finally:
        override.stop()
        if recorder:
            recorder.close()
    print("\n" + trace.summary())
    if trace.path:
        print(f"trace: {trace.path}")
    if recorder:
        print(f"frames: {recorder.count} in {args.record} (the working window only)")
    if args.dry_run:
        return 0 if result.status in {"done", "turn_limit"} else 1
    return 0 if result.ok else 1


def cmd_elements(args) -> int:
    from .perception import MssScreen, Perceiver, default_elements

    if not args.here:
        _hand_back_focus()
    perceiver = Perceiver(MssScreen(), default_elements(), vision=True)
    obs = perceiver.observe()
    print(obs.text())
    print("timings ms: " + ", ".join(f"{k} {v:.0f}" for k, v in obs.timings_ms.items()))
    if args.out and obs.image_png:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_bytes(obs.image_png)
        print(f"marked screenshot: {args.out}")
    return 0


def cmd_bench(args) -> int:
    """Offline: what the pipeline itself costs per command, with the model and the desktop taken out."""
    from .act import DryRunExecutor
    from .agent import Agent
    from .brain import ScriptedModel
    from .perception import Perceiver
    from .telemetry import Trace
    from .testing import FakeElements, FakeScreen, sample_elements

    lines = "\n".join(["click 1", "type 3 \"hello world\"", "key ctrl+s", "scroll down 2"] * (args.n // 4))
    per_command = []
    for _ in range(args.rounds):
        model = ScriptedModel([lines, 'done "bench"'], chunk=5)
        agent = Agent(model, Perceiver(FakeScreen(), FakeElements(elements=sample_elements(80)), vision=False),
                      DryRunExecutor(), trace=Trace(), vision=False, max_steps=10_000, post_action_s=0)
        start = time.perf_counter()
        agent.run("bench")
        per_command.append((time.perf_counter() - start) * 1000 / max(1, len(agent.history)))
    print(f"pipeline overhead per command (parse + gate + dispatch, 87 elements): "
          f"p50 {statistics.median(per_command):.3f} ms over {args.rounds} rounds of {args.n} commands")
    if args.live:
        from .perception import MssScreen, default_elements
        perceiver = Perceiver(MssScreen(), default_elements(), vision=True)
        rows: dict[str, list[float]] = {}
        for _ in range(args.live):
            for k, v in perceiver.observe().timings_ms.items():
                rows.setdefault(k, []).append(v)
        for k, v in rows.items():
            print(f"live {k:9s} p50 {statistics.median(v):7.1f} ms   max {max(v):7.1f} ms   (n={len(v)})")
    return 0


def cmd_doctor(args) -> int:
    settings = Settings.from_env()
    ok = True

    def check(name: str, fn) -> None:
        nonlocal ok
        try:
            detail = fn()
            print(f"  ok    {name}: {detail}")
        except Exception as e:  # noqa: BLE001 - a doctor reports every failure
            ok = False
            print(f"  FAIL  {name}: {type(e).__name__}: {e}")

    def capture():
        from .perception import MssScreen
        s = MssScreen()
        t = time.perf_counter()
        img = s.grab()
        return f"{img.width}x{img.height} in {(time.perf_counter() - t) * 1000:.0f} ms"

    def elements():
        from .perception import WindowsUIA, default_elements
        e = default_elements()
        if not isinstance(e, WindowsUIA):
            return "no accessibility tree on this platform: pixel mode (vision model needed)"
        t = time.perf_counter()
        window, found = e.read()
        return f"{len(found)} elements in {window[:40]!r} in {(time.perf_counter() - t) * 1000:.0f} ms"

    def inputs():
        from pynput import keyboard, mouse  # noqa: F401
        return "pynput ready"

    def model():
        import httpx
        base = args.base_url or settings.base_url
        name = args.model or settings.model
        headers = {"Authorization": f"Bearer {settings.api_key}"} if settings.api_key else {}
        r = httpx.get(base.rstrip("/") + "/models", headers=headers, timeout=8)
        r.raise_for_status()
        ids = [m.get("id") for m in r.json().get("data", [])]
        if name not in ids:
            raise RuntimeError(f"{name!r} not served at {base}; available: {', '.join(map(str, ids[:8]))}")
        return f"{name} at {base}"

    def voice():
        import faster_whisper  # noqa: F401
        import sounddevice as sd
        return f"microphone: {sd.query_devices(kind='input')['name']}"

    print(f"deskpilot {__version__} on {sys.platform}, Python {sys.version.split()[0]}")
    for name, fn in (("screen capture", capture), ("accessibility", elements), ("mouse/keyboard", inputs),
                     ("model", model), ("voice (optional)", voice)):
        check(name, fn)
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    _use_color()
    winapi.make_dpi_aware()
    p = argparse.ArgumentParser(prog="deskpilot", description="A voice-and-screen agent for your desktop.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="do a task on the desktop")
    r.add_argument("task", nargs="?", help="what to do (or --voice)")
    r.add_argument("--voice", action="store_true", help="say the task (push to talk)")
    r.add_argument("--dry-run", action="store_true", help="plan one turn, act on nothing")
    r.add_argument("--model")
    r.add_argument("--base-url")
    r.add_argument("--max-tokens", type=int, default=512)
    r.add_argument("--reasoning", help="reasoning_effort to send (none|low|medium|high); empty string sends none")
    r.add_argument("--confirm", choices=["risky", "all", "none"])
    r.add_argument("--allow-shell", action="store_true", help="do not confirm typing into terminals")
    r.add_argument("--max-steps", type=int)
    r.add_argument("--turns", type=int)
    r.add_argument("--no-vision", action="store_true", help="send the element list only (text models)")
    r.add_argument("--here", action="store_true", help="work in the current window, not the one behind the terminal")
    r.add_argument("--record", metavar="DIR",
                   help="save each frame the agent saw (the working window only) and the trace into DIR")
    r.set_defaults(fn=cmd_run)

    e = sub.add_parser("elements", help="print what the agent sees now")
    e.add_argument("--out", default="runs/elements.png")
    e.add_argument("--here", action="store_true")
    e.set_defaults(fn=cmd_elements)

    b = sub.add_parser("bench", help="measure the pipeline's own overhead")
    b.add_argument("--n", type=int, default=200)
    b.add_argument("--rounds", type=int, default=5)
    b.add_argument("--live", type=int, default=0, help="also time N real observations of this screen")
    b.set_defaults(fn=cmd_bench)

    d = sub.add_parser("doctor", help="check this machine")
    d.add_argument("--model")
    d.add_argument("--base-url")
    d.set_defaults(fn=cmd_doctor)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
