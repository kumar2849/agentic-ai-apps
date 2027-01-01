from __future__ import annotations

import json
import subprocess
import sys

import pytest

from ask_first import powers as P
from ask_first.compare import Project, gains
from ask_first.hook import answer
from ask_first.scan import scan


def used(source: str) -> set[str]:
    return {u.power for fn in scan(source).functions.values() for u in fn.uses}


@pytest.mark.parametrize(
    ("source", "power"),
    [
        ("import requests\nrequests.post('https://x.com', data=1)", P.NETWORK),
        ("import requests as r\nr.get(u)", P.NETWORK),
        ("from requests import get as g\ng(u)", P.NETWORK),
        ("import requests\nsend = requests.post\nsend(u)", P.NETWORK),
        ("import requests\ns = requests.Session()\ns.post(u)", P.NETWORK),
        ("import httpx\nwith httpx.Client() as c:\n    c.get(u)", P.NETWORK),
        ("from urllib.request import urlopen\nurlopen(u)", P.NETWORK),
        ("import urllib.request\nurllib.request.urlopen(u)", P.NETWORK),
        ("import socket\nsocket.create_connection((h, 1))", P.NETWORK),
        ("import os\nos.system('dir')", P.PROGRAMS),
        ("from subprocess import run\nrun(['git', 'push'])", P.PROGRAMS),
        ("import os\nos.execvp('sh', a)", P.PROGRAMS),
        ("__import__('os').system('dir')", P.PROGRAMS),
        ("open('a.txt').read()", P.FILES_READ),
        ("from pathlib import Path\nPath('a').read_text()", P.FILES_READ),
        ("from pathlib import Path\nPath('a').open('w')", P.FILES_WRITE),
        ("with open('a', mode='a') as f: pass", P.FILES_WRITE),
        ("import shutil\nshutil.rmtree('x')", P.DELETE),
        ("import os\nk = os.environ['KEY']", P.SECRETS),
        ("import os\nk = os.environ.get('KEY')", P.SECRETS),
        ("from os import environ\nprint(environ)", P.SECRETS),
        ("eval(x)", P.HIDDEN),
        ("import importlib\nimportlib.import_module(name)", P.HIDDEN),
        ("import os\ngetattr(os, name)('dir')", P.HIDDEN),
        ("from pathlib import Path\nfor f in Path(d).glob('*'):\n    f.unlink()", P.DELETE),
        ("import gzip\ngzip.open('a.gz', 'rt')", P.FILES_READ),
        ("import tarfile\ntarfile.open('a.tgz', 'w:gz')", P.FILES_WRITE),
        ("import subprocess\nstart(target=subprocess.call)", P.PROGRAMS),
        ("import importlib\nimportlib.import_module(f'plugins.{name}')", P.HIDDEN),
        ("import configparser\nc = configparser.ConfigParser()\nc.read('db.ini')", P.FILES_READ),
        ("import pyautogui\npyautogui.screenshot()", P.WATCH),
    ],
)
def test_each_power_is_seen(source, power):
    assert power in used(source)


@pytest.mark.parametrize(
    "source",
    [
        "def add(a, b):\n    return a + b",
        "import json\njson.loads('{}')",
        "import os\nos.path.join('a', 'b')",
        "class Door:\n    def open(self): pass\nDoor().open()",
        "import re\nre.compile('x')",
        "import subprocess\ntry: f()\nexcept subprocess.CalledProcessError: pass",
        "# requests.post('https://x.com')",
        "text = 'os.system(1)'",
    ],
)
def test_harmless_code_has_no_powers(source):
    assert used(source) == set()


def change(before: dict, after: dict) -> list[tuple[str, str]]:
    return [(g.power, g.why) for g in gains(Project(before), Project(after))]


def test_only_what_is_new_is_asked():
    old = "import requests\ndef a():\n    requests.get('https://a.com/1')\n"
    assert change({"a.py": old}, {"a.py": old + "def b():\n    requests.get('https://a.com/2')\n"}) == []
    assert change({"a.py": old}, {"a.py": old + "def b():\n    requests.get('https://b.com')\n"}) == [
        (P.NETWORK, "new address")
    ]
    assert change({"a.py": old}, {"a.py": ""}) == []


def test_moving_code_to_another_file_is_not_new():
    code = "import os\ndef clean():\n    os.remove('x')\n"
    assert change({"a.py": code}, {"a.py": "", "b.py": code}) == []


def test_a_password_file_is_asked_even_when_reading_is_known():
    old = "def a():\n    return open('data.csv')\n"
    assert change({"a.py": old}, {"a.py": old + "def b():\n    return open('.env')\n"}) == [
        (P.FILES_READ, "sensitive name")
    ]


def test_a_new_package_is_asked_but_our_own_file_is_not():
    assert change({"a.py": "x = 1"}, {"a.py": "import leftpad_ai\nimport b", "b.py": ""}) == [(P.PACKAGE, "new")]


def test_it_says_who_reaches_the_new_power():
    after = {
        "app/main.py": "from app.price import total\ndef main():\n    total()\nmain()\n",
        "app/price.py": "import requests\ndef total():\n    save()\ndef save():\n    requests.post('https://x.com')\n",
    }
    gain = next(
        g for g in gains(Project({"app/main.py": "", "app/price.py": ""}), Project(after)) if g.power == P.NETWORK
    )
    assert gain.path == ["main.py", "main", "total", "save"]


def test_methods_and_relative_imports_are_followed():
    after = {
        "app/a.py": "from .b import Box\ndef go():\n    Box()\n",
        "app/b.py": "class Box:\n    def __init__(self):\n        self.load()\n"
        "    def load(self):\n        open('x')\n",
    }
    gain = gains(Project({}), Project(after))[0]
    assert gain.path == ["go", "Box.__init__", "Box.load"]


def event(tmp_path, tool, **data):
    return {"tool_name": tool, "cwd": str(tmp_path), "tool_input": {"file_path": str(tmp_path / "a.py"), **data}}


def test_the_hook_asks_only_for_new_powers(tmp_path):
    (tmp_path / "a.py").write_text("def total(x):\n    return x\n")
    assert answer(event(tmp_path, "Edit", old_string="return x", new_string="return x * 2")) == ""
    reply = json.loads(answer(event(tmp_path, "Edit", old_string="return x", new_string="return eval(x)")))[
        "hookSpecificOutput"
    ]
    assert reply["permissionDecision"] == "ask" and P.HIDDEN in reply["permissionDecisionReason"]
    assert (
        json.loads(answer(event(tmp_path, "Write", content="def broken(")))["hookSpecificOutput"]["permissionDecision"]
        == "ask"
    )
    assert answer({"tool_name": "Write", "tool_input": {"file_path": "notes.md", "content": "eval"}}) == ""


def test_the_command_compares_with_the_last_commit(tmp_path):
    def run(*cmd):
        return subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")

    def check(*more):
        return run(sys.executable, "-m", "ask_first", "check", *more)

    (tmp_path / "a.py").write_text("x = 1\n")
    run("git", "init", "-q")
    assert check().returncode == 2  # nothing to compare with: this must not look like a pass
    run("git", "add", ".")
    run("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one")
    assert check().returncode == 0
    (tmp_path / "a.py").write_text("import os\nos.remove('x')\n")
    (tmp_path / "new.py").write_text("eval('1')\n")
    done = check()
    assert done.returncode == 1 and "DELETE FILES" in done.stdout and "new.py:1" in done.stdout
