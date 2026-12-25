# Build DeskPilot yourself

This guide rebuilds DeskPilot from an empty folder, one module at a time. Each step says why the piece exists, gives
the smallest version worth writing, and ends with a check you can run. Write the code yourself and look at the real
file only when you are stuck. The point is to understand every line.

You need Windows 10 or 11, Python 3.10 or later, and Ollama with one model (`ollama pull gemma4:e4b`). Plan on an
afternoon for steps 1–6 and an evening for steps 7–9.

```text
step  module                 you will understand
1     commands.py            why the model writes a tiny language, not JSON tool calls
2     types.py               what one "observation" of the screen is
3     perception/screen.py   fast capture, and how to know the screen changed
4     perception/elements.py the accessibility tree; DPI; why one cached call beats a walk
5     perception/marks.py    set-of-marks: tying pixels to ids for a vision model
6     brain/                 streaming from any OpenAI-compatible endpoint; hidden thinking
7     safety.py              a deterministic gate, tested rule by rule
8     act/                   real mouse and keyboard; a dry-run twin; the user override
9     agent.py               the loop: streaming execution, stale-plan guard, verified done
+     voice.py               push to talk with local Whisper
```

## Step 0: the folder

```powershell
mkdir deskpilot; cd deskpilot
python -m venv .venv; .venv\Scripts\activate
pip install httpx pillow numpy mss pynput uiautomation pytest
mkdir src\deskpilot, tests
```

Make a minimal `pyproject.toml` with `[project] name = "deskpilot"` and the `src` layout, then run
`pip install -e .`. From now on, `pytest` runs your tests.

## Step 1: the command language

**Why.** The model must tell you what to do. JSON tool calls arrive whole: you wait for the closing brace before you
can act. A line-based language lets you act on line 1 while the model writes line 2, and every line is small enough
to check on its own.

**Build.** Write `parse(line) -> Command`:

- `Command` is a frozen dataclass with fields `verb`, `target`, `text`, `x`, `y` and `amount`.
- Use `shlex.split` so quoted text survives: `type 7 "hello world"`.
- Start with three verbs: `click <id>`, `type "<text>"` and `done "<summary>"`.
- Raise `CommandError` with a message a model can act on, such as `click takes one element id: click 12`. These
  messages go back to the model, so write them for the model.

Then write `stream_lines(chunks)`. It takes text deltas such as `"cli"`, `"ck 1\nty"` and yields complete lines as
soon as each newline arrives.

**Check.**

```python
assert parse('type 7 "hi there"').text == "hi there"
assert list(stream_lines(["cli", "ck 1\nty", 'pe "a"\n'])) == ["click 1", 'type "a"']
```

Then add `key`, `scroll`, `open`, `wait`, `ask`, `double_click`, `right_click` and `click_xy`. Clamp what a model
could abuse: scroll at most 20, wait at most 10 s, text at most 2,000 characters.

## Step 2: plain data

**Why.** Every other layer passes these around. Keeping them free of platform code is what lets you test the whole
agent without a screen.

**Build.** Write two classes:

- `Element(id, role, name, left, top, right, bottom, enabled, focused, password, value)`, with a `center` property
  and a `line()` method that renders `[12] Button 'Save'`.
- `Observation(window, elements, width, height, image_png, scale)`, with a `text()` method the prompt will use.

**Check.** `print(Observation("Notepad", [Element(1, "Button", "Save", 0, 0, 80, 30)], 1920, 1080).text())`

## Step 3: seeing the screen

**Why.** Capture must be fast because it runs every turn. You also need to know when the screen changed (a menu
opened) and when it has settled (a page finished loading).

**Build.**

- `grab()` with `mss`. Convert BGRA to a PIL image with `Image.frombytes("RGB", size, bgra, "raw", "BGRX")`.
- `ChangeGate`. Shrink each frame to 96×54 grayscale and compare the mean absolute difference with the last frame.
  Above about 1.5 (on a 0–255 scale) means the screen changed. `settle()` polls until two frames in a row are quiet.

**Check.** Print `gate.changed(grab())` in a loop while you drag a window, then while you hold still. Time `grab()`:
it should take under 80 ms even at 4K.

## Step 4: the accessibility tree

**Why.** This is the step that matters most. A model guessing pixel coordinates misses. The OS already knows every
button, field and link, with its name and exact rectangle.

**Build it the slow way first.** Use `uiautomation.WalkControl(window)`. For each control, read `ControlTypeName`,
`Name` and `BoundingRectangle`, and keep the interactive ones. Time it on VS Code or a browser: hundreds of ms,
and often incomplete. Each property read is a separate cross-process COM call.

**Then the fast way.** Ask once, with everything cached:

```python
uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
cache = uia.CreateCacheRequest()
for pid in (30001, 30003, 30005, 30008, 30010, 30019):   # rect, type, name, focus, enabled, password
    cache.AddProperty(pid)
cond = ...   # OR of CreatePropertyCondition(30003, type) for the interactive types, AND IsOffscreen == False
found = window.Element.FindAllBuildCache(4, cond, cache)   # 4 = all descendants
```

Read `found.GetElement(i).CachedName` and the other cached properties without any further calls. Number the
elements in reading order: group them into rows of about 12 px, then sort each row left to right.

**The DPI trap.** On a 150 % display without `SetProcessDpiAwareness(2)`, UI Automation, the screenshot and the
mouse can each use a different coordinate space, and every click lands in the wrong place. Call it once, first
thing.

**Check.** Print the elements of the window you are in. Compare the time of the walk with the time of `FindAll`.
In our run, the walk took 700 ms and found 4 elements; `FindAll` found 197 in 140 ms.

## Step 5: set-of-marks

**Why.** A vision model sees the screenshot. Drawing each element's number on it ties what the model sees to an id
it can write.

**Build.** With PIL `ImageDraw`, draw a coloured box around each element and its number on a filled tag at the
top-left. Downscale the image to 1280 px wide before sending it. If you do, draw the labels bigger first so they
stay readable, and remember the `scale`: a pixel the model names must be multiplied back to a real screen pixel.

**Check.** Save the PNG and open it. Every number must sit on its control. If they are offset, go back to the DPI
trap in step 4.

## Step 6: the brain

**Why.** You want any model (local Ollama, NIM, OpenAI) behind one interface, streamed.

**Build.**

1. First look at the raw stream with `curl`. Ollama serves an OpenAI-compatible endpoint at
   `http://127.0.0.1:11434/v1/chat/completions`. With `"stream": true`, the reply comes back as
   `data: {"choices":[{"delta":{"content":"cli"}}]}` lines and ends with `data: [DONE]`.
2. Write `stream(messages)`. Use `httpx` streaming, yield each `delta.content`, and record the time to the first
   token.
3. Drop hidden reasoning:
   - Ignore the `reasoning` and `reasoning_content` fields.
   - Strip `<think>…</think>` from the content, including when a tag is split across chunks. Writing that filter is
     a good exercise; test it with `"<thi"` and `"nk>"` arriving in separate chunks.
4. Write the prompt:
   - The system message holds the grammar and a few rules ("use only the numbers listed now", "write done on its
     own").
   - The user message holds the task, the history with each result, the element list, and the image as a
     `data:image/png;base64,…` URL.

**The lesson we paid for.** With an image attached, `gemma4:e4b` starts thinking and took 77 s to the first
token. With `"reasoning_effort": "none"` it took 0.5 s. Measure your model before you blame your code.

**Check.** Send one real observation and print the reply. It should be command lines and nothing else.

## Step 7: the safety gate

**Why.** The model will eventually try something stupid. The gate is plain code, so it is instant and predictable.
Write the tests first.

**Build.** `judge(command, observation) -> allow | confirm | block`:

- **Block:**
  - An id that is not on screen, or a disabled element.
  - Typing into a password field, or text that looks like a secret.
  - The keys `shift+delete` and `ctrl+alt+delete`.
  - Pixels off screen.
- **Confirm:**
  - Clicks on elements whose names match delete, send, pay, submit, publish and the like.
  - Every pixel click.
  - `alt+f4`.
  - Typing into a terminal window.

Give it a policy: `risky` (the default), `all` or `none`. Blocked actions stay blocked under every policy.

**Check.** Write a parametrized test table, one row per rule. See `tests/test_safety.py`.

## Step 8: the hands

**Why.** Commands must become real input, and you need a twin that only prints, so you can test plans safely.

**Build.**

- `DesktopExecutor` with `pynput`:
  - Move the mouse to the element's centre, wait 30 ms (so the hover state lands), then click.
  - Turn `key ctrl+s` into press ctrl, press s, release in reverse order.
  - Turn `open "notepad"` into the Win key, typing the name, and Enter.
- `DryRunExecutor` returns `"would click 1745,1025"`.
- `Override`, the user wins:
  - A pynput mouse listener and a keyboard listener run in the background.
  - Real user movement (more than about 25 px) pauses the agent for 1.5 s.
  - Esc twice within a second stops the run.
  - The catch: your own injected clicks also reach the listeners. Before each injection, the executor calls
    `override.mine()`, and anything inside that 0.35 s window is ignored.

**Check.** `DryRunExecutor().run(parse("click 4"), obs)` prints the right point. Then click something harmless for
real.

## Step 9: the loop

**Why.** This is where the speed and the safety come from.

**Build** `Agent.run(task)`. Each turn:

1. Observe.
2. Build the messages.
3. For each line of the model's stream:
   - Parse it. On an error, end the turn and send the error as feedback.
   - `ask` and `done` end the turn.
   - Judge it with the gate. A block becomes feedback. A confirm calls the user, and then gives the focus back to
     the target window.
   - Execute it, and append the result to the history.
   - Wait 150 ms and check the change gate.
   - **Stale-plan guard:** if the screen changed, read the elements again before the next command that names an
     element. Run it only if that id still has the same role, name and rectangle; otherwise end the turn and
     observe again. Pixel commands always re-plan. Keys and typing without an id can still run.
     The first version re-planned on any change. In Calculator every digit changes the display, so it ran one
     click per turn and the model lost count. Comparing the element costs ~35 ms; a model turn costs a second.
4. **Verified done:** a `done` that arrives after actions in the same reply becomes feedback ("look at the screen
   now; if complete, reply done again").
5. **Stuck detection:** four turns in a row without an action ends the run.

**Check, without a desktop.** Use a `ScriptedModel` that replays fixed replies, a `FakeScreen` whose `bump()`
changes the image, and the `DryRunExecutor`. Then write tests for:

- A plan that runs, followed by `done` on a fresh look.
- A `done` in the same reply as actions, which must cost one extra turn.
- The first command running before the stream ends.
- A screen change that stops `click 2` from running.
- A declined confirm, which reaches the model as feedback.

See `tests/test_agent.py`.

**Check, live.** Run `deskpilot run "Open Notepad and type: hello" --dry-run` first, then without `--dry-run`.
Read the JSONL trace in `runs/`: what the agent saw, what the model said, and each timing.

## Bonus: voice

Record from the mic with `sounddevice` at 16 kHz mono, stop on Enter, and transcribe with
`faster_whisper.WhisperModel("base.en", compute_type="int8")` with `vad_filter=True`. The audio never leaves the
machine.

## Go further

Each of these is a good next commit:

1. Partial transcripts. Start planning while the user is still talking.
2. Element diffing. Keep ids stable across turns when the same control is still there, so fewer plans go stale.
3. Accessibility on macOS (the AX API) and Linux (AT-SPI), so pixel mode stops being the fallback.
4. A small eval: twenty scripted tasks on Notepad and Calculator, scored on done, steps and time, run against each
   model.
