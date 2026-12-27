from repo_check.facts import Page
from repo_check.signs import find_signs


def ids(f):
    return {s.id for s in find_signs(f)}


def test_a_healthy_project_has_no_signs(facts):
    assert ids(facts()) == set()


def test_stars_without_a_single_fork(facts):
    assert ids(facts(forks=0)) == {"stars_no_forks"}
    assert ids(facts(forks=0, stars=12)) == set()               # small projects often have no forks


def test_a_new_account(facts):
    f = facts(owner_created_at="2026-12-21T10:00:00Z")
    assert ids(f) == {"new_owner"} and "2026-12-21, 5 days" in find_signs(f)[0].proof


def test_age_counts_from_the_day_of_the_check(facts):
    assert ids(facts(owner_created_at="2026-12-21T10:00:00Z", taken_at="2027-12-27T06:00:00+00:00")) == set()


def test_a_borrowed_name(facts):
    assert ids(facts(twin="real/tool", twin_stars=151_224)) == {"borrowed_name"}
    assert ids(facts(twin="real/tool", twin_stars=151_224, forked_from="real/tool")) == set()     # an honest fork
    assert ids(facts(twin="real/tool", twin_stars=900)) == set()                                  # not a known project
    assert ids(facts(twin="real/tool", twin_stars=2_000)) == set()                                # similar size: chance


def test_a_windows_app_that_is_not_on_the_release_page(facts):
    assert ids(facts(releases=0)) == {"installer_elsewhere"}
    assert ids(facts(releases=0, page=None)) == set()
    assert ids(facts(releases=0, readme="# Tool\nA Python library. Install it with pip.")) == set()


def test_a_page_that_makes_you_run_a_command(facts):
    f = facts(page=Page("x", "Pick Windows PowerShell · Paste with Ctrl + V and press Enter · ok"))
    assert ids(f) == {"paste_command"}
    assert find_signs(f)[0].proof == "“Paste with Ctrl + V and press Enter”"
    assert ids(facts(page=Page("x", "Paste your text and press Enter"))) == set()                 # no command window


def test_a_page_that_hides_itself_or_vouches_for_itself(facts):
    assert ids(facts(page=Page("x", "", scrambled=16_969))) == {"hidden_page"}
    assert ids(facts(page=Page("x", "Version 2 · Verified by GitHub · Trusted repository"))) == {"false_badge"}
