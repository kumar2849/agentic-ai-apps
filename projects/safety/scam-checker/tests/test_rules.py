from itertools import combinations

import pytest

from scam_checker.advice import advice
from scam_checker.tactics import DEMANDS, ORDINARY, TACTICS, Level, judge


@pytest.mark.parametrize("found, level", [
    (set(), Level.OK),
    ({"official"}, Level.OK),                                       # a real bank or police station introduces itself
    ({"threatens"}, Level.OK),                                      # "after the tenth a late fee applies"
    ({"official", "accuses"}, Level.CAREFUL),
    ({"wants_secret"}, Level.CAREFUL),
    ({"you_won"}, Level.CAREFUL),
    ({"official", "accuses", "isolates"}, Level.SCAM),              # digital arrest, before any money is asked for
    ({"official", "wants_secret"}, Level.SCAM),
    ({"threatens", "wants_control"}, Level.SCAM),
    ({"you_won", "wants_money"}, Level.SCAM),
    ({"rushes", "wants_money"}, Level.SCAM),
    ({"you_won", "rushes"}, Level.SCAM),
])
def test_verdicts(found, level):
    assert judge(found)[0] is level


def test_more_evidence_never_lowers_the_verdict():
    ids = list(TACTICS)
    for size in range(len(ids)):
        for combo in combinations(ids, size):
            base = judge(set(combo))[0]
            assert all(judge(set(combo) | {extra})[0] >= base for extra in ids)


def test_no_single_move_is_called_a_scam():
    assert all(judge({t})[0] < Level.SCAM for t in TACTICS)


def test_every_rule_uses_known_moves():
    assert set(TACTICS) >= DEMANDS and not set(ORDINARY) & set(TACTICS)


def test_advice_is_fixed_text_that_fits_the_moves():
    assert advice(Level.OK, set()) == []
    lines = " ".join(advice(Level.SCAM, {"official", "threatens", "wants_secret"}, "in"))
    assert "Hang up" in lines and "1930" in lines and "OTP" in lines and "arrest" in lines
    assert "1930" not in " ".join(advice(Level.SCAM, {"wants_money"}, "us"))
