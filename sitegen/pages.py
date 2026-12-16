"""Renderers for the news, CV and open-source pages."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import time
import urllib.request
from pathlib import Path
from typing import Any

import markdown
import yaml

from . import ROOT
from .icons import icon

esc = html.escape


def load_yaml(path: str | Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def md(text: str, inline: bool = False) -> str:
    """Render a Markdown snippet to HTML."""
    out = markdown.markdown(str(text), extensions=["attr_list", "sane_lists"])
    if inline and out.startswith("<p>") and out.endswith("</p>") and out.count("<p>") == 1:
        out = out[3:-4]
    return out


# ---------------------------------------------------------------------------
# News
# ---------------------------------------------------------------------------


def _date(value: Any) -> dt.date:
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value))


def news_item(item: dict[str, Any]) -> str:
    date = _date(item["date"])
    return (
        '<div class="news-item">'
        f'<time datetime="{date.isoformat()}">{date.strftime("%b %d, %Y")}</time>'
        f'<div class="news-text">{md(item["text"])}</div>'
        "</div>"
    )


def news(items: list[dict[str, Any]], limit: int | None = None, by_year: bool = False) -> str:
    items = sorted(items, key=lambda i: _date(i["date"]), reverse=True)
    if limit:
        items = items[:limit]
    if not by_year:
        return '<div class="news-list">' + "".join(news_item(i) for i in items) + "</div>"
    out = []
    years: dict[int, list] = {}
    for i in items:
        years.setdefault(_date(i["date"]).year, []).append(i)
    for year, group in years.items():
        out += [f"## {year}", ""]
        out += ['<div class="news-list">' + "".join(news_item(i) for i in group) + "</div>", ""]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# CV
# ---------------------------------------------------------------------------


def cv(sections: list[dict[str, Any]]) -> str:
    out = []
    for section in sections:
        svg = icon(section["icon"]) if section.get("icon") else ""
        out += [f"## {svg} {section['title']}" if svg else f"## {section['title']}", ""]
        entries = []
        for e in section.get("entries", []):
            title = f'<span class="cv-title">{md(e["title"], inline=True)}</span>'
            place = ""
            if e.get("place"):
                place = esc(e["place"])
                if e.get("url"):
                    place = f'<a href="{esc(e["url"])}">{place}</a>'
                place = f' <span class="cv-at">at</span> <span class="cv-place">{place}</span>'
            elif e.get("url"):
                title = f'<a href="{esc(e["url"])}">{title}</a>'
            loc = f'<span class="cv-location">{esc(e["location"])}</span>' if e.get("location") else ""
            details = ""
            if e.get("details"):
                details = "<ul>" + "".join(f"<li>{md(d, inline=True)}</li>" for d in e["details"]) + "</ul>"
            entries.append(
                '<div class="cv-entry">'
                f'<div class="cv-period">{esc(str(e.get("period", "")))}</div>'
                f'<div class="cv-body"><div class="cv-head">{title}{place}</div>{loc}{details}</div>'
                "</div>"
            )
        out += ['<div class="cv-section">' + "".join(entries) + "</div>", ""]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Open source
# ---------------------------------------------------------------------------

CACHE = ROOT / ".sitegen-cache" / "github.json"
CACHE_TTL = 24 * 3600

LANG_COLORS = {
    "Python": "#3572A5",
    "Jupyter Notebook": "#DA5B0B",
    "MATLAB": "#e16737",
    "C++": "#f34b7d",
    "C": "#555555",
    "Cuda": "#3A4E3A",
    "Shell": "#89e051",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Julia": "#a270ba",
    "R": "#198CE7",
    "HTML": "#e34c26",
}


_REPO_FIELDS = ("full_name", "html_url", "description", "language",
                "stargazers_count", "forks_count", "archived", "fork")


def _api(path: str) -> Any | None:
    req = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "website-build"},
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)
    except Exception:  # offline, rate-limited, ... -> fall back to cache
        return None


def _repo_info(data: dict[str, Any]) -> dict[str, Any]:
    return {k: data.get(k) for k in _REPO_FIELDS}


class GitHubCache:
    """GitHub API answers, cached on disk for a day (``.sitegen-cache/github.json``)."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        if CACHE.exists():
            try:
                self.data = json.loads(CACHE.read_text())
            except ValueError:
                self.data = {}
        self.changed = False

    def get(self, key: str, fetch) -> Any:
        now = time.time()
        entry = self.data.get(key)
        if not entry or now - entry.get("_fetched", 0) > CACHE_TTL:
            fresh = fetch()
            if fresh is not None:
                entry = {"value": fresh, "_fetched": now}
                self.data[key] = entry
                self.changed = True
        return (entry or {}).get("value")

    def repo(self, name: str) -> dict[str, Any]:
        return self.get(name, lambda: (lambda d: d and _repo_info(d))(_api(f"repos/{name}"))) or {}

    def account(self, account: str) -> list[dict[str, Any]] | None:
        """Public repositories owned by a user or organization."""
        def fetch():
            repos, page = [], 1
            while True:
                batch = _api(f"users/{account}/repos?type=owner&per_page=100&page={page}")
                if batch is None:
                    return None
                repos += [_repo_info(r) for r in batch]
                if len(batch) < 100:
                    return repos
                page += 1
        return self.get(f"account:{account}", fetch)

    def save(self) -> None:
        if self.changed:
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_text(json.dumps(self.data, indent=1))


def _section_repos(section: dict[str, Any], gh: GitHubCache) -> list[dict[str, Any]]:
    """Repositories of a section.

    * ``repos`` only: the listed repositories (``owner/name``), in order.
    * ``account`` only: every public repository of the account, most starred
      first (minus forks, archived, ``.github``..., ``exclude``, ``min_stars``).
    * ``account`` + ``repos``: only the listed repositories of the account, in
      order; names may be short (``name``) or full (``owner/name``).
    """
    account = section.get("account")
    listing = {}
    if account:
        listing = {m["full_name"].lower(): m for m in gh.account(account) or []}

    entries = []
    for r in section.get("repos", []):
        r = {"name": r} if isinstance(r, str) else dict(r)
        if account and "/" not in r["name"]:
            r["name"] = f"{account}/{r['name']}"
        entries.append(r)

    if entries:
        repos = []
        for r in entries:
            meta = listing.get(r["name"].lower()) or gh.repo(r["name"])
            repos.append({**meta, **r})
        return repos

    if not account:
        return []
    exclude = {e.lower() for e in section.get("exclude", [])}
    min_stars = section.get("min_stars", 0)
    repos = []
    for m in listing.values():
        short = m["full_name"].split("/", 1)[1]
        if (m.get("fork") or m.get("archived") or short.startswith(".")
                or short.lower() in exclude or m["full_name"].lower() in exclude
                or (m.get("stargazers_count") or 0) < min_stars):
            continue
        repos.append({**m, "name": m["full_name"]})
    repos.sort(key=lambda m: (-(m.get("stargazers_count") or 0), m["name"].lower()))
    return repos


def _card(m: dict[str, Any]) -> str:
    url = m.get("html_url") or f"https://github.com/{m['name']}"
    owner, _, short = m["name"].partition("/")
    title = m.get("title") or short
    lang = m.get("language")
    stats = []
    if lang:
        color = LANG_COLORS.get(lang, "var(--md-default-fg-color--light)")
        stats.append(f'<span><i class="os-lang" style="background:{color}"></i>{esc(lang)}</span>')
    if m.get("stargazers_count") is not None:
        stats.append(f'<span>{icon("lucide/star")}{m["stargazers_count"]}</span>')
    if m.get("forks_count") is not None:
        stats.append(f'<span>{icon("lucide/git-fork")}{m["forks_count"]}</span>')
    return (
        "<li>"
        f'<p class="os-name">{icon("fontawesome/brands/github")}'
        f'<a href="{esc(url)}"><span class="os-owner">{esc(owner)}/</span>{esc(title)}</a></p>'
        f'<p class="os-desc">{esc(m.get("description") or "")}</p>'
        f'<p class="os-meta">{"".join(stats)}</p>'
        "</li>"
    )


def opensource(sections: list[dict[str, Any]]) -> str:
    gh = GitHubCache()
    resolved = [(s, _section_repos(s, gh)) for s in sections]
    gh.save()
    all_repos = {r["name"]: r for _, repos in resolved for r in repos}
    have_meta = any(r.get("full_name") for r in all_repos.values())
    total_stars = sum(r.get("stargazers_count") or 0 for r in all_repos.values())
    total_forks = sum(r.get("forks_count") or 0 for r in all_repos.values())

    def tile(svg: str, value: int, label: str) -> str:
        return (
            f'<div class="os-stat">{icon(svg)}<div><strong>{value}</strong>'
            f"<span>{label}</span></div></div>"
        )

    out = []
    if have_meta:  # GitHub metadata available (online or cached)
        out += [
            '<div class="os-stats">'
            + tile("lucide/book-marked", len(all_repos), "Repositories")
            + tile("lucide/star", total_stars, "Stars")
            + tile("lucide/git-fork", total_forks, "Forks")
            + "</div>",
            "",
        ]
    for s, repos in resolved:
        out += [f"## {s['title']}", ""]
        if s.get("description"):
            out += [s["description"], ""]
        if s.get("account"):
            acc = s["account"]
            out += [f'<p class="os-account">{icon("fontawesome/brands/github")}'
                    f'<a href="https://github.com/{esc(acc)}">github.com/{esc(acc)}</a></p>', ""]
        if repos:
            out += ['<div class="grid cards os-cards"><ul>'
                    + "".join(_card(r) for r in repos) + "</ul></div>", ""]
    return "\n".join(out)
