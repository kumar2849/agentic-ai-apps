import base64

import httpx
import pytest
from conftest import FAKE_PAGE, FAKE_SCRIPT

from repo_check.checker import check
from repo_check.github import GitHub, GitHubError, parse_name
from repo_check.pages import own_site, scrambled_length
from repo_check.rules import Level

README = "# Tool for Windows 11\n[Start the Installer](https://Copycat.github.io/tool/)"


def world(seen=None):
    """A small GitHub that lives in this function: no network."""
    def answer(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        path, host = request.url.path, request.url.host
        if host == "copycat.github.io":
            return httpx.Response(200, text=FAKE_SCRIPT if path.endswith(".js") else FAKE_PAGE)
        if host != "api.github.com":
            raise AssertionError(f"must not be contacted: {host}")
        return {
            "/repos/copycat/tool": httpx.Response(200, json={
                "full_name": "copycat/tool", "owner": {"login": "copycat"}, "created_at": "2026-12-22T22:30:00Z",
                "stargazers_count": 419, "forks_count": 0, "description": "Tool", "homepage": None}),
            "/users/copycat": httpx.Response(200, json={"created_at": "2026-12-21T09:00:00Z"}),
            "/repos/copycat/tool/readme": httpx.Response(200, json={
                "content": base64.b64encode(README.encode()).decode()}),
            "/repos/copycat/tool/releases": httpx.Response(200, json=[]),
            "/search/repositories": httpx.Response(200, json={"items": [
                {"name": "tool-kit", "full_name": "x/tool-kit", "owner": {"login": "x"}, "stargazers_count": 200_000},
                {"name": "Tool", "full_name": "real/Tool", "owner": {"login": "real"}, "stargazers_count": 151_224}]}),
        }.get(path, httpx.Response(404))
    return httpx.MockTransport(answer)


def test_a_copy_is_stopped_with_proof():
    report = check(GitHub(transport=world()).facts("https://github.com/copycat/tool"))
    proof = {s.id: s.proof for s in report.signs}
    assert report.level is Level.STOP
    assert proof["paste_command"] == "“Press Win + X”" and proof["false_badge"] == "“Verified by GitHub”"
    assert proof["borrowed_name"].startswith("real/Tool has 151,224 stars")


def test_the_token_never_leaves_github():
    seen = []
    GitHub(token="secret", transport=world(seen)).facts("copycat/tool")
    assert {r.url.host for r in seen} == {"api.github.com", "copycat.github.io"}
    assert all(("authorization" in r.headers) == (r.url.host == "api.github.com") for r in seen)


def test_only_the_owners_own_github_page_is_opened():
    assert own_site("me", "[docs](https://me.github.io/tool/#start)") == "https://me.github.io/tool/"
    assert own_site("me", "[a](https://other.github.io/x) [b](https://example.com/setup.exe)") == ""
    assert own_site("me", "[a](https://me.github.io.example.com/x)") == ""


def test_a_locked_page_is_noticed_and_an_inline_picture_is_not():
    block = "Qm9keQ" * 1000
    assert scrambled_length(f"var a='{block}';b=atob(a);c[i]=b.charCodeAt(i)^k[i%9]") == 6000
    assert scrambled_length(f"<img src='data:image/png;base64,{block}'>") == 0


@pytest.mark.parametrize("text", ["a/b", "https://github.com/a/b", "github.com/a/b/tree/main/x",
                                  "git@github.com:a/b.git", "git+https://github.com/a/b.git"])
def test_names(text):
    assert parse_name(text) == "a/b"


def test_what_is_missing_is_an_error_not_an_all_clear():
    with pytest.raises(GitHubError):
        GitHub(transport=world()).facts("no/where")
    with pytest.raises(GitHubError):
        parse_name("not a project")
    limit = httpx.MockTransport(lambda r: httpx.Response(403, headers={"x-ratelimit-remaining": "0"}))
    with pytest.raises(GitHubError, match="hourly limit"):
        GitHub(transport=limit).facts("a/b")
