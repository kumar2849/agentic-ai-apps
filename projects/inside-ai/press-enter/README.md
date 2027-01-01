# Press Enter

[![CI](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml/badge.svg)](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml)

**You type a question into an AI chat and press Enter. This shows you what happens next, in code you can read.**
It runs a real chat model on your own computer in plain NumPy, with no PyTorch, no GPU and no API key, and shows every step.

![The page it makes: cut, wrap, read, score, repeat](docs/page.png)

```text
> press-enter "Why is the sky blue?"

The sky is blue because of a phenomenon known as Rayleigh scattering. [...]

1  CUT      your text becomes pieces, and every piece has a number
     Why=4898  is=314  the=260  sky=6376  blue=4461  ?=47

2  WRAP     the app adds words you never see
     you typed 6 pieces, the model reads 36
     added in front: “You are a helpful AI assistant named SmolLM, trained by Hugging Face”

3  READ     32 layers, 362 million learned numbers
     in your text, it looked most at: '?' 39%, 'blue' 18%, 'Why' 13%

4  SCORE    every one of 49,152 known pieces gets a chance to be next
     for the first piece of the answer:
     > 'The'             63%  ███████████████████
       'You'              3%  █
       'As'               3%  █
       'I'                2%  █
       'That'             2%  █
     where it was least sure, after “…ch as blue and violet, in all directions”:
     > ','               33%  ██████████
       ' more'           25%  ███████
       '.'               15%  █████
       ' much'           14%  ████
       ' and'             5%  █

5  REPEAT   the chosen piece is added to the text, and steps 3 and 4 run again
     82 rounds: 0.10 s for the first piece, 37 ms for each one after
     it ended because the model chose the [stop] piece
```

That output is real, from 1 January 2027. Only the answer is shortened.

## Quick start

```bash
git clone https://github.com/kumar2849/agentic-ai-apps
cd agentic-ai-apps/projects/inside-ai/press-enter
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
press-enter "Why is the sky blue?" --page sky.html
```

The first run downloads the model once (724 MB). Add `--model tiny` for a smaller one (269 MB) that answers less well.
Open `sky.html` and click any piece of the answer to see what else the model could have said there.

## Things to try

| Try | What you will notice |
|---|---|
| `press-enter "How many r's are in strawberry?"` | Our run said 4. Look at step 1: the word arrives as one number, 35199, without its letters. That is only part of the reason: spelled out as "s t r a w b e r r y", this small model still said 4. |
| `press-enter "Why is the sky blue?" --temperature 1 --seed 1`, then `--seed 2` | Same model, same question, other words. This is one reason a chat rarely answers the same way twice. |
| `"How are you today?"`, then the same in Hindi, `"आज आप कैसे हैं?"` | 5 pieces in English, 19 in Hindi. This model learned mostly from English text. |
| `press-enter "What is the capital of France?" --page paris.html` | The first piece was only 32% sure, although the answer is right. It was unsure how to begin, not what to say. |

## How it works

```mermaid
flowchart LR
    Q[Your text] --> C[1 Cut<br/>text to numbers]
    C --> W[2 Wrap<br/>add hidden words]
    W --> R[3 Read<br/>32 layers]
    R --> S[4 Score<br/>49,152 options]
    S --> P{picked<br/>stop?}
    P -- no: 5 Repeat --> R
    P -- yes --> A[Answer complete]
```

| Step | In plain words | Code |
|---|---|---|
| 1 Cut | Common words stay whole, rare ones are cut up. Each piece becomes a number. | [`pieces.py`](src/press_enter/pieces.py) |
| 2 Wrap | The app adds an instruction and marks who is speaking. | [`chat.py`](src/press_enter/chat.py) |
| 3 Read | In each layer, a piece collects information from the pieces before it and is then worked on alone. | [`model.py`](src/press_enter/model.py) |
| 4 Score | The result is compared with every known piece. The best match gets the highest chance. | [`model.py`](src/press_enter/model.py) |
| 5 Repeat | The chosen piece joins the text and the loop runs again. That loop is the typing effect you see. | [`chat.py`](src/press_enter/chat.py) |

The whole package is about 470 lines of Python. The model itself is 104.

## Is it right?

`python scripts/compare.py` checks it against Hugging Face's own libraries on the same files:

| Check | Tiny (135M) | Small (360M) |
|---|---|---|
| Text cutting, 20,000 random strings | 0 differ | 0 differ |
| Answers to 5 questions, up to 60 pieces each | 5 of 5 identical | 5 of 5 identical |
| Largest difference in any score | 0.00005 | 0.00005 |

## Measured

One question (36 pieces read) on an AMD Ryzen 9 9950X3D, processor only, Python 3.11, NumPy 2.4:

| Model | First piece | Each piece after |
|---|---|---|
| small, 360M | 0.10 s | 37 ms |
| tiny, 135M | 0.06 s | 18 ms |

Reproduce with the command at the top. Other programs running at the same time can make it much slower.

## Limits

- **This is not ChatGPT.** Companies do not publish everything inside their chat products. This is a small open model
  with the basic loop that open chat models share. Big products are far larger and add search, tools, safety checks and memory.
- **Small models get facts wrong.** The sky answer above is partly loose ("in a more random manner"). Use this to
  learn how it works, not to get answers.
- **"It looked most at" is a rough guide.** It is an average over all layers, it covers only your text, and it does not
  explain why the model chose a word.
- **A high percentage is not truth.** It says how likely the next piece is, not whether the sentence is correct.
- One question at a time, and only this model family (Llama-style, one shared table, BF16 files).

## Build it yourself

[BUILD_IT_YOURSELF.md](BUILD_IT_YOURSELF.md) rebuilds it in seven steps, each with a check you can run.

## Credits and license

The models are [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) by Hugging Face, Apache-2.0. They are
downloaded from Hugging Face and not included here. This code is Apache-2.0.
