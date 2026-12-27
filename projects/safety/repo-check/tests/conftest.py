import pytest

from repo_check.facts import Facts, Page


@pytest.fixture
def facts():
    """An ordinary, healthy project. Tests change one thing at a time."""
    def make(**change) -> Facts:
        base = dict(name="someone/tool", taken_at="2026-12-27T06:00:00+00:00", created_at="2025-01-01T00:00:00Z",
                    owner_created_at="2020-01-01T00:00:00Z", stars=300, forks=20, releases=3,
                    readme="# Tool\nRuns on Windows 11. Download it from the releases page.",
                    page=Page("https://someone.github.io/tool/", "Tool documentation"))
        return Facts(**(base | change))
    return make


FAKE_PAGE = """<html><h1>Install Tool for Windows 10/11</h1><script src="assets/dom.js"></script></html>"""
FAKE_SCRIPT = r"""(function(){var P=['<b>Verified by GitHub<\/b>','<div>Press <kbd>Win<\/kbd> + <kbd>X<\/kbd><\/div>',
'<div>Pick Windows PowerShell or Terminal<\/div>','<div>Paste with <kbd>Ctrl<\/kbd> + <kbd>V<\/kbd> and press
 Enter<\/div>'];})()"""
