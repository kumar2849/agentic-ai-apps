# Build Scam Checker yourself

This guide rebuilds Scam Checker from an empty folder, one module at a time. Each step says why the piece exists, gives
the smallest version worth writing, and ends with a check you can run. Write the code yourself and look at the real file
only when you are stuck.

You need Python 3.10 or later and Ollama with one model (`ollama pull gemma4:e4b`). Plan on an afternoon.

```text
step  module          you will understand
1     transcript.py   what one "turn" of a call is
2     tactics.py      splitting a vague question into nine small, answerable ones
3     evidence.py     never believing a model that cannot show its source
4     model.py        one client for every OpenAI-compatible endpoint, and a fake one for tests
5     spotter.py      a prompt with one narrow job, and why a label is part of the prompt
6     tactics.py      rules on combinations, tested exhaustively
7     checker.py      the loop: one turn in, one decision out
8     evaluate.py     a fair test: practice calls, a freeze, held-out calls, a serious baseline
+     listen.py       speech to turns with local Whisper
```

## Step 0: the folder

```bash
mkdir scam-checker && cd scam-checker
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install httpx pytest
mkdir -p src/scam_checker tests cases
```

Make a minimal `pyproject.toml` with `[project] name = "scam-checker"` and the `src` layout, then run
`pip install -e .`.

## Step 1: turns

**Why.** The checker must work during the call, so its unit is one thing somebody said, not a whole transcript.

**Build.** A frozen dataclass `Turn(speaker, text)` with two speakers, `"caller"` and `"you"`. Then `parse(text)`, which
reads lines such as `Caller: ...` and `Me: ...`. A line with no known label belongs to the caller, so a pasted SMS works
without any markup.

**Check.** `parse("You won a prize!")` gives one caller turn. So does `parse("Note: pay the tax first")`: "Note" is not a
speaker.

## Step 2: name the moves

**Why.** "Is this a scam?" is one big question with a hidden answer. You cannot check it, and you cannot see why it
changed. "Did the caller just ask for a code?" is small, and the answer is in the words.

**Build.** A dictionary of moves. Each has an id, a label for people and a definition for the model. Start with four:

| id | what it means |
|---|---|
| `official` | says they are police, a bank, a government office |
| `accuses` | says you are linked to a crime |
| `isolates` | tells you to keep it secret or stay on the line |
| `wants_money` | asks you to send money to an account they give |

**Check.** Read three real scam reports. Can you name every step of each with your list? Add a move when you cannot.
The finished project has nine.

## Step 3: evidence, or it did not happen

**Why.** Models invent. A warning that quotes something the caller never said is worse than no warning. Copying is easy
to check, so make the model copy.

**Build.**

- `read_claims(reply)`. The model answers with lines such as `isolates | Do not tell your family`. Parse them
  leniently: bullets, numbering and quotation marks are fine. Ignore any id you do not know.
- `was_said(quote, heard)`. Lowercase both, split into words, and look for the quote as a run of whole words.
- `split_claims(claims, heard)`. Return two lists: proven and thrown out. `heard` is only the newest turn.

**Watch out for Hindi.** Python's `\w` drops vowel signs, so `फोन` breaks apart. Keep a character when
`unicodedata.category(ch)` starts with `L`, `M` or `N`.

**Check.**

```python
assert was_said("do not tell your family", "Do NOT tell your family!")
assert not was_said("we will arrest you", "Hello, good morning.")
```

## Step 4: the model client

**Why.** Every provider speaks the same chat format, so one small class covers Ollama, NIM, OpenAI and the rest. A fake
with the same method lets you test everything else in milliseconds, offline.

**Build.** `OpenAICompatible(base_url, model, api_key).ask(system, user) -> str`, with temperature 0. Then
`ScriptedModel(fn)`, whose `ask` returns `fn(user)`.

**Check.** Test the real client without a network by passing `httpx.MockTransport`.

## Step 5: the spotter

**Why.** This is the only place a model is used, so keep its job narrow: name the moves in the newest line and copy the
words. It is never asked for a verdict.

**Build.** The system prompt lists the moves, says to look only at the line marked `NEW`, and asks for
`tactic | exact words`, or `none`. The user prompt holds the last six turns, with the newest marked `NEW`. A short window
means a one-hour call costs the same per turn as a one-minute one.

**Then learn what this project learned the slow way.** Three versions of the "easy money" move, tried on 24 genuine sales
calls and 12 prize scams from the training split, with `gemma4:e4b`:

| label and definition | fires on genuine sales calls | fires on prize scams |
|---|---|---|
| `promises`: a prize, refund, guaranteed profit... | 13 of 24 | 12 of 12 |
| `prize_or_profit`: the same, plus "a discount is not this" | 19 of 24 | 12 of 12 |
| `you_won`: money or a gift is waiting for them | **1 of 24** | 12 of 12 |

A salesperson does promise things, so a small model matched the word `promises` to every discount. Telling it what *not*
to do made it worse. A better name fixed it. **The label is part of the prompt.**

One more trick: give harmless things a box of their own. `sells` and `own_channel` are in the prompt only so that a
discount has somewhere to go, and the code throws them away. On the same two training samples, removing the boxes raised
needless CAREFUL notes on genuine calls from 1 to 8, and from 1 to 10, out of 40.

**Check.** Print the raw replies for ten turns and read them. Do this before you look at any score.

## Step 6: rules

**Why.** One move proves little. A real bank says "your card is blocked". A real driver asks for a code. Combinations are
what give a scam away, and combinations are plain logic, so no model is needed.

**Build.** `judge(found) -> (level, reason)`, with levels `OK < CAREFUL < SCAM`. Start with two rules:

- fear (`accuses` or `threatens`) plus `isolates` is SCAM
- a demand (money, secret or control) plus fear is SCAM

A demand alone is CAREFUL.

**Check.** There are only 512 combinations of nine moves, so test a property on all of them: adding a move never lowers
the level. This test catches rules written in the wrong order.

## Step 7: the loop

**Build.** `Checker.hear(turn)`:

1. Add the turn. If you said it, stop there: your own words are never evidence, and cost no model call.
2. Ask the spotter, then keep only the proven claims.
3. Judge all moves seen so far. The level can go up during a call, never down.
4. Return what is new, what was thrown out, the level, and whether it just went up. That is the moment to warn.

The advice shown with a warning is fixed text in `advice.py`. A model never writes it.

**Check.** With `ScriptedModel`, play a four-turn fake arrest call. The SCAM warning must come before the turn that asks
for money.

## Step 8: a test you can lose

**Why.** Prompts tuned on the calls you score will look brilliant and mean nothing.

**Build.**

1. Write your own calls **before** the prompt exists. Make half of them genuine and hard: a real police officer, a real
   bank, a real courier asking for a code.
2. Tune only on practice calls and on the training split of a public dataset.
3. Commit. Now the prompt and rules are frozen.
4. Run the held-out calls once, and publish what comes out.
5. Compare with the simplest thing that could work: the same model, asked "SCAM or SAFE?" after every turn. **Write that
   prompt with care.** Our first version flagged 27 of 40 genuine training calls. One added paragraph saying what genuine
   calls look like cut that to 1 of 40. Beating the careless version would have proved nothing.

**Check.** `scam-checker eval cases/practice.txt`, and read every miss.

## Extra: speech

`listen.py` turns audio into turns with faster-whisper, on your computer. For a file, Whisper's segments are the turns.
For the microphone, group 0.1 s blocks and end a turn after 0.7 s of quiet, measuring the room's noise in the first half
second. Test the grouping with generated noise, so no microphone is needed.

## Where to go next

- Tell speakers apart, so the listener's own words do not count on audio.
- Add moves for scams in your region. Add calls to `cases/` first, then change the prompt.
- Try a smaller model. The spotter's job is narrow; how small can it go?
