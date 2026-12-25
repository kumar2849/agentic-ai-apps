import pytest

from deskpilot.commands import parse
from deskpilot.safety import SafetyGate
from deskpilot.testing import sample_elements
from deskpilot.types import Observation, Verdict


def obs(window="Untitled - Notepad", elements=None):
    return Observation(window, sample_elements() if elements is None else elements, 1920, 1080)


@pytest.mark.parametrize("line, verdict", [
    ("click 1", Verdict.ALLOW),                          # File menu
    ("click 4", Verdict.ALLOW),                          # Save
    ("click 5", Verdict.CONFIRM),                        # Delete all
    ("click 99", Verdict.BLOCK),                         # not on screen
    ("click 7", Verdict.BLOCK),                          # disabled
    ('type 6 "hunter2"', Verdict.BLOCK),                 # password field
    ('type 3 "api_key=sk-123"', Verdict.BLOCK),          # looks like a secret
    ('type 3 "hello"', Verdict.ALLOW),
    ("click_xy 100 100", Verdict.CONFIRM),               # pixel: nothing to check
    ("click_xy 5000 100", Verdict.BLOCK),                # off screen
    ("key alt+f4", Verdict.CONFIRM),
    ("key shift+delete", Verdict.BLOCK),
    ('open "powershell"', Verdict.CONFIRM),
    ('open "notepad"', Verdict.ALLOW),
    ("wait 1", Verdict.ALLOW),
    ('done "ok"', Verdict.ALLOW),
])
def test_default_policy(line, verdict):
    assert SafetyGate().judge(parse(line), obs()).verdict is verdict


def test_typing_into_a_shell_needs_confirmation_unless_allowed():
    shell = obs("Windows PowerShell")
    assert SafetyGate().judge(parse('type "dir"'), shell).verdict is Verdict.CONFIRM
    assert SafetyGate(allow_shell=True).judge(parse('type "dir"'), shell).verdict is Verdict.ALLOW


def test_untargeted_type_into_focused_password_is_blocked():
    elements = [e for e in sample_elements() if e.id != 3]               # nothing else focused
    focused_pw = [e if e.id != 6 else type(e)(**{**e.__dict__, "focused": True}) for e in elements]
    assert SafetyGate().judge(parse('type "secret"'), obs(elements=focused_pw)).verdict is Verdict.BLOCK


def test_policy_all_and_none():
    assert SafetyGate("all").judge(parse("click 1"), obs()).verdict is Verdict.CONFIRM
    assert SafetyGate("none").judge(parse("click 5"), obs()).verdict is Verdict.ALLOW
    assert SafetyGate("none").judge(parse("key shift+delete"), obs()).verdict is Verdict.BLOCK   # always blocked


def test_unknown_policy():
    with pytest.raises(ValueError):
        SafetyGate("yolo")
