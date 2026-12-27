from itertools import combinations

from repo_check.rules import ADVICE, DOUBT, TRAP, Level, judge
from repo_check.signs import NAMES

EVERY = [set(c) for n in range(len(NAMES) + 1) for c in combinations(NAMES, n)]


def test_every_sign_belongs_to_one_group():
    assert set(NAMES) == TRAP | DOUBT and not TRAP & DOUBT


def test_one_sign_is_never_enough_to_say_stop():
    assert judge(set())[0] is Level.NOTHING_FOUND
    assert all(judge({s})[0] is Level.CAREFUL for s in NAMES)


def test_a_further_sign_never_makes_it_look_better():
    assert all(judge(s | {extra})[0] >= judge(s)[0] for s in EVERY for extra in NAMES)


def test_the_two_known_families_are_stopped():
    assert judge({"paste_command", "new_owner", "stars_no_forks"})[0] is Level.STOP
    assert judge({"hidden_page", "installer_elsewhere"})[0] is Level.STOP       # an old account, no star sign needed


def test_a_young_honest_project_is_not_stopped():
    assert judge({"new_owner", "stars_no_forks"})[0] is Level.CAREFUL
    assert judge({"paste_command", "new_owner"})[0] is Level.CAREFUL
    # Test round 1: a new language called Ocelot and an editor called Quack were stopped for their names.
    assert judge({"borrowed_name", "new_owner"})[0] is Level.CAREFUL


def test_no_answer_says_safe():
    assert "safe" not in " ".join(ADVICE[Level.NOTHING_FOUND]).casefold() and set(ADVICE) == set(Level)
