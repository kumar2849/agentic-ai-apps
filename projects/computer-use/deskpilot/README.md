# DeskPilot

[![CI](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml/badge.svg)](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml)
[![Platform: Windows](https://img.shields.io/badge/platform-Windows-0078D6.svg)](#limits)
[![Models: any OpenAI-compatible](https://img.shields.io/badge/models-Ollama%20%7C%20NIM%20%7C%20OpenAI-555.svg)](#models)

**A voice-and-screen agent that operates your desktop.** Say or type a task; DeskPilot reads the screen through the
OS accessibility tree, asks any OpenAI-compatible model for a plan, and runs each command **while the model is
still writing the next one**. Every command passes a safety gate first, and the moment you touch the mouse, the
agent pauses.

![DeskPilot doing 12 x 7 in Calculator: the model writes a command, the agent checks it, clicks, and looks again](docs/how-it-works.gif)

**[Watch the full explainer (93 s, MP4)](https://github.com/kumar2849/agentic-ai-apps/releases/download/deskpilot-v0.2.0/deskpilot-explainer.mp4)**:
one real run, slowed down so you can follow it. What the agent sees, what the model gets, why each click is allowed,
and how it checks "done" before it believes it. The video was rendered in code from that run's `--record` frames and
trace; every number in it is measured, and no video model was used.

```text
> deskpilot run "Open Notepad and type this line: Hello from DeskPilot"
[turn 1] 'Visual Studio Code': 150 elements (340 ms)
  ok open "notepad"                     launched 'notepad' from Start
[turn 2] 'Untitled - Notepad': 23 elements (221 ms)
  ok type 23 "Hello from DeskPilot"     typed 20 characters
  ok key enter                          pressed enter
[turn 3] '*Hello fr - Notepad': 22 elements (176 ms)
DONE: Notepad was opened and the specified line was typed.  (3 actions, 3 turns, 6.5 s)
```

That run is real. It came from a free local model (`gemma4:e4b` on Ollama) on a 4K Windows 11 screen, with the model
partly on CPU.

## Why it is built this way

Voice computer-use agents became the hot topic of December 2026, and several open-source clones followed. They share
four ideas, and DeskPilot implements each in a few hundred readable lines:

| Idea | What it fixes | Where |
|---|---|---|
| **Accessibility tree + set-of-marks** | Models are bad at guessing pixel coordinates. Real buttons with names and rectangles turn "where is Save?" into `click 12`. Even a text-only model can drive the desktop. | [`perception/`](src/deskpilot/perception) |
| **A tiny line-based command language** | Each line is a complete, checkable action, so it can run the moment its newline arrives. | [`commands.py`](src/deskpilot/commands.py) |
| **Streaming execution + stale-plan guard** | The first click happens while the model is still writing. If the screen changes, the elements are read again (~35 ms) and the plan goes on only while each id still means the same control; otherwise the agent looks again. | [`agent.py`](src/deskpilot/agent.py) |
| **Deterministic safety gate + user override** | Risky actions need a yes; secrets and password fields are never typed. Move the mouse to pause; press Esc twice to stop. | [`safety.py`](src/deskpilot/safety.py), [`act/override.py`](src/deskpilot/act/override.py) |

## How it works

![How DeskPilot works: who talks to whom, one real lap of the loop, and what the safety gate decides](docs/architecture.gif)

[Still image (PNG)](docs/architecture.png)

<details>
<summary>The same loop as a Mermaid diagram (editable)</summary>

```mermaid
flowchart LR
    V[Voice: push to talk<br/>faster-whisper, local] --> T[Task]
    T --> O
    subgraph Loop[one turn]
        O[Observe<br/>screen capture + UIA elements<br/>+ numbered marks] --> M[Model streams<br/>commands, one per line]
        M -->|each line as it lands| P[Parse]
        P --> G{Safety gate}
        G -->|allow| A[Act<br/>mouse / keyboard]
        G -->|confirm| U[You: yes / no]
        U -->|yes| A
        G -->|block| F[Feedback to model]
        A --> C{Screen changed?}
        C -->|no| M
        C -->|yes| R{Same control<br/>behind the next id?}
        R -->|yes| M
        R -->|no: ids are stale| O
    end
    M -->|done| D[Verify on a fresh look] --> E[Done]
    X[You move the mouse / Esc Esc] -.pause / stop.-> A
```

</details>

Each turn:

1. **Observe.** Capture the screen (mss). Read every interactive element of the active window in one cached UI
   Automation call. Draw each element's number on a downscaled screenshot.
2. **Plan.** Send the task, the history of actions and their results, the numbered element list, and the marked
   screenshot (optional). The model replies in the command language.
3. **Act, line by line.** As each line completes:
   - Parse it. An invalid line goes back to the model with the reason.
   - Run it through the safety gate.
   - Execute it.
   - Check the screen. If the screen changed, stop before the next command that points at an element, and observe
     again.
4. **Verify.** A `done` written in the same reply as actions is not trusted. The agent looks again, and the model
   must confirm the result from what it now sees.

## The command language

```text
click 12            double_click 12          right_click 12
type 7 "hello"      type "into the focused element"
key ctrl+s          scroll down 3            open "notepad"   open "https://example.com"
click_xy 640 380    (pixel fallback, always confirmed)
wait 1.5            ask "Which file?"        done "Saved the note"
```

## Quick start (Windows)

```powershell
git clone https://github.com/kumar2849/agentic-ai-apps
cd agentic-ai-apps/projects/computer-use/deskpilot
python -m venv .venv; .venv\Scripts\activate
pip install -e ".[voice,dev]"

ollama pull gemma4:e4b            # free, local; or point .env at any OpenAI-compatible endpoint
copy .env.example .env

deskpilot doctor                  # checks capture, accessibility, input, model, microphone
deskpilot elements                # prints what the agent sees; saves runs/elements.png with the marks
deskpilot run "Open Notepad and type: hello" --dry-run    # plan one turn, touch nothing
deskpilot run "Open Notepad and type: hello"
deskpilot run --voice             # push to talk
```

Run the agent from a terminal. It starts in the window you used before the terminal (`--here` keeps it in the
terminal's window). Every run writes a JSONL trace to `runs/`: what the agent saw, what the model said, and each
action and its timing. `--record DIR` also keeps every frame the agent saw, cropped to the window it works in (never
the rest of the desktop), with the element boxes, on the trace's clock. That is how the explainer video was made.

### Models

Use any endpoint that speaks `/v1/chat/completions` with streaming. Set `DESKPILOT_BASE_URL`, `DESKPILOT_MODEL` and
`DESKPILOT_API_KEY` in `.env` (see `.env.example`):

| Endpoint | Notes |
|---|---|
| Ollama (default) | `gemma4:e4b` sees images. Keep `DESKPILOT_REASONING=none`: with thinking on, the first token took over 60 s; with it off, 0.5 s. |
| NVIDIA NIM | `nvidia/nemotron-3.5-super-vl-120b-a12b` (vision). Free tier key from build.nvidia.com. |
| OpenAI, OpenRouter, vLLM, LM Studio | Same three variables. Leave `DESKPILOT_REASONING` empty if the endpoint rejects it. |
| Any text-only model | `--no-vision`: the numbered element list alone is enough for most tasks. |

## Measured latency

Measured on Windows 11, a 3840×2160 screen at 150 % scaling, and `gemma4:e4b` on Ollama with the GPU shared, 67 % of
the model on CPU. Reproduce with `deskpilot bench --live 5` and the trace of any run.

| Stage | Time |
|---|---|
| Screen capture (4K) | 48–68 ms |
| Accessibility elements (one cached `FindAll`, ~150–200 elements) | 77–164 ms |
| Set-of-marks image | 85–112 ms |
| Model time to first token (thinking off) | 0.56–0.80 s |
| First complete command line | 0.86–0.95 s |
| Parse + gate + dispatch, per command (offline bench) | ≈ 2 ms |
| Whole task above: open Notepad, type, verify | 6.5 s |

The first version read the accessibility tree node by node from Python, which costs one COM round trip per property
per node. It took 700 ms and found 4 elements in VS Code. One `FindAllBuildCache` call returns ~200 elements with
every property cached in about 150 ms. That change is in
[`perception/elements.py`](src/deskpilot/perception/elements.py).

## Safety

The gate is plain code, not a model, so it is fast and predictable. Read it in
[`safety.py`](src/deskpilot/safety.py); every rule has a test in [`tests/test_safety.py`](tests/test_safety.py).

- **Blocked:**
  - Elements no longer on screen, and disabled elements.
  - Typing into password fields, and text that looks like a secret (`api_key=`, private keys).
  - The keys `shift+delete`, `ctrl+alt+delete`, `win+l` and `win+x`.
  - Pixels outside the screen.
- **Confirmed** (a topmost Yes/No box):
  - Clicks on elements named delete, send, pay, submit, publish, install and the like.
  - Every pixel click.
  - The keys `alt+f4` and `ctrl+w`.
  - Typing into terminals.
  - Opening shells or regedit.
  - `--confirm all` asks before every action; `--confirm none` asks never (blocked actions stay blocked).
- **The user wins:**
  - Moving the mouse pauses the agent until you stop; the next turn observes the screen again.
  - Pressing Esc twice stops the run.
  - The agent's own injected input is ignored by these watchers.

## Limits

- **Windows first.** The accessibility reader is Windows UI Automation. On macOS and Linux, DeskPilot falls back to
  pixel mode: no element list, so it needs a vision model, and every click is confirmed. That mode is untested so
  far.
- `open "app"` uses the Windows Start search, so the app's display name must match your Windows language.
- Small local models misread busy screens. The guard rails (verified done, stale-plan guard, feedback on errors)
  catch many mistakes, but they cannot make a weak model smart. Use `--dry-run` to see a plan before trusting it.
  Measured on "In Calculator, compute 12 times 7": `gemma4:e4b` clicked One for "12" and never got 84 in 12
  actions; `gemma4:26b` (also local) did it in one turn of 5 clicks plus a verifying look.
- Some apps expose little to accessibility (games, canvas apps, some Electron apps until a screen reader is
  detected). There, the screenshot and `click_xy` are the fallback.

## Project layout

```text
src/deskpilot/
  commands.py          the command language: parse one line, stream lines out of model deltas
  types.py             Element, Observation, Decision, StepResult (plain data)
  perception/          screen.py (capture, change gate) · elements.py (UIA) · marks.py (set-of-marks)
  brain/               prompt.py (what the model is told) · model.py (OpenAI-compatible streaming)
  safety.py            the gate: allow / confirm / block
  act/                 executor.py (pynput) · override.py (user wins) · winapi.py (DPI, focus, confirm box)
  agent.py             the loop
  voice.py             push to talk, local transcription
  telemetry.py         per-stage timings, JSONL traces
  testing.py           a fake screen and element tree, for tests and the bench
  cli.py               run · elements · bench · doctor
tests/                 the whole loop runs against a fake screen and a scripted model, no desktop needed
```

## Build it yourself

[BUILD_IT_YOURSELF.md](BUILD_IT_YOURSELF.md) rebuilds DeskPilot from an empty folder in nine steps. Each step adds
one module, explains why it exists, and ends with a check you can run.

## License

Apache-2.0
