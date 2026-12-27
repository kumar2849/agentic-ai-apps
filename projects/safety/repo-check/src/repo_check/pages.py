"""Read the page a project sends you to, as text, without running anything on it.

Fake installers keep the project page clean and put the trap one click away, on a free GitHub Pages site. So the check
has to look there. It only follows links to *.github.io, only over https, takes a few small files, and never executes
a script: a script is just more text to read.
"""
from __future__ import annotations

import html
import re
from urllib.parse import urljoin, urlsplit

import httpx

from .facts import Page

MAX_BYTES = 1_000_000
MAX_SCRIPTS = 3
_LINK = re.compile(r"""\]\(\s*<?(https?://[^)\s>]+)|(?:href|src)\s*=\s*["'](https?://[^"']+)["']""", re.I)
_SCRIPT = re.compile(r"""<script[^>]+src\s*=\s*["']([^"']+)["']""", re.I)
_CODED = re.compile(r"(?<!base64,)[A-Za-z0-9+/=%_-]{4000,}")


def own_site(owner: str, readme: str, homepage: str = "") -> str:
    """The first link to the owner's own GitHub Pages site, or an empty string."""
    links = [a or b for a, b in _LINK.findall(readme)]
    for url in [*links, homepage or ""]:
        parts = urlsplit(url)
        if (parts.hostname or "").casefold() == f"{owner}.github.io".casefold():
            return parts._replace(scheme="https", fragment="").geturl()
    return ""


def words_of(source: str) -> str:
    """Visible words of HTML, also when the HTML sits inside a script as escaped strings."""
    source = re.sub(r"\\[rnt]", " ", source.replace("<\\/", "</"))
    source = re.sub(r"<(style|svg)\b.*?</\1>", " ", source, flags=re.S | re.I)
    source = html.unescape(re.sub(r"<[^>]*>", " ", source))
    source = re.sub(r"\S*\d[\d.]*[a-z-]?[\d.]+\S{8,}", " ", source)          # what is left of drawings
    source = source.replace("\\'", "'")
    source = re.sub(r"""(['"])\s*,\s*\1|\[\s*['"]|['"]\s*\]""", " · ", source)      # a page kept in pieces
    return re.sub(r"(?:\s*·\s*)+", " · ", re.sub(r"\s+", " ", source)).strip()


def scrambled_length(source: str) -> int:
    """Length of the coded block, if the page decodes one with a key before it shows anything; otherwise 0."""
    if not all(mark in source for mark in ("atob(", "charCodeAt", "^")):
        return 0
    return max((len(m) for m in _CODED.findall(source)), default=0)


def read_page(url: str, client: httpx.Client) -> Page | None:
    source = _get(url, client)
    if source is None:
        return None
    scripts = []
    for src in _SCRIPT.findall(source)[:MAX_SCRIPTS]:
        full = urljoin(url, html.unescape(src))
        if urlsplit(full).hostname == urlsplit(url).hostname:
            scripts.append(_get(full, client) or "")
    everything = "\n".join([source, *scripts])
    # Coded blocks and program code are not words a visitor reads; keep the record small.
    text = words_of(_CODED.sub(" ", everything))
    return Page(url, text[:40_000], scrambled_length(everything))


def _get(url: str, client: httpx.Client) -> str | None:
    if urlsplit(url).scheme != "https" or not (urlsplit(url).hostname or "").endswith(".github.io"):
        return None
    try:
        with client.stream("GET", url, follow_redirects=False) as r:
            if r.status_code != 200:
                return None
            body = b""
            for chunk in r.iter_bytes():
                body += chunk
                if len(body) >= MAX_BYTES:
                    break
            return body[:MAX_BYTES].decode("utf-8", "replace")
    except httpx.HTTPError:
        return None
