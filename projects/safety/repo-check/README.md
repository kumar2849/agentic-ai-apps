# Repo Check

[![CI](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml/badge.svg)](https://github.com/kumar2849/agentic-ai-apps/actions/workflows/ci.yml)

**Checks a GitHub project before you, or your coding agent, install it, and shows the proof behind every warning.**
No AI model, no download, nothing is run: it reads public facts and the page the project sends you to, and plain rules
decide.

![A fake Zoom download on GitHub, two ways to check it, and three questions anyone can ask](docs/fake-downloads.gif)

```text
> repo-check check <a copy of LangChain>
  STOP: a Windows app that is only offered through a page like this is how fake installers work
    ! its page tells you to run a command on your computer
        “Press Win + X”
    ! its page claims that GitHub vouches for it
        “Verified by GitHub”
    ! it offers a Windows app, but not on GitHub's release page
        0 files released on GitHub; the button leads to another page
    ! a much better-known project has the same name
        langchain-ai/langchain has 151,225 stars, this one has 422
    ! many stars, but nobody has ever made a copy to work on
        422 stars, 0 forks
    ! the account behind it is brand new
        opened 2026-12-21, 5 days before this check
    -> Do not install it, and do not paste any command it gives you.
    -> Start from the official website of the tool you want and follow its link to GitHub.
    -> You can report the project on its GitHub page: owner's profile, then “Block or report”.

> repo-check check langchain-ai/langchain
langchain-ai/langchain
  NO WARNING SIGNS FOUND
    -> This is not a guarantee: the code itself was not checked.
```

That output is real, from 27 December 2026. Only the name of the copy is left out, because it was still online.

## Why it exists

While collecting trending projects, we found copies of well-known tools with hundreds of stars. In December 2026,
GitHub's search showed about 2,500 projects from nine days that share one pattern: 100 stars or more, and not one fork.
They carry names like Excel, Zoom, Photoshop, Canva, TeamViewer, LangChain and LiteLLM. Our check read 195 of them,
picked at random. 194 offered a Windows app through a web page of their own, with no file on GitHub's release page.

We did not run anything, so we do not know what these pages deliver. The security company Neo
[counted at least 1,934 fake installer projects](https://neo.ai/blog/fake-ai-agent-skills-github-campaign) of this kind
and says reports on an earlier wave describe a program that steals passwords. Some of the copies now also carry
instructions for AI coding agents, which install things without looking twice.

## Why it is built this way

| Idea | What it fixes | Where |
|---|---|---|
| **Read what cannot be polished** | Stars can be bought and a README can be written by anyone. The check looks at the page behind the button, the release list, the age of the account, and who else has that name. | [`signs.py`](src/repo_check/signs.py) |
| **Every sign carries its proof** | "Suspicious" helps nobody. "422 stars, 0 forks" can be checked by hand in ten seconds. | [`signs.py`](src/repo_check/signs.py) |
| **One sign is not a verdict** | Good projects are new, small or share a name. Only combinations say STOP. Tested over all 128. | [`rules.py`](src/repo_check/rules.py) |
| **Read the page, never open it** | A page can be hostile. It is fetched as text, from `github.io` only, at most 1 MB per file, and no script runs. | [`pages.py`](src/repo_check/pages.py) |
| **Never says "safe"** | The best answer is "no warning signs found". A check that could not run says so and has its own exit code. | [`rules.py`](src/repo_check/rules.py) |

## How it works

```mermaid
flowchart LR
    N[owner/name] --> G[GitHub API<br/>5 requests]
    G --> P[The owner's own page<br/>read as text]
    G --> F[Facts]
    P --> F
    F --> S[7 signs,<br/>each with proof]
    S --> R{Rules}
    R --> A[No warning signs found]
    R --> C[CAREFUL]
    R --> X[STOP + what to do]
```

| Sign | Group |
|---|---|
| Its page tells you to run a command on your computer | trap |
| Its page hides what it contains: one coded block, unlocked only in your browser | trap |
| Its page claims that GitHub vouches for it | trap |
| It offers a Windows app, but not on GitHub's release page | doubt |
| A much better-known project has the same name | doubt |
| 50 stars or more, and 0 forks | doubt |
| The account is less than 30 days old | doubt |

STOP needs a combination, such as a trap plus an app that is offered elsewhere. Anything less is CAREFUL.

## Quick start

```bash
git clone https://github.com/kumar2849/agentic-ai-apps
cd agentic-ai-apps/projects/safety/repo-check
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .

repo-check check langchain-ai/langchain           # or a link; several at once work too
```

Exit codes: 0 nothing found, 1 CAREFUL, 2 STOP, 3 not checked. So a script can refuse:

```bash
repo-check check owner/name && git clone https://github.com/owner/name
```

GitHub allows about 12 checks an hour without a login. For more, set `GITHUB_TOKEN`; it is sent to `api.github.com` and
nowhere else.

### Give it to your coding agent

```bash
pip install -e ".[agent]"
claude mcp add repo-check -- repo-check agent     # Claude Code; other agents: run "repo-check agent" as an MCP server
```

The agent gets one tool, `check_github_project`, and is told to call it before it clones or installs anything. A tool is
a request, not a lock: an agent can forget to call it.

## Measured

The rules were frozen in [a commit](https://github.com/kumar2849/agentic-ai-apps/commit/425b2af) before 200 projects
that had never been looked at were scored once, on 27 December 2026. 90 come from the nine December days (10 a day).
110 are projects their makers showed on Hacker News that month. Raw results: [`results/`](results/2026-12-27).

| Method | 90 fakes: stopped | let through | 110 honest projects: stopped | "careful" |
|---|---|---|---|---|
| **Repo Check** | **90** | **0** | **0** | 11 |
| Repo Check without the star sign | 81, and CAREFUL on 9 | 0 | 0 | 11 |
| A local AI model (`gemma4:e4b`), same facts, "SAFE or RISKY?" | 61 | 29 | 22 | |
| Trust 100 stars or more | 0 | 90 | 80 | |

How to read this:

- **The star sign is a circle.** We found the fakes by searching for many stars and no forks, so a check that uses that
  sign must find them, and trusting stars must fail. That is why the second row exists.
- **An earlier round** with 245 other projects found a mistake: two honest newcomers were stopped because a famous
  project has the same name. That is now CAREFUL. Of that round's 105 fakes, 104 were stopped; the last was not an
  installer at all. All 40 well-known projects passed.
- **A third kind gets through as CAREFUL.** In the first round we also took 40 small Windows projects at random. Reading
  them, 6 looked like fake installers with no bought stars. The check said CAREFUL on 5 and found nothing on 1, whose
  page was already gone. It also said CAREFUL on 6 that looked honest.
- **The AI comparison** is one small local model with one prompt. A larger model may do better; we did not measure it.
- **Speed:** about 4 s per project. No model, no cost.

The test projects are not published here: many are still online. The results hold no names. To score your own list, write
one project per line as `{"id", "fake", "group", "facts"}` and run `repo-check eval cases.jsonl`.

## Limits

- **It does not read the code.** A project can pass and still be harmful. It is a first look, not a security scan.
- **It knows the tricks of December 2026.** Whoever makes these pages can change them, and can read this file.
- **It follows one link,** only to the owner's own `github.io` page. A trap on another website is not seen.
- **CAREFUL is common for new projects,** about one in ten in our test. It means look closer, not stay away.
- **The labels are ours.** We call a project fake because of its pattern and its page. We ran none of them.
- Private projects, GitLab and package names (`pip`, `npm`) are not supported.

## Project layout

```text
src/repo_check/
  facts.py       everything the check may use, as one saved record
  github.py      the public API; the token stays on api.github.com
  pages.py       the owner's page, read as text and never run
  signs.py       seven signs, each with its proof
  rules.py       what the signs add up to, and the advice
  checker.py     facts in, answer out
  server.py      the same check as an MCP tool
  evaluate.py    scoring, and the two simpler methods
  cli.py         check | agent | eval
results/         raw output of both test rounds, without names
tests/           offline tests: no network, no model
```

## Build it yourself

[BUILD_IT_YOURSELF.md](BUILD_IT_YOURSELF.md) rebuilds this project from an empty folder in eight steps, including the
one that matters most: how not to fool yourself with your own test.

## License

Apache-2.0
