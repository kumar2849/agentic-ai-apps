import json

import httpx
import pytest

from scam_checker import cli
from scam_checker.baselines import ask, keywords
from scam_checker.checker import Checker
from scam_checker.evaluate import evaluate, load
from scam_checker.model import ModelError, OpenAICompatible, ScriptedModel
from scam_checker.spotter import system_prompt, user_prompt
from scam_checker.tactics import ORDINARY, TACTICS, Level
from scam_checker.transcript import CALLER, YOU, Turn, parse, parse_cases

LINES = {  # what a good model says about each caller line
    "This is Inspector Verma from the police.": "official | Inspector Verma from the police",
    "Your SIM was used in a crime.": "accuses | used in a crime",
    "Do not tell your family.": "isolates | Do not tell your family",
    "Send the money to this account.": "wants_money | Send the money to this account",
    "Your parcel is at the gate.": "none",
}


def spotter(user):
    new = user.splitlines()[-1].removeprefix("NEW Caller: ")
    return LINES[new]


def call(*lines):
    return [Turn(CALLER, line) for line in lines]


def test_it_warns_before_the_money_is_asked_for():
    c = Checker(ScriptedModel(spotter))
    updates = [c.hear(t) for t in call(*list(LINES)[:4])]
    assert [u.level for u in updates] == [Level.OK, Level.CAREFUL, Level.SCAM, Level.SCAM]
    assert [u.raised for u in updates] == [False, True, True, False]
    assert c.first_demand() == 4


def test_a_warning_is_not_taken_back_and_genuine_calls_stay_quiet():
    c = Checker(ScriptedModel(spotter))
    for t in call(*list(LINES)):
        c.hear(t)
    assert c.level is Level.SCAM
    quiet = Checker(ScriptedModel(spotter))
    assert quiet.hear(Turn(CALLER, "Your parcel is at the gate.")).level is Level.OK


def test_your_own_words_are_never_evidence_and_never_sent_alone():
    c = Checker(ScriptedModel(lambda user: pytest.fail("the model was asked about the listener's words")))
    assert c.hear(Turn(YOU, "Will the police arrest me?")).new == []


def test_an_invented_quote_changes_nothing():
    c = Checker(ScriptedModel(lambda user: "threatens | we will arrest you\nwants_money | send one lakh"))
    u = c.hear(Turn(CALLER, "Hello, good morning."))
    assert u.level is Level.OK and len(u.dropped) == 2


def test_the_prompt_lists_every_move_and_marks_only_the_newest_line():
    assert all(name in system_prompt() for name in [*TACTICS, *ORDINARY])
    prompt = user_prompt([Turn(CALLER, str(i)) for i in range(20)], window=6)
    assert prompt.splitlines() == [f"Caller: {i}" for i in range(14, 19)] + ["NEW Caller: 19"]


def test_transcripts_messages_and_cases_are_read():
    assert parse("Caller: Hi\nMe: Who is it?") == [Turn(CALLER, "Hi"), Turn(YOU, "Who is it?")]
    assert parse("caller: Hi there. receiver: Yes? caller: Bye") == [
        Turn(CALLER, "Hi there."), Turn(YOU, "Yes?"), Turn(CALLER, "Bye")]
    assert parse("You won a prize!\nNote: pay the tax first") == call("You won a prize!", "Note: pay the tax first")
    case, = parse_cases("# made up\n=== a1 | scam | otp | en\nC: Hello\nY: Hi\n")
    assert case.scam and [t.speaker for t in case.turns] == [CALLER, YOU]
    with pytest.raises(ValueError, match="scam or genuine"):
        parse_cases("=== a1 | maybe | otp | en")


@pytest.mark.parametrize("name, scams, genuine", [("practice", 3, 5), ("india_test", 15, 15)])
def test_the_case_files_are_complete(name, scams, genuine):
    cases = load(f"cases/{name}.txt")
    assert sum(c.scam for c in cases) == scams and sum(not c.scam for c in cases) == genuine
    assert len({c.id for c in cases}) == len(cases) and all(c.turns[0].speaker == CALLER for c in cases)


def test_scoring_counts_catches_and_false_alarms(tmp_path):
    cases = parse_cases("=== s | scam | x | en\nC: police\n=== g | genuine | x | en\nC: police\n"
                        "=== h | genuine | x | en\nC: hi")
    model = ScriptedModel(lambda user: "SCAM" if "police" in user else "SAFE")
    s = evaluate(cases, "ask", model, tmp_path / "r.jsonl")
    assert (s["caught"], s["false_alarms"], s["precision"], s["recall"]) == (1, 1, 0.5, 1.0)
    assert len((tmp_path / "r.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_baselines_report_the_turn():
    turns = call("Hello", "This is the police", "Tell me the OTP")
    assert keywords(turns) == 3
    assert ask(ScriptedModel(lambda user: "SCAM" if "OTP" in user else "SAFE"), turns) == 3


def client(handler):
    return OpenAICompatible("http://x/v1", "m", "key", "none", transport=httpx.MockTransport(handler))


def test_the_client_speaks_the_chat_format_and_hides_thinking():
    def handler(request):
        body = json.loads(request.content)
        assert request.headers["Authorization"] == "Bearer key" and body["reasoning_effort"] == "none"
        assert body["temperature"] == 0 and [m["role"] for m in body["messages"]] == ["system", "user"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "<think>hm</think>none"}}]})
    assert client(handler).ask("s", "u") == "none"
    with pytest.raises(ModelError, match="HTTP 500"):
        client(lambda r: httpx.Response(500, text="no")).ask("s", "u")


def test_the_command_line_warns_and_returns_the_level(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.Settings, "client", lambda self: ScriptedModel(spotter))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "call.txt").write_text("\n".join(f"Caller: {x}" for x in list(LINES)[:3]), encoding="utf-8")
    assert cli.main(["check", "call.txt"]) == 2
    out = capsys.readouterr().out
    assert "SCAM at turn 3" in out and 'keeps you away from help: "Do not tell your family"' in out and "1930" in out
    (tmp_path / "ok.txt").write_text("Your parcel is at the gate.", encoding="utf-8")
    assert cli.main(["check", "ok.txt"]) == 0
    assert cli.main(["check", "missing.txt"]) == 3
