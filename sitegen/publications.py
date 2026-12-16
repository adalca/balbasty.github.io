"""Publication library: load ``data/publications.yaml``, render it, export it.

Schema of one entry (only ``key``, ``title``, ``authors`` and ``year`` are
required)::

    - key: balbastre2021model          # BibTeX key, also the HTML anchor
      type: article                    # BibTeX type (article, inproceedings,
                                       #   incollection, phdthesis, misc...)
      category: journal                # optional: journal | conference |
                                       #   preprint | thesis | other
                                       #   (guessed from type/venue if absent)
      title: A model of...
      authors:                         # "Last, First" + optional mark symbol
        - Balbastre, Yaël †            #   († * ‡ ... see `marks` below)
        - Brudfors, Mikael †
        - others                       # -> "et al." / "and others"
      venue: MedIA                     # short label shown in the badge
      journal: Medical Image Analysis  # or booktitle / school
      volume: 73
      number: 2
      pages: "102149"
      year: 2021
      publisher: Elsevier
      doi: 10.1016/j.media.2021.102149 # bare DOI, no https://doi.org/
      arxiv: "2102.01604"              # arXiv identifier
      biorxiv: 10.1101/2021.01.01.1234 # bioRxiv DOI
      url: https://...                 # main link (title link)
      links:                           # extra buttons (any label works)
        pdf: https://...
        code: https://github.com/...
        data: https://...
      highlights:                      # awards, press, talks...
        - text: Best paper award
          url: https://...
      selected: true                   # shown on the home page
      abstract: >
        ...

Top-level keys of the YAML file: ``me`` (name variants used to highlight
the site owner), ``marks`` (author mark legend), ``people`` (co-author
homepages) and ``publications`` (the list of entries).
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from . import bibtex
from .icons import icon

# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

CATEGORIES = {
    "journal": "Journal",
    "conference": "Conference",
    "preprint": "Preprint",
    "thesis": "Thesis",
    "other": "Other",
}

_PREPRINT_RE = re.compile(r"arxiv|biorxiv|medrxiv|preprint|ssrn|osf", re.I)
_MARKS_RE = re.compile(r"\s*([†‡*§¶#]+)\s*$")


def load(path: str | Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    data.setdefault("me", [])
    data.setdefault("marks", {})
    data.setdefault("people", {})
    data.setdefault("publications", [])
    for entry in data["publications"]:
        entry.setdefault("category", guess_category(entry))
    return data


def guess_category(entry: dict[str, Any]) -> str:
    etype = entry.get("type", "article")
    if etype in ("phdthesis", "mastersthesis"):
        return "thesis"
    container = " ".join(
        str(entry.get(k, "")) for k in ("venue", "journal", "booktitle")
    )
    if _PREPRINT_RE.search(container):
        return "preprint"
    if etype in ("inproceedings", "conference", "proceedings"):
        return "conference"
    if etype in ("article",):
        return "journal"
    return "other"


# ---------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------


def split_mark(author: str) -> tuple[str, str]:
    """``"Balbastre, Yaël †"`` -> ``("Balbastre, Yaël", "†")``."""
    m = _MARKS_RE.search(author)
    if m:
        return author[: m.start()].strip(), m.group(1)
    return author.strip(), ""


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", text.lower())


def name_key(name: str) -> tuple[str, str]:
    """Key used to compare names: (folded last name, first initial)."""
    last, _, first = name.partition(",")
    return _fold(last), _fold(first)[:1]


def display_name(name: str) -> str:
    """``"Van Leemput, Koen"`` -> ``"Koen Van Leemput"``."""
    if name == "others":
        return "et al."
    last, sep, first = name.partition(",")
    if not sep:
        return name
    return f"{first.strip()} {last.strip()}"


# ---------------------------------------------------------------------------
# BibTeX export
# ---------------------------------------------------------------------------


def _protect_title(title: str) -> str:
    """Brace-protect acronyms and CamelCase words (``{MRI}``, ``{VesSynth}``)."""

    def protect(m: re.Match) -> str:
        word = m.group(0)
        if not any(c.isupper() for c in word[1:]):
            return word
        segments = word.split("-")
        if all(len(s) > 1 and s[0].isupper() and s[1:].islower() for s in segments):
            return word  # e.g. "Domain-Randomized"
        return "{" + word + "}"

    return re.sub(r"[^\s:;,.?!()\[\]\"']+", protect, title)


def to_bibtex(
    entry: dict[str, Any],
    marks: dict[str, Any] | None = None,
    abstract: bool = False,
    wrap: int = 0,
) -> str:
    """Convert a YAML entry to a clean BibTeX entry.

    Author marks are exported as biblatex data annotations
    (``author+an = {1=cofirst; 2=cofirst}``), which can be used in LaTeX
    with ``\\ifitemannotation{cofirst}{...}{}``.
    """
    marks = marks or {}
    etype = entry.get("type", "article")
    names, annots = [], []
    for i, author in enumerate(entry.get("authors", []), start=1):
        name, mark = split_mark(author)
        names.append(name)
        for symbol in mark:
            an = (marks.get(symbol) or {}).get("annotation")
            if an:
                annots.append(f"{i}={an}")
    fields: list[tuple[str, Any]] = [
        ("author", " and ".join(names)),
        ("title", _protect_title(bibtex.escape(entry["title"]))),
    ]
    for name in ("journal", "booktitle", "series", "school"):
        if entry.get(name):
            fields.append((name, bibtex.escape(entry[name])))
    if entry.get("editors"):
        fields.append(("editor", " and ".join(entry["editors"])))
    for name in ("volume", "number"):
        fields.append((name, entry.get(name)))
    if entry.get("pages"):
        fields.append(("pages", re.sub(r"(?<=\w)-(?=\w)", "--", str(entry["pages"]))))
    for name in ("year", "month"):
        fields.append((name, entry.get(name)))
    for name in ("publisher", "address"):
        if entry.get(name):
            fields.append((name, bibtex.escape(entry[name])))
    fields.append(("doi", entry.get("doi")))
    if entry.get("arxiv"):
        fields += [("eprint", entry["arxiv"]), ("eprinttype", "arxiv")]
    fields.append(("url", entry.get("url") or doi_url(entry)))
    if abstract and entry.get("abstract"):
        fields.append(("abstract", bibtex.escape(" ".join(entry["abstract"].split()))))
    if annots:
        fields.append(("author+an", "; ".join(annots)))
    return bibtex.format_entry(etype, entry["key"], fields, wrap=wrap)


def to_bibfile(data: dict[str, Any], abstract: bool = False) -> str:
    header = (
        "% Publications of " + (data["me"][0] if data["me"] else "") + "\n"
        "% Generated from data/publications.yaml -- do not edit by hand.\n"
        "% Author marks are stored as biblatex data annotations (author+an):\n"
    )
    for symbol, mark in data["marks"].items():
        header += f"%   {mark.get('annotation')}: {symbol} {mark.get('label', '')}\n"
    body = "\n\n".join(
        to_bibtex(e, data["marks"], abstract=abstract, wrap=79)
        for e in data["publications"]
    )
    return header + "\n" + body + "\n"


def doi_url(entry: dict[str, Any]) -> str | None:
    return f"https://doi.org/{entry['doi']}" if entry.get("doi") else None


# ---------------------------------------------------------------------------
# BibTeX import
# ---------------------------------------------------------------------------

_ALFOLIO_LINKS = ("html", "pdf", "code", "data", "slides", "poster", "video", "website")


def _strip_doi(value: str) -> str:
    return re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", value.strip())


def _clean_abstract(value: str) -> str:
    value = latex_text = bibtex.latex_to_text(value)
    # bioRxiv appends competing interests / funding statements to abstracts
    latex_text = re.split(r"Competing Interest Statement", value)[0]
    return latex_text.strip()


def from_bibtex(entry: dict[str, Any]) -> dict[str, Any]:
    """Convert a parsed BibTeX entry (see ``bibtex.parse_bibtex``) to YAML."""
    e = {k: v for k, v in entry.items() if "~" not in k}
    out: dict[str, Any] = {"key": e["key"], "type": e["type"]}
    out["title"] = bibtex.latex_to_text(e.get("title", ""))
    authors = bibtex.split_authors(e.get("author", ""))
    authors = [bibtex.latex_to_text(a) if a != "others" else a for a in authors]
    annots = [a.strip() for a in e.get("author_annot", "").split(";")]
    for i, a in enumerate(annots[: len(authors)]):
        if a:
            authors[i] = f"{authors[i]} {a}"
    out["authors"] = authors
    if e.get("abbr"):
        out["venue"] = bibtex.latex_to_text(e["abbr"])
    for name in ("journal", "booktitle", "school"):
        if e.get(name):
            out[name] = bibtex.latex_to_text(e[name])
    if e.get("editor"):
        out["editors"] = [bibtex.latex_to_text(a) for a in bibtex.split_authors(e["editor"])]
    for name in ("volume", "number", "pages", "year", "month"):
        value = e.get(name) or (e.get("issue") if name == "number" else None)
        if value:
            value = bibtex.latex_to_text(value).replace("--", "-")
            out[name] = int(value) if value.isdigit() and name != "pages" else value
    publisher = e.get("publisher") or e.get("organization")
    if publisher:
        out["publisher"] = bibtex.latex_to_text(publisher)
    if e.get("address"):
        out["address"] = bibtex.latex_to_text(e["address"])
    if e.get("doi"):
        out["doi"] = _strip_doi(e["doi"])
    arxiv = e.get("arxiv")
    if not arxiv and e.get("archiveprefix", "").lower() == "arxiv":
        arxiv = e.get("eprint")
    if not arxiv and e.get("journal", "").lower().startswith("arxiv"):
        m = re.search(r"(\d{4}\.\d{4,5})", e.get("journal", "") + e.get("url", ""))
        arxiv = m.group(1) if m else None
    if arxiv:
        m = re.search(r"(\d{4}\.\d{4,5}|[a-z\-]+/\d{7})(v\d+)?$", arxiv.strip())
        out["arxiv"] = m.group(1) if m else arxiv.strip()
    if e.get("biorxiv"):
        out["biorxiv"] = _strip_doi(e["biorxiv"])
    if e.get("url"):
        out["url"] = e["url"].replace("\\_", "_").strip()
    links = {}
    for name in _ALFOLIO_LINKS:
        if e.get(name):
            url = e[name].replace("\\_", "_").strip()
            if url != out.get("url") or name == "pdf":
                links[name] = url
    # drop links that duplicate the DOI / arXiv / bioRxiv buttons
    dups = set()
    if out.get("doi"):
        dups |= {f"https://doi.org/{out['doi']}", f"http://dx.doi.org/{out['doi']}"}
    if out.get("arxiv"):
        dups |= {f"https://arxiv.org/abs/{out['arxiv']}", f"http://arxiv.org/abs/{out['arxiv']}"}
    links = {k: v for k, v in links.items() if v.rstrip("/") not in dups}
    if links:
        out["links"] = links
    if e.get("highlight"):
        texts = e["highlight"].split("|")
        urls = e.get("highlight_link", "").split("|")
        highlights = []
        for i, text in enumerate(texts):
            h = {"text": text.strip()}
            if i < len(urls) and urls[i].strip():
                h["url"] = urls[i].strip()
            highlights.append(h)
        out["highlights"] = highlights
    if e.get("selected", "").strip().lower() in ("true", "yes", "1"):
        out["selected"] = True
    if e.get("abstract"):
        out["abstract"] = _clean_abstract(e["abstract"])
    return out


# ---------------------------------------------------------------------------
# HTML rendering
# ---------------------------------------------------------------------------

_LINK_ICONS = {
    "pdf": "lucide/file-text",
    "html": "lucide/globe",
    "code": "lucide/code-xml",
    "data": "lucide/database",
    "viewer": "lucide/eye",
    "slides": "lucide/presentation",
    "poster": "lucide/image",
    "video": "lucide/video",
    "website": "lucide/house",
    "arxiv": "lucide/scroll-text",
    "biorxiv": "lucide/scroll-text",
    "doi": "lucide/link",
}
_LINK_LABELS = {
    "pdf": "PDF",
    "html": "HTML",
    "doi": "DOI",
    "arxiv": "arXiv",
    "biorxiv": "bioRxiv",
}

esc = html.escape


def _venue_line(e: dict[str, Any]) -> str:
    container = e.get("journal") or e.get("booktitle") or e.get("school") or ""
    parts = []
    if container:
        if e.get("type") == "inproceedings" and e.get("booktitle"):
            parts.append(f"In <em>{esc(container)}</em>")
        else:
            parts.append(f"<em>{esc(container)}</em>")
    vol = ""
    if e.get("volume") and e.get("type") == "article":
        vol = str(e["volume"])
        if e.get("number"):
            vol += f"({e['number']})"
    if e.get("pages"):
        pages = str(e["pages"]).replace("--", "–").replace("-", "–")
        vol = f"{vol}:{pages}" if vol else f"pp. {pages}"
    if vol:
        parts.append(esc(vol))
    parts.append(str(e.get("year", "")))
    return ", ".join(p for p in parts if p)


class Renderer:
    """Render publications as HTML (embedded in Markdown pages)."""

    #: number of authors shown before collapsing long author lists
    max_head = 8
    max_tail = 3

    def __init__(self, data: dict[str, Any]):
        self.data = data
        self.me = {name_key(n) for n in data["me"]}
        self.people = {name_key(n): url for n, url in data["people"].items()}
        self.marks = data["marks"]

    # -- authors ------------------------------------------------------------

    def _author(self, author: str) -> str:
        name, mark = split_mark(author)
        text = esc(display_name(name))
        key = name_key(name)
        if key in self.me:
            # always spell the site owner's name the same way
            text = f'<span class="pub-me">{esc(display_name(self.data["me"][0]))}</span>'
        elif key in self.people:
            text = f'<a href="{esc(self.people[key])}">{text}</a>'
        if mark:
            titles = ", ".join(
                (self.marks.get(s) or {}).get("label", "") for s in mark
            )
            text += f'<sup title="{esc(titles)}">{esc(mark)}</sup>'
        return text

    def authors(self, authors: list[str], key: str = "") -> str:
        """Author list. Long lists are collapsed around the site owner, with
        "+N more" toggles that expand the full list (CSS only, no JS)."""
        n = len(authors)
        visible = set(range(n))
        if n > self.max_head + self.max_tail + 2:
            visible = set(range(self.max_head)) | set(range(n - self.max_tail, n))
            for i, a in enumerate(authors):
                if name_key(split_mark(a)[0]) in self.me:
                    visible.add(i)
        if len(visible) == n:
            return "".join(
                f'<span class="pub-author">{self._author(a)}{", " if i < n - 1 else ""}</span>'
                for i, a in enumerate(authors)
            )
        toggle = f"authors-{key}"
        out = [f'<input type="checkbox" class="pub-authors-toggle" id="{esc(toggle)}" hidden>']
        hidden_run = 0
        for i, author in enumerate(authors):
            sep = ", " if i < n - 1 else ""
            if i in visible:
                if hidden_run:
                    out.append(
                        f'<label class="pub-more" for="{esc(toggle)}" '
                        f'title="Show all {n} authors">+{hidden_run} more</label> '
                    )
                    hidden_run = 0
                out.append(f'<span class="pub-author">{self._author(author)}{sep}</span>')
            else:
                hidden_run += 1
                out.append(
                    f'<span class="pub-author pub-author--extra">{self._author(author)}{sep}</span>'
                )
        out.append(f' <label class="pub-less" for="{esc(toggle)}">show less</label>')
        return "".join(out)

    # -- links --------------------------------------------------------------

    def _button(self, label: str, url: str, kind: str | None = None) -> str:
        kind = kind or label.lower()
        svg = icon(_LINK_ICONS.get(kind, "lucide/external-link"))
        text = _LINK_LABELS.get(kind, label.capitalize() if label.islower() else label)
        return f'<a class="pub-link" href="{esc(url)}">{svg}{esc(text)}</a>'

    def links(self, e: dict[str, Any]) -> str:
        out = []
        links = dict(e.get("links") or {})
        for name in ("pdf", "html"):
            if name in links:
                out.append(self._button(name, links.pop(name)))
        if e.get("doi"):
            out.append(self._button("doi", doi_url(e)))
        if e.get("arxiv"):
            out.append(self._button("arxiv", f"https://arxiv.org/abs/{e['arxiv']}"))
        if e.get("biorxiv"):
            out.append(self._button("biorxiv", f"https://doi.org/{e['biorxiv']}"))
        for name, url in links.items():
            out.append(self._button(name, url))
        if e.get("abstract"):
            out.append(
                f'<button class="pub-link pub-toggle" type="button" data-target="abstract">'
                f'{icon("lucide/align-left")}Abstract</button>'
            )
        out.append(
            f'<button class="pub-link pub-toggle" type="button" data-target="bibtex">'
            f'{icon("lucide/quote")}BibTeX</button>'
        )
        return "".join(out)

    def highlights(self, e: dict[str, Any]) -> str:
        out = []
        for h in e.get("highlights") or []:
            if isinstance(h, str):
                h = {"text": h}
            text = esc(h["text"])
            if h.get("url"):
                out.append(f'<a class="pub-highlight" href="{esc(h["url"])}">{text}</a>')
            else:
                out.append(f'<span class="pub-highlight">{text}</span>')
        return "".join(out)

    # -- entries ------------------------------------------------------------

    def bibtex_block(self, e: dict[str, Any]) -> str:
        from pygments import highlight
        from pygments.formatters import HtmlFormatter
        from pygments.lexers import BibTeXLexer

        code = to_bibtex(e, self.marks)
        body = highlight(code, BibTeXLexer(), HtmlFormatter(nowrap=True))
        return (
            '<div class="language-bibtex highlight"><pre><span></span>'
            f"<code>{body}</code></pre></div>"
        )

    def entry(self, e: dict[str, Any], details: bool = True) -> str:
        cat = e["category"]
        url = e.get("url") or doi_url(e)
        title = esc(e["title"])
        if url:
            title = f'<a href="{esc(url)}">{title}</a>'
        venue = esc(str(e.get("venue") or CATEGORIES.get(cat, "")))
        search = " ".join(
            [e["title"], " ".join(display_name(split_mark(a)[0]) for a in e["authors"]),
             str(e.get("venue", "")), str(e.get("journal") or e.get("booktitle") or ""),
             str(e.get("year", ""))]
        )
        attrs = (
            f'class="pub" id="{esc(e["key"])}" data-category="{cat}" '
            f'data-year="{e.get("year", "")}" '
            f'data-selected="{str(bool(e.get("selected"))).lower()}" '
            f'data-search="{esc(_fold_spaces(search))}"'
        )
        parts = [
            f"<div {attrs}>",
            f'<div class="pub-badge pub-badge--{cat}" title="{esc(CATEGORIES.get(cat, ""))}">{venue}</div>',
            '<div class="pub-body">',
            f'<div class="pub-title">{title}</div>',
            f'<div class="pub-authors">{self.authors(e["authors"], e["key"])}</div>',
            f'<div class="pub-venue">{_venue_line(e)}</div>',
        ]
        hl = self.highlights(e)
        if hl:
            parts.append(f'<div class="pub-highlights">{hl}</div>')
        if details:
            parts.append(f'<div class="pub-links">{self.links(e)}</div>')
            if e.get("abstract"):
                parts.append(
                    '<div class="pub-panel admonition abstract" data-panel="abstract" hidden>'
                    '<p class="admonition-title">Abstract</p>'
                    f'<p>{esc(" ".join(e["abstract"].split()))}</p></div>'
                )
            parts.append(
                f'<div class="pub-panel" data-panel="bibtex" hidden>{self.bibtex_block(e)}</div>'
            )
        parts += ["</div>", "</div>"]
        return "".join(parts)

    def legend(self) -> str:
        items = [
            f"<span><sup>{esc(s)}</sup> {esc(m.get('label', ''))}</span>"
            for s, m in self.marks.items()
        ]
        return f'<div class="pub-legend">{"".join(items)}</div>'

    def toolbar(self, pubs: list[dict[str, Any]]) -> str:
        counts = Counter(p["category"] for p in pubs)
        n_sel = sum(bool(p.get("selected")) for p in pubs)
        buttons = [
            f'<button type="button" class="pub-filter" aria-pressed="true" data-filter="all">'
            f"All <span>{len(pubs)}</span></button>",
        ]
        if n_sel:
            buttons.append(
                f'<button type="button" class="pub-filter" aria-pressed="false" data-filter="selected">'
                f"Selected <span>{n_sel}</span></button>"
            )
        for cat, label in CATEGORIES.items():
            if counts.get(cat):
                buttons.append(
                    f'<button type="button" class="pub-filter" aria-pressed="false" '
                    f'data-filter="{cat}">{label} <span>{counts[cat]}</span></button>'
                )
        return (
            '<div class="pub-toolbar">'
            f'<div class="pub-filters">{"".join(buttons)}</div>'
            '<div class="pub-tools">'
            f'<label class="pub-search">{icon("lucide/search")}'
            '<input type="search" placeholder="Filter by title, author, venue…" '
            'aria-label="Filter publications"></label>'
            f'<button type="button" class="pub-link pub-download" '
            f'title="Download the BibTeX of all publications currently shown">'
            f'{icon("lucide/download")}BibTeX</button>'
            "</div></div>"
        )

    # -- pages --------------------------------------------------------------

    def page(self) -> str:
        """Full publication list, grouped by year (Markdown with HTML blocks)."""
        pubs = self.data["publications"]
        out = [self.toolbar(pubs), "", self.legend(), ""]
        by_year: dict[Any, list] = {}
        for p in pubs:
            by_year.setdefault(p.get("year", "Undated"), []).append(p)
        for year in sorted(by_year, key=lambda y: str(y), reverse=True):
            out += [f'## {year} {{ #y{year} .pub-year data-year="{year}" }}', ""]
            out += [
                '<div class="pub-list">'
                + "".join(self.entry(p) for p in by_year[year])
                + "</div>",
                "",
            ]
        out.append('<p class="pub-empty" hidden>No publication matches this filter.</p>')
        return "\n".join(out)

    def selected(self, limit: int | None = None) -> str:
        pubs = [p for p in self.data["publications"] if p.get("selected")]
        pubs = sorted(pubs, key=lambda p: str(p.get("year", "")), reverse=True)
        if limit:
            pubs = pubs[:limit]
        return (
            '<div class="pub-list pub-list--compact">'
            + "".join(self.entry(p, details=False) for p in pubs)
            + "</div>"
        )


def _fold_spaces(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).lower()
