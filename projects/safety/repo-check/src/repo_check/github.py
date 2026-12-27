"""Collect the facts about one project from GitHub's public API: five small requests, plus the linked page."""
from __future__ import annotations

import base64
import os
import re
from datetime import datetime, timezone

import httpx

from .facts import Facts
from .pages import own_site, read_page

API = "https://api.github.com"
_NAME = re.compile(r"^(?:https?://)?(?:www\.)?(?:github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/?#].*)?$")


class GitHubError(RuntimeError):
    pass


def parse_name(text: str) -> str:
    """owner/project from a link, a clone address or owner/project."""
    m = _NAME.match(text.strip().removeprefix("git+").removeprefix("git@github.com:"))
    if not m:
        raise GitHubError(f"not a GitHub project: {text!r}")
    return f"{m[1]}/{m[2]}"


def plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.casefold())


class GitHub:
    def __init__(self, token: str = "", transport: httpx.BaseTransport | None = None):
        token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "repo-check"}
        self.api = httpx.Client(base_url=API, transport=transport, timeout=30, follow_redirects=True,
                                headers=headers | ({"Authorization": f"Bearer {token}"} if token else {}))
        # A separate client, so that the token can never travel to a page we only want to read.
        self.web = httpx.Client(transport=transport, timeout=30, headers={"User-Agent": "repo-check"})

    def get(self, path: str, **params: str | int) -> dict | list | None:
        try:
            r = self.api.get(path, params=params)
        except httpx.HTTPError as e:
            raise GitHubError(f"cannot reach GitHub: {type(e).__name__}") from e
        if r.status_code in {403, 429} and r.headers.get("x-ratelimit-remaining") == "0":
            raise GitHubError("GitHub's hourly limit is used up. Set GITHUB_TOKEN for a higher one.")
        if r.status_code in {404, 409, 451}:
            return None
        if r.status_code >= 400:
            raise GitHubError(f"GitHub answered {r.status_code} for {path}")
        return r.json()

    def facts(self, text: str) -> Facts:
        repo = self.get(f"/repos/{parse_name(text)}")
        if not isinstance(repo, dict):
            raise GitHubError(f"{text}: no such public project (it may have been removed)")
        name, notes = repo["full_name"], []         # the current name, after any rename
        owner = self.get(f"/users/{repo['owner']['login']}") or {}
        readme = self.get(f"/repos/{name}/readme")
        releases = self.get(f"/repos/{name}/releases", per_page=10) or []
        f = Facts(name=name, taken_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  created_at=repo["created_at"], owner_created_at=owner.get("created_at") or repo["created_at"],
                  stars=repo["stargazers_count"], forks=repo["forks_count"],
                  releases=sum(len(r.get("assets") or []) for r in releases),
                  forked_from=(repo.get("parent") or {}).get("full_name", ""),
                  description=repo.get("description") or "", notes=notes)
        if isinstance(readme, dict) and readme.get("content"):
            f.readme = base64.b64decode(readme["content"]).decode("utf-8", "replace")
        else:
            notes.append("no README")
        site = own_site(f.owner, f.readme, repo.get("homepage") or "")
        if site:
            f.page = read_page(site, self.web)
            if f.page is None:
                notes.append("the linked page could not be read")
        f.twin, f.twin_stars = self.twin(f)
        return f

    def twin(self, f: Facts) -> tuple[str, int]:
        """The project with the most stars that has the same name under another owner."""
        found = self.get("/search/repositories", q=f"{f.project} in:name", sort="stars", per_page=20) or {}
        for r in found.get("items", []):
            if plain(r["name"]) == plain(f.project) and r["owner"]["login"].casefold() != f.owner.casefold():
                return r["full_name"], r["stargazers_count"]
        return "", 0
