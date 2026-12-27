import asyncio
import json

import pytest

from repo_check import cli
from repo_check.evaluate import evaluate, load
from repo_check.facts import Facts
from repo_check.github import GitHubError


class Source:
    def __init__(self, facts):
        self.known = facts

    def facts(self, name):
        if self.known is None:
            raise GitHubError("GitHub's hourly limit is used up.")
        return self.known


def test_facts_survive_saving(facts):
    f = facts(twin="real/tool", twin_stars=5)
    assert Facts.from_dict(json.loads(json.dumps(f.to_dict()))) == f


@pytest.mark.parametrize("change, code", [({}, 0), ({"forks": 0}, 1), ({"forks": 0, "releases": 0}, 2)])
def test_exit_codes(facts, monkeypatch, capsys, change, code):
    monkeypatch.setattr(cli, "GitHub", lambda: Source(facts(**change)))
    assert cli.main(["check", "someone/tool"]) == code
    assert cli.main(["check", "someone/tool", "--json"]) == code
    assert '"answer"' in capsys.readouterr().out


def test_a_failed_check_is_not_an_all_clear(monkeypatch, capsys):
    monkeypatch.setattr(cli, "GitHub", lambda: Source(None))
    assert cli.main(["check", "a/b"]) == 3 and "hourly limit" in capsys.readouterr().err


def test_the_agent_tool(facts):
    pytest.importorskip("mcp")
    from repo_check.server import build
    ask = lambda source: asyncio.run(build(source).call_tool("check_github_project", {"project": "a/b"}))  # noqa: E731
    assert "STOP" in str(ask(Source(facts(forks=0, releases=0))))
    assert "NOT_CHECKED" in str(ask(Source(None)))


def test_results_carry_no_names(facts, tmp_path):
    path = tmp_path / "cases.jsonl"
    rows = [{"id": "f-1", "fake": True, "group": "f", "facts": facts(name="bad/copy", forks=0, releases=0).to_dict()},
            {"id": "g-1", "fake": False, "group": "g", "facts": facts(name="good/tool").to_dict()}]
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    done = evaluate(load(path))
    assert done["summary"]["fake"]["STOP"] == 1 and done["summary"]["genuine"]["NOTHING_FOUND"] == 1
    assert "bad" not in json.dumps(done) and "good" not in json.dumps(done)
    assert evaluate(load(path), ignore=frozenset({"stars_no_forks"}))["summary"]["fake"]["CAREFUL"] == 1
