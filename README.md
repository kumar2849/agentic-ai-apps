# Agentic AI Apps

[![CI](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml/badge.svg)](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![GitHub stars](https://img.shields.io/github/stars/kumar2849/agentic-ai-apps?style=social)](https://github.com/kumar2849/agentic-ai-apps/stargazers)

Working agent projects you can run, read, and rebuild yourself.

Each project here takes one idea that is moving the field right now, such as a computer-use agent, a voice loop or a
memory system, and builds it as a small, clean codebase. Every project has:

- **Code that runs.** It installs in one command, and it passes its tests offline on Windows and Linux in CI. Each
  README shows a real run, with real output.
- **Measured numbers.** Latency, accuracy or cost, with the hardware, the model and the command that reproduces
  them.
- **A build-it-yourself guide.** `BUILD_IT_YOURSELF.md` rebuilds the project from an empty folder, one module at a
  time. Each step says why the piece exists and ends with a check you can run.
- **Honest limits.** What does not work yet is written down.

Every project runs on free local models through Ollama, and on any OpenAI-compatible endpoint: NVIDIA NIM, OpenAI,
OpenRouter, vLLM.

## Projects

<!-- catalog:start -->
**5 projects** so far.

### Inside AI

Everyday AI, opened up: small, complete code you can read and watch while it works.

| Project | What it does | Level | Runs on |
|---|---|---|---|
| [Press Enter](projects/inside-ai/press-enter) | Shows what happens after you press Enter in an AI chat: a real chat model in plain NumPy, every step visible. | beginner | windows, macos, linux |

### Computer use

Agents that see a screen and operate apps with the mouse and keyboard.

| Project | What it does | Level | Runs on |
|---|---|---|---|
| [DeskPilot](projects/computer-use/deskpilot) | Voice-and-screen desktop agent: accessibility tree + set-of-marks, line-streamed commands, safety gate, user override. | advanced | windows |

### Everyday safety

Agents that warn people before they get hurt or lose money.

| Project | What it does | Level | Runs on |
|---|---|---|---|
| [Repo Check](projects/safety/repo-check) | Checks a GitHub project before you or your coding agent install it, and shows the proof behind every warning. | intermediate | windows, macos, linux |
| [Scam Checker](projects/safety/scam-checker) | Reads a call or message as it happens and warns when it follows a scam script, quoting the exact words that gave it away. | intermediate | windows, macos, linux |

### Coding agents

Agents that read, write, test and review code.

| Project | What it does | Level | Runs on |
|---|---|---|---|
| [Ask First](projects/coding/ask-first) | App permissions for AI-written Python: says which new powers a code change gains, before you accept it. | intermediate | windows, macos, linux |
<!-- catalog:end -->

## How to use this repo

```bash
git clone https://github.com/kumar2849/agentic-ai-apps
cd agentic-ai-apps/projects/<category>/<project>
python -m venv .venv
. .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                            # every project's tests run without a GPU, a network or a desktop
```

Then read the project's README for its quick start, and its `BUILD_IT_YOURSELF.md` to learn how it works.

## Learning tracks

| Track | Start with | Then |
|---|---|---|
| How AI chat works, from zero | [Press Enter](projects/inside-ai/press-enter) | its build guide, seven steps with a check each |
| Agents that act on a computer | [DeskPilot](projects/computer-use/deskpilot) | its build guide, steps 4 (accessibility) and 9 (the loop) |

New tracks are added as the projects they need land.

## Repository layout

```text
projects/<category>/<project>/   one self-contained project: its own pyproject, tests, README, build guide
catalog.toml                     the list of projects; the table above is generated from it
templates/project/               what a new project starts from
scripts/catalog.py               validates every project against the standard; writes the table above
scripts/new_project.py           scaffolds a new project and adds it to the catalogue
.github/workflows/ci.yml         checks the catalogue; tests each changed project on Ubuntu and Windows
```

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the project standard. CI refuses a project without tests, a README or a
build guide, and it refuses one that still contains template text.

## License

Apache-2.0. See [LICENSE](LICENSE).
