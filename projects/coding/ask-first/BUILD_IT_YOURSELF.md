# Build Ask First yourself

You need Python 3.10 or later, Git, and basic Python. No AI knowledge and no other packages.

```text
step  file          you will understand
1     scan.py       how to read code without running it
2     scan.py       why names are the hard part
3     powers.py     how to turn 100 functions into 9 plain words
4     compare.py    why only new powers matter
5     compare.py    how to follow calls through a project
6     hook.py       how to stop an AI agent before it saves
```

## Step 1: Read code without running it

**Why.** You want to know what code can do before it does it.

**Build.** Python can turn source text into a tree. `ast.parse` only reads, so nothing runs:

```python
import ast
tree = ast.parse("import os\nos.remove('x')")
calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
```

**Check.** `print(ast.unparse(calls[0]))` prints `os.remove('x')`, and no file was removed.

## Step 2: Find out what a name really means

**Why.** These three lines do the same thing:

```python
import requests as r; r.post(u)
from requests import post as p; p(u)
send = requests.post; send(u)
```

Searching for the text "requests.post" finds only the last one.

**Build.** Keep a small dictionary while you walk the tree: `{"r": "requests", "p": "requests.post"}`. Every import and every simple
assignment updates it. `full()` then turns any call into its long name.

**Check.** `pytest -k each_power` tries 31 ways to write the eight powers a call can have.

## Step 3: Name the powers

**Why.** "`shutil.rmtree` at line 41" means little to most people. "It can delete files" means something to everybody.

**Build.** A plain table: `"shutil.rmtree": DELETE`. `open()` needs care, because its mode decides between reading and changing.

**Check.** `pytest -k harmless`. Code that only calculates must have no powers, and neither must a comment that mentions one.

## Step 4: Keep only what is new

**Why.** A web app goes online everywhere. Telling you that each time teaches you to ignore the tool.

**Build.** Scan the version in the last commit and the version now. Ask when a file gains a power it did not have. Ask again inside a known
power only for a new address, a new program, or a file with a name like `.env`. Code that moved to another file is not new.

**Check.** `pytest -k "new or moving or password"`, then `python scripts/history.py` on real projects. Ours asked on 34 of 430 changes.

## Step 5: Follow the calls

**Why.** `report()` going online is half the story. The question is who calls it.

**Build.** Write down what each function calls. Turn the list around, so you know who calls it. Then walk upwards from the new power until
nobody calls the next function.

**Check.** `pytest -k reaches` expects `main.py → main → total → save`.

## Step 6: Ask before it is saved

**Why.** An agent can write a file and run it in the same minute.

**Build.** Claude Code sends each planned edit to a hook as JSON. Work out what the file would look like, compare, and answer:

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": "..."}}
```

Print nothing when there is nothing new. If the check itself fails, end with code 2, so that Claude Code stops the edit.

**Check.** `pytest -k hook`, then ask Claude Code to "send the total to a website" in a test project.

## Go further

1. Teach it one library you use, in `powers.py`, with a test.
2. Add JavaScript with a parser such as tree-sitter.
3. Write the questions as a pull request comment.
4. Follow objects passed into functions.
5. Write code that hides a power from it, then close that hole.
