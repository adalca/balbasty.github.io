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

CACHE = ROOT / ".cache" / "github.json"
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


def _fetch_repo(name: str) -> dict[str, Any] | None:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{name}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "website-build"},
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.load(r)
    except Exception:  # offline, rate-limited, ... -> fall back to cache
        return None
    return {
        k: data.get(k)
        for k in ("full_name", "html_url", "description", "language",
                  "stargazers_count", "forks_count", "archived")
    }


def github_repos(names: list[str]) -> dict[str, dict[str, Any]]:
    """Metadata of GitHub repositories, cached on disk."""
    cache: dict[str, Any] = {}
    if CACHE.exists():
        try:
            cache = json.loads(CACHE.read_text())
        except ValueError:
            cache = {}
    now = time.time()
    changed = False
    out = {}
    for name in names:
        entry = cache.get(name)
        if not entry or now - entry.get("_fetched", 0) > CACHE_TTL:
            fresh = _fetch_repo(name)
            if fresh:
                entry = {**fresh, "_fetched": now}
                cache[name] = entry
                changed = True
        out[name] = entry or {}
    if changed:
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(cache, indent=1))
    return out


def opensource(sections: list[dict[str, Any]]) -> str:
    names = []
    for s in sections:
        for r in s.get("repos", []):
            names.append(r if isinstance(r, str) else r["name"])
    meta = github_repos(names)
    total_stars = sum(m.get("stargazers_count") or 0 for m in meta.values())
    total_forks = sum(m.get("forks_count") or 0 for m in meta.values())

    def tile(svg: str, value: int, label: str) -> str:
        return (
            f'<div class="os-stat">{icon(svg)}<div><strong>{value}</strong>'
            f"<span>{label}</span></div></div>"
        )

    out = []
    if any(meta.values()):  # GitHub metadata available (online or cached)
        out += [
            '<div class="os-stats">'
            + tile("lucide/book-marked", len(names), "Repositories")
            + tile("lucide/star", total_stars, "Stars")
            + tile("lucide/git-fork", total_forks, "Forks")
            + "</div>",
            "",
        ]
    for s in sections:
        out += [f"## {s['title']}", ""]
        if s.get("description"):
            out += [s["description"], ""]
        cards = []
        for r in s.get("repos", []):
            r = {"name": r} if isinstance(r, str) else dict(r)
            m = {**meta.get(r["name"], {}), **{k: v for k, v in r.items() if k != "name"}}
            url = m.get("html_url") or f"https://github.com/{r['name']}"
            owner, _, short = r["name"].partition("/")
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
            cards.append(
                "<li>"
                f'<p class="os-name">{icon("fontawesome/brands/github")}'
                f'<a href="{esc(url)}"><span class="os-owner">{esc(owner)}/</span>{esc(title)}</a></p>'
                f'<p class="os-desc">{esc(m.get("description") or "")}</p>'
                f'<p class="os-meta">{"".join(stats)}</p>'
                "</li>"
            )
        out += ['<div class="grid cards os-cards"><ul>' + "".join(cards) + "</ul></div>", ""]
    return "\n".join(out)
