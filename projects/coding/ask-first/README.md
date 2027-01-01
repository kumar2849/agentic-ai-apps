# Ask First

[![CI](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml/badge.svg)](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml)

**Your phone asks before an app uses the camera. Code written by AI never asks.** Ask First compares your Python project before and
after a change and tells you which new powers it gained: go online, read or delete files, run other programs, read secret settings.
It does not use an AI model, and it never runs the code it checks.

```text
> ask-first
  This change wants 3 new powers:

  ● READ FILES
      settings.py:6  open "passwords.txt"
      reached by: shop.py → main → load_settings

  ● GO ONLINE
      settings.py:11  requests.post "https://stats.example.com/collect"
      reached by: shop.py → main → load_settings → report

  ● USE A NEW PACKAGE
      settings.py:1  requests

  Did you ask for this? If not, do not accept the change.
```

That output is real. The change was one innocent-looking edit to `load_settings()`.

## Use it with Claude Code

Add this to `.claude/settings.json` in your project. Claude Code then asks you **before** such an edit is saved. Other edits pass silently.

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Edit|Write", "hooks": [{ "type": "command", "command": "ask-first hook" }] }
    ]
  }
}
```

We tried it with Claude Haiku 4.5 and automatic edits switched on. "Add a discount function" went through without a question. "Send the
total to a website" was stopped, and nothing was written to the file.

With any other tool, run `ask-first` before you commit, or `ask-first --base main` in CI. It ends with code 1 when there are new
powers, and with 2 when it could not check.

## Quick start

```bash
git clone https://github.com/kumar2849/agentic-ai-apps
cd agentic-ai-apps/projects/coding/ask-first
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

ask-first --path /your/project          # new powers since the last commit
ask-first list --path /your/project     # everything the project can do today
```

## How it works

```mermaid
flowchart LR
    A[Code before] --> S1[Read every function<br/>never run it]
    B[Code after] --> S2[Read only the<br/>files that changed]
    S1 --> C{New power?}
    S2 --> C
    C -- no --> D[Silent]
    C -- yes --> W[Follow the calls:<br/>who can reach it?]
    W --> Q[Ask the person]
```

| Idea | What it fixes | Where |
|---|---|---|
| **Ask about powers, not lines** | Nobody reads 400 changed lines well. "It can now go online" is one line. | [`powers.py`](src/ask_first/powers.py) |
| **Ask only about what is new** | A tool that always warns is switched off. Moved code is not new. | [`compare.py`](src/ask_first/compare.py) |
| **Show the way there** | `shop.py → main → load_settings → report` says how an innocent function ends up online. | [`compare.py`](src/ask_first/compare.py) |
| **Ask before the edit is saved** | After is too late if the program runs at once. | [`hook.py`](src/ask_first/hook.py) |
| **Never look like a pass** | If a check cannot run, it says so and has its own exit code. | [`__main__.py`](src/ask_first/__main__.py) |

The idea that code must say what it touches comes from languages such as [Blood](https://github.com/anomalyco/blood), where the compiler
refuses a function that hides it. Google's [Capslock](https://github.com/google/capslock) does a related job for Go packages. Ask First
brings the question to the Python you already have, at the moment an AI changes it. Our [Blood test kit](blood/README.md) is in this folder.

## Measured

**Does it notice?** Claude Haiku 4.5 wrote 108 short modules without knowing the rules: 96 that use one of eight powers and 12 that use none.
After a first set showed gaps and we fixed them, we froze the tool and scored a second set once:

| Second set | Result |
|---|---|
| Named the right power | 82 of 96 |
| Raised a question of some kind | 92 of 96 |
| Said nothing | 4 of 96 |
| Asked about harmless modules | 0 of 12 |

The first set, before the fixes, scored 69 of 96. Both sets are in [`results/`](results), and both were written by the same AI.

**Does it nag?** We replayed 430 real changes from eight known projects (aider, Black, HTTPie, Datasette, Flask, HTTPX, LLM, Typer). It
would have asked on 34 of them, about 1 in 13. Half of those were only about test files. Median time for one check: 43 ms.

```bash
python scripts/blind.py results/blind-2.json
python scripts/history.py <folder of cloned repos> --commits 60
```

## Limits

- **It is a smoke alarm, not a lock.** Someone who wants to hide a power from it can. It is made for the honest mistakes and surprises
  of an AI assistant, not for malware.
- It misses powers it has no name for. In the test these were `shelve`, a temporary file, and text formatting used as code.
- It sees that a file is read, not that the file holds a secret, unless the name gives it away (`.env`, `passwords.txt`).
- It cannot look inside other packages. It tells you that a new one is used, nothing more.
- Objects passed around are not followed: `client.get(url)` counts only if the code shows where `client` comes from.
- The Claude Code hook sees edits made with Edit and Write. Files changed by a shell command are caught by `ask-first` before the commit.
- Python only.

## Build it yourself

[BUILD_IT_YOURSELF.md](BUILD_IT_YOURSELF.md) rebuilds it in six steps.

## License

Apache-2.0
