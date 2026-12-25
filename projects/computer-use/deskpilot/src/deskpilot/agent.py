"""The loop: observe -> stream the plan -> run each line as it arrives -> observe again, until done.

Three ideas make it fast and safe:
1. Streaming execution. The first command runs while the model is still writing the second.
2. Stale-plan guard. After each action the screen is checked. If it changed, the elements are read again (~35 ms)
   and the next element command runs only if its id still means the same control: a Calculator display that
   updated keeps the plan going, a menu that renumbered the list does not. Pixel commands always re-plan.
3. Verified done. A `done` written in the same reply as actions is not trusted: the agent looks at the screen first
   and asks the model to confirm with what it now sees.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .act.executor import ExecutionError, Executor
from .act.override import NoOverride, Override
from .brain.model import Model, ModelError
from .brain.prompt import build_messages
from .commands import Command, CommandError, looks_like_command, parse, stream_lines
from .perception import Perceiver
from .record import NoRecorder
from .safety import SafetyGate
from .telemetry import Trace
from .types import Decision, Observation, StepResult, Verdict

ConfirmFn = Callable[[Command, Decision, Observation], bool]
AskFn = Callable[[str], "str | None"]


@dataclass
class RunResult:
    status: str                    # done | asked | stopped | max_steps | turn_limit | stuck | error
    summary: str
    steps: list[StepResult] = field(default_factory=list)
    turns: int = 0

    @property
    def ok(self) -> bool:
        return self.status == "done"


@dataclass
class _Turn:
    kind: str                      # continue | feedback | done | asked | stopped | max_steps | error
    text: str = ""
    acted: int = 0


def deny_all(cmd: Command, decision: Decision, obs: Observation) -> bool:
    return False


class Agent:
    def __init__(self, model: Model, perceiver: Perceiver, executor: Executor, gate: SafetyGate | None = None, *,
                 confirm: ConfirmFn = deny_all, ask: AskFn | None = None, override: Override | None = None,
                 refocus: Callable[[int], object] | None = None, trace: Trace | None = None, vision: bool = True,
                 max_steps: int = 25, max_turns: int = 40, post_action_s: float = 0.15, settle_s: float = 2.0,
                 on_event: Callable[..., None] | None = None, recorder: NoRecorder | None = None) -> None:
        self.model, self.perceiver, self.executor = model, perceiver, executor
        self.gate = gate or SafetyGate()
        self.confirm, self.ask = confirm, ask
        self.override = override or NoOverride()
        self.refocus = refocus or (lambda hwnd: None)
        self.trace = trace or Trace()
        self.vision, self.max_steps, self.max_turns = vision, max_steps, max_turns
        self.post_action_s, self.settle_s = post_action_s, settle_s
        self.on_event = on_event or (lambda kind, **data: None)
        self.recorder = recorder or NoRecorder()
        self.history: list[StepResult] = []
        self.turn = 0

    def _event(self, kind: str, **data) -> None:
        self.trace.event(kind, **data)
        self.on_event(kind, **data)

    # ------------------------------------------------------------------ run

    def run(self, task: str) -> RunResult:
        self.history = []
        feedback, idle_turns = "", 0
        self._event("task", task=task)
        for turn in range(1, self.max_turns + 1):
            if self.override.stopped.is_set():
                return self._result("stopped", "stopped by the user (Esc Esc)", turn - 1)
            self.override.wait_while_paused()
            self.turn = turn
            with self.trace.span("observe"):
                obs = self.perceiver.observe()
            for stage, ms in obs.timings_ms.items():
                self.trace.record(f"observe.{stage}", ms)
            self._event("observe", turn=turn, window=obs.window, elements=len(obs.elements),
                        ms=round(sum(obs.timings_ms.values()), 1), screen=obs.text(),
                        timings={k: round(v, 1) for k, v in obs.timings_ms.items()})
            self.recorder.observed(obs, self.perceiver.last_image, turn)
            messages = build_messages(task, obs, self.history, self.vision, feedback)
            outcome = self._turn(obs, messages)
            feedback = outcome.text if outcome.kind == "feedback" else ""
            idle_turns = idle_turns + 1 if outcome.acted == 0 and outcome.kind in {"feedback", "continue"} else 0
            if outcome.kind in {"done", "asked", "stopped", "max_steps", "error"}:
                return self._result(outcome.kind, outcome.text, turn)
            if idle_turns >= 4:
                return self._result("stuck", f"no progress in 4 turns; last problem: {feedback or 'none'}", turn)
        return self._result("turn_limit", f"reached {self.max_turns} turns", self.max_turns)

    def _result(self, status: str, summary: str, turns: int) -> RunResult:
        self._event("end", status=status, summary=summary, turns=turns, steps=len(self.history))
        return RunResult(status, summary, list(self.history), turns)

    # ------------------------------------------------------------------ one turn

    def _turn(self, obs: Observation, messages: list[dict]) -> _Turn:
        start = time.perf_counter()
        chunks = self.model.stream(messages)
        lines = stream_lines(chunks)
        acted, dirty, first, ignored = 0, False, True, ""
        said: list[str] = []
        try:
            for line in lines:
                said.append(line)
                self.trace.event("line", text=line)          # when each line arrived, to show the overlap
                if first:
                    self.trace.record("model.first_line", (time.perf_counter() - start) * 1000)
                    if getattr(self.model, "last_ttft_ms", None) is not None:
                        self.trace.record("model.ttft", self.model.last_ttft_ms)
                    first = False
                if not looks_like_command(line):
                    self._event("noise", line=line[:160])
                    ignored = ignored or line.strip()[:80]
                    continue
                try:
                    cmd = parse(line)
                except CommandError as e:
                    return _Turn("feedback", f"{line.strip()!r} is not valid: {e}", acted)

                if cmd.verb == "done":
                    if acted:
                        return _Turn("feedback", "you wrote done in the same reply as actions. Look at the screen "
                                                 "now: if the task is complete, reply with done again.", acted)
                    return _Turn("done", cmd.text or "done", acted)
                if cmd.verb == "ask":
                    return self._ask(cmd, obs, acted)
                if dirty and (cmd.target is not None or cmd.verb == "click_xy") and not self._still_means(cmd, obs):
                    self._event("replan", reason="screen changed; element ids may be stale", skipped=cmd.raw)
                    return _Turn("continue", acted=acted)
                if self.override.stopped.is_set():
                    return _Turn("stopped", "stopped by the user (Esc Esc)", acted)
                if self.override.wait_while_paused():
                    self._event("replan", reason="the user used the mouse or keyboard", skipped=cmd.raw)
                    return _Turn("continue", acted=acted)

                step = self._act(cmd, obs)
                if step.kind != "continue":
                    return _Turn(step.kind, step.text, acted)
                acted += 1
                if len(self.history) >= self.max_steps:
                    return _Turn("max_steps", f"reached {self.max_steps} actions", acted)
                if cmd.verb == "open":
                    self.perceiver.settle(self.settle_s)
                    self.recorder.acted(cmd.raw, None, self.turn)
                    return _Turn("continue", acted=acted)
                fresh = None                                   # a capture taken after this action, if any
                if cmd.verb != "wait":
                    time.sleep(self.post_action_s)
                    if not dirty:
                        dirty, fresh = self.perceiver.screen_changed(), self.perceiver.last_image
                        diff = getattr(self.perceiver.gate, "last_diff", None)
                        self.trace.event("screen", command=cmd.raw, changed=dirty,
                                         diff=None if diff is None else round(diff, 2))
                self.recorder.acted(cmd.raw, fresh, self.turn)
        except ModelError as e:
            return _Turn("error", str(e), acted)
        finally:
            lines.close()
            close = getattr(chunks, "close", None)
            if close:
                close()
            self.trace.record("model.stream", (time.perf_counter() - start) * 1000)
            self.trace.event("reply", lines=said)
        if first:
            return _Turn("feedback", "your reply was empty. Reply with commands, one per line.", acted)
        if acted == 0:
            return _Turn("feedback", f"your reply had no commands (it began {ignored!r}). Reply with commands only, "
                                     "one per line.", acted)
        if dirty:
            with self.trace.span("settle"):
                self.perceiver.settle(self.settle_s)
        return _Turn("continue", acted=acted)

    def _still_means(self, cmd: Command, obs: Observation) -> bool:
        """After the screen changed: does this id still point at the same thing? Re-reading the elements costs
        ~20 ms, far less than a model turn. A display that updated (a Calculator digit) keeps the plan going; a menu
        that opened and renumbered the list does not. Pixel commands always re-plan: nothing names their target."""
        if cmd.target is None:
            return False
        with self.trace.span("recheck"):
            _, fresh = self.perceiver.elements.read()
        old, new = obs.element(cmd.target), next((e for e in fresh if e.id == cmd.target), None)
        same = old is not None and new is not None and \
            (old.role, old.name, old.left, old.top, old.right, old.bottom) == \
            (new.role, new.name, new.left, new.top, new.right, new.bottom)
        if same:
            self.trace.event("recheck", command=cmd.raw, same=True)
        return same

    def _act(self, cmd: Command, obs: Observation) -> _Turn:
        with self.trace.span("gate"):
            decision = self.gate.judge(cmd, obs)
        if decision.verdict is Verdict.BLOCK:
            self._record(cmd, "block", False, decision.reason)
            return _Turn("feedback", f"{cmd.raw!r} was blocked: {decision.reason}. Choose another way or ask.")
        if decision.verdict is Verdict.CONFIRM:
            self._event("confirm", command=cmd.raw, reason=decision.reason)
            allowed = self.confirm(cmd, decision, obs)
            self.refocus(obs.hwnd)
            if not allowed:
                self._record(cmd, "declined", False, f"the user said no ({decision.reason})")
                return _Turn("feedback", f"the user declined {cmd.raw!r}. Ask them, or try another way.")
        start = time.perf_counter()
        try:
            note = self.executor.run(cmd, obs)
        except ExecutionError as e:
            self._record(cmd, decision.verdict.value, False, str(e), start)
            return _Turn("feedback", f"{cmd.raw!r} failed: {e}")
        self.trace.record(f"act.{cmd.verb}", (time.perf_counter() - start) * 1000)
        self._record(cmd, decision.verdict.value, True, note, start)
        return _Turn("continue")

    def _ask(self, cmd: Command, obs: Observation, acted: int) -> _Turn:
        question = cmd.text or ""
        self._event("ask", question=question)
        if self.ask is None:
            return _Turn("asked", question, acted)
        answer = self.ask(question)
        self.refocus(obs.hwnd)
        if not answer:
            return _Turn("asked", question, acted)
        self.history.append(StepResult(cmd.raw, "allow", True, f"the user answered: {answer}"))
        return _Turn("continue", acted=acted)

    def _record(self, cmd: Command, verdict: str, ok: bool, note: str, start: float | None = None) -> None:
        ms = (time.perf_counter() - start) * 1000 if start else 0.0
        self.history.append(StepResult(cmd.raw, verdict, ok, note, round(ms, 1)))
        self._event("step", command=cmd.raw, verdict=verdict, ok=ok, note=note, ms=round(ms, 1))
