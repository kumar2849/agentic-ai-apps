# Scam Checker

[![CI](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml/badge.svg)](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml)
[![Models: any OpenAI-compatible](https://img.shields.io/badge/models-Ollama%20%7C%20NIM%20%7C%20OpenAI-555.svg)](#models)

**Warns you while a scam call or message is still going on, and shows the exact words that gave it away.** The LLM never
decides whether a call is a scam. It only names the moves it hears and copies the words. Plain code checks that those
words were really said, and plain rules decide. It runs on your own computer: with Ollama, no audio and no text leaves
it.

![A fake police call on a phone, read line by line: the model copies words, code checks them, rules decide](docs/how-it-works.gif)

```text
> scam-checker check examples/fake_officer.txt
  1 Caller: Hello, this is Inspector Verma from the cyber crime police.
      ! claims to be an official: "Hello, this is Inspector Verma from the cyber crime police."
  2 You: Yes, how can I help?
  3 Caller: A SIM card in your name was used for money laundering. A case is registered against you.
      ! says you are in trouble: "A SIM card in your name was used for money laundering. A case is registered against you."
    CAREFUL at turn 3: pressure, but no demand yet
      -> Slow down. You can hang up and call back on a number you find yourself.
  4 You: That is impossible. I have one phone.
  5 Caller: Then stay on this call and keep your camera on. Do not tell your family about this.
      ! keeps you away from help: "stay on this call and keep your camera on. Do not tell your family about this."
    SCAM at turn 5: fear plus secrecy: the digital-arrest pattern
      -> Hang up now. A real office will let you call back.
      -> Police, courts and agencies do not arrest anyone over a phone or video call.
      -> Tell someone you trust, right now. Secrecy only helps the caller.
      -> Report it: call 1930 or go to cybercrime.gov.in. If money has gone, call 1930 at once.
  6 You: Why not?
  7 Caller: To clear your name, transfer your savings to the government account I will give you.
      ! wants money sent to them: "transfer your savings to the government account I will give you."

SCAM: fear plus secrecy: the digital-arrest pattern.
```

That output is real, from a free local model (`gemma4:e4b` on Ollama). The warning comes at line 5; the money is asked
for at line 7. A real traffic officer who asks for a statement (`examples/real_officer.txt`) gets "No scam pattern
found".

## Why it is built this way

In India, a "digital arrest" is a caller who poses as the police or the CBI, accuses you of a crime, keeps you on video
and makes you pay. The national portal received 1,23,672 complaints about it in 2024 and 58,239 in 2025, according to
[a status report to the Supreme Court](https://www.verdictum.in/amp/supreme-court/digital-arrest-scams-interim-directions-rbi-1619172).

The obvious build is to ask an LLM "is this a scam?". It works, but it also frightens people about genuine calls, and it
cannot show why. This project splits the question instead:

| Idea | What it fixes | Where |
|---|---|---|
| **Small questions, not one big one** | The model looks for nine concrete moves, such as "tells you to keep it secret". It is never asked for a verdict. | [`spotter.py`](src/scam_checker/spotter.py) |
| **Evidence, or it did not happen** | Every move needs a quote. Code checks that the quote is in the newest line, word for word. If not, the move is thrown out. | [`evidence.py`](src/scam_checker/evidence.py) |
| **Combinations decide** | A real bank says "your card is blocked" too. Fear plus secrecy, or a demand plus fear, is what gives a scam away. These are readable rules, tested over all 512 combinations. | [`tactics.py`](src/scam_checker/tactics.py) |
| **Fixed advice** | The words you see in a frightening moment were written and reviewed by people, never generated. | [`advice.py`](src/scam_checker/advice.py) |

## How it works

```mermaid
flowchart LR
    A[Audio file or microphone] -->|faster-whisper, local| T[One line]
    M[Transcript or pasted SMS] --> T
    T --> S[LLM: name the moves<br/>and copy the words]
    S --> E{Was it said<br/>in this line?}
    E -->|no| X[Thrown out]
    E -->|yes| J[Rules on all moves so far]
    J --> O[OK]
    J --> C[CAREFUL]
    J --> W[SCAM + what to do]
```

1. **Hear one line.** Your own lines are context only: they are never evidence, and cost no model call.
2. **Name the moves.** The model sees the last six lines and answers `move | exact words` for the newest one.
3. **Check the quote.** Case and punctuation are ignored; the words must match, in Hindi too.
4. **Judge.** Rules look at every proven move so far. The level can go up during a call, never down.
5. **Warn** the moment the level goes up, with the quote, the reason and what to do.

The nine moves: claims to be an official · says you are in trouble · threatens a loss · keeps you away from help · gives
you no time · wants money · wants a code · wants control of your device · offers easy money.

## Quick start

```bash
git clone https://github.com/kumar2849/agentic-ai-apps
cd agentic-ai-apps/projects/safety/scam-checker
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[voice]"                         # leave out [voice] if you only want text

ollama pull gemma4:e4b                            # free and local; or point .env at any OpenAI-compatible endpoint
cp .env.example .env                              # Windows: copy .env.example .env

scam-checker doctor                               # does the model answer?
scam-checker check examples/fake_officer.txt      # a transcript, or a pasted SMS
scam-checker call recording.wav                   # a recorded call: wav, mp3, m4a
scam-checker listen                               # live: put the call on speaker near the microphone
```

`check`, `call` and `listen` exit with 0 for OK, 1 for CAREFUL and 2 for SCAM, so other programs can use them.

## Measured

The prompt and the rules were tuned on practice calls and on the training split of a public dataset, then
[frozen in a commit](https://github.com/kumar2849/agentic-ai-apps/commit/b127c76483b66aec22010001d6b0b7f6ac397bfc). After that, 190 held-out calls were run
once. `gemma4:e4b` on Ollama, RTX 5080, 26 December 2026. Raw results: [`results/`](results/2026-12-26).

| Method | Scams called SCAM (95) | Genuine calls called SCAM (95) | Can show why |
|---|---|---|---|
| **This checker** | 91, and CAREFUL on the other 4 | **0**, and CAREFUL on 5 | yes, quotes |
| Same model, asked "SCAM or SAFE?" after each line | **95** | 8 | no |
| Same question without a paragraph about genuine calls | 95 | 72 | no |
| Keyword list, no model | 72 | 1 | the word |

The same numbers, split by set:

| Method | 30 Indian calls: caught / false | 160 public calls: caught / false |
|---|---|---|
| This checker | 15 of 15 / 0 of 15 | 76 of 80 / 0 of 80 |
| Same model, asked directly | 15 of 15 / **6 of 15** | 80 of 80 / 2 of 80 |
| Keyword list | 5 of 15 / 0 of 15 | 67 of 80 / 1 of 80 |

What this says, and what it does not:

- **Asking directly catches slightly more scams.** Its cost is false alarms on genuine calls that sound official. It
  called these scams: a hospital confirming a father's operation, a bank's fraud desk that says "hang up and dial the
  number on your card", a police officer arranging a passport check, and a cab driver.
- **A bigger model narrows the gap.** On the 30 Indian calls, `gemma4:26b` asked directly made 2 false alarms instead of
  6. This checker with `gemma4:26b` made none, and caught 14 of 15.
- **Warnings come in time, but rarely early.** In 88 of the 91 caught scams, the SCAM warning came no later than the
  first request for money, a code or access. In 8 it came before.
- **Speed:** about 0.5 s per caller line.

```bash
scam-checker eval cases/india_test.txt                    # the 30 Indian calls, this checker
scam-checker eval cases/india_test.txt --method ask       # the same model, asked directly
scam-checker eval public --split test                     # the 160 public calls (downloads the dataset)
```

**The calls.** The 30 Indian calls (English, Hinglish and Hindi, [`cases/india_test.txt`](cases/india_test.txt)) were
written for this project before the prompt existed. Half are genuine and chosen to be hard. The 160 public calls are a
random sample of 20 per type from the test split of
[BothBosu/scam-dialogue](https://huggingface.co/datasets/BothBosu/scam-dialogue) (Apache-2.0). One of them also appears,
word for word, in the training split; it was not in the samples used for tuning.

## Limits

- **It is not a guarantee.** "No scam pattern found" is not "safe". Never share an OTP or PIN, whatever this tool says.
- **All test calls are made up.** The Indian ones were written by the project, the public ones by another model. Real
  calls are messier. Expect worse numbers on them, and please report misses.
- **Speech was tested on two computer-spoken calls** filtered to phone quality (both judged correctly). The microphone
  mode has offline tests only; it has not been tried on a real call.
- **No speaker labels on audio.** With `call` and `listen`, everything heard counts as the caller's words, including
  yours.
- **Slow, friendly scams** (romance, long investment grooming) spread over weeks. This tool reads one conversation.
- **Recording and transcribing calls** is regulated in many places. Check your local law. `listen` keeps no audio.
- The advice text covers India (`in`) and the US (`us`). For other countries it stays general.

## Models

| Endpoint | Notes |
|---|---|
| Ollama (default) | `gemma4:e4b`. Keep `SCAM_CHECKER_REASONING=none`; thinking makes each line slow. |
| NVIDIA NIM, OpenAI, OpenRouter, vLLM, LM Studio | Set the base URL, model and key in `.env`. The conversation is then sent to that provider. |

Only the two Gemma models above were measured.

## Project layout

```text
src/scam_checker/
  transcript.py    turns, transcripts, pasted messages, labelled cases
  tactics.py       the nine moves, the harmless look-alikes, the rules
  spotter.py       the one prompt: name the moves, copy the words
  evidence.py      parse the reply; was it really said?
  checker.py       the loop: one turn in, one update out
  advice.py        what to do, as fixed text
  model.py         any OpenAI-compatible endpoint, and a scripted fake for tests
  listen.py        audio file and microphone to turns (faster-whisper)
  baselines.py     what it is compared with
  evaluate.py      the scoring
  cli.py           check | call | listen | eval | doctor
cases/             practice calls, and the held-out Indian calls
results/           raw output of the held-out test
tests/             35 offline tests: no model, network or microphone
```

## Build it yourself

[BUILD_IT_YOURSELF.md](BUILD_IT_YOURSELF.md) rebuilds this project from an empty folder in eight steps, including the
mistake that taught the most: a label is part of the prompt.

## License

Apache-2.0. The public dataset is downloaded from its authors, not included.
