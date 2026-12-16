"""Minimal BibTeX reader and writer.

The reader is only used to *import* entries (e.g. pasted from Google Scholar,
bioRxiv or a publisher website) into ``data/publications.yaml``.
The writer produces the clean BibTeX shown on the website and exported by
``python -m sitegen bibtex``.
"""

from __future__ import annotations

import re
import textwrap
from typing import Any

# ---------------------------------------------------------------------------
# Reader
# ---------------------------------------------------------------------------


def _read_braced(text: str, i: int) -> tuple[str, int]:
    """Read a ``{...}`` value starting at ``text[i] == '{'``."""
    depth = 0
    start = i
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : i], i + 1
        i += 1
    raise ValueError("Unbalanced braces in BibTeX entry")


def _read_quoted(text: str, i: int) -> tuple[str, int]:
    """Read a ``"..."`` value starting at ``text[i] == '"'``."""
    depth = 0
    j = i + 1
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == '"' and depth == 0:
            return text[i + 1 : j], j + 1
        j += 1
    raise ValueError("Unterminated quoted value in BibTeX entry")


def parse_bibtex(text: str) -> list[dict[str, Any]]:
    """Parse BibTeX text into a list of ``{"type", "key", field: value}``.

    Field names are lower-cased. When a field is repeated, the first value
    is kept (later ones are stored under ``<name>~2``, ``<name>~3``...).
    """
    entries = []
    i = 0
    while True:
        m = re.compile(r"@\s*(\w+)\s*([{(])").search(text, i)
        if not m:
            break
        etype = m.group(1).lower()
        i = m.end()
        if etype in ("comment", "preamble", "string"):
            # skip the whole block
            _, i = _read_braced(text, m.end() - 1) if m.group(2) == "{" else ("", i)
            continue
        km = re.compile(r"\s*([^,\s]+)\s*,").match(text, i)
        if not km:
            continue
        entry: dict[str, Any] = {"type": etype, "key": km.group(1)}
        i = km.end()
        while True:
            fm = re.compile(r"\s*([\w\-+:.]+)\s*=\s*").match(text, i)
            if not fm:
                break
            name = fm.group(1).lower()
            i = fm.end()
            parts = []
            while True:
                while i < len(text) and text[i].isspace():
                    i += 1
                c = text[i]
                if c == "{":
                    value, i = _read_braced(text, i)
                elif c == '"':
                    value, i = _read_quoted(text, i)
                else:
                    vm = re.compile(r"[^,}\s#]+").match(text, i)
                    value, i = vm.group(0), vm.end()
                parts.append(value)
                while i < len(text) and text[i].isspace():
                    i += 1
                if i < len(text) and text[i] == "#":
                    i += 1
                    continue
                break
            value = "".join(parts)
            key, n = name, 1
            while key in entry:
                n += 1
                key = f"{name}~{n}"
            entry[key] = value
            while i < len(text) and text[i].isspace():
                i += 1
            if i < len(text) and text[i] == ",":
                i += 1
        # skip to the end of the entry
        while i < len(text) and text[i] not in "})":
            i += 1
        i += 1
        entries.append(entry)
    return entries


def latex_to_text(value: str) -> str:
    """Convert LaTeX markup (accents, escapes, braces) to plain unicode."""
    try:
        from pylatexenc.latex2text import LatexNodes2Text
    except ImportError:  # pragma: no cover - optional dependency
        LatexNodes2Text = None  # noqa: N806
    value = value.replace("\\_", "_")
    value = re.sub(r"<br\s*/?>", " ", value)  # stray HTML line breaks
    if LatexNodes2Text is not None and re.search(r"[\\{}$~]", value):
        value = LatexNodes2Text(math_mode="verbatim").latex_to_text(value)
    value = value.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", value).strip()


def split_authors(value: str) -> list[str]:
    """Split a BibTeX author field into ``"Last, First"`` strings."""
    names = re.split(r"\s+and\s+", value.strip())
    out = []
    for name in names:
        name = re.sub(r"\s+", " ", name).strip()
        if not name:
            continue
        if name.lower() == "others":
            out.append("others")
            continue
        if "," not in name:
            # "First Middle Last" -> "Last, First Middle"
            parts = name.split(" ")
            if len(parts) > 1:
                name = f"{parts[-1]}, {' '.join(parts[:-1])}"
        out.append(name)
    return out


# ---------------------------------------------------------------------------
# Writer
# ---------------------------------------------------------------------------

_ESCAPES = {"&": r"\&", "%": r"\%", "#": r"\#"}


def escape(value: str) -> str:
    """Escape characters that are special in BibTeX/LaTeX field values."""
    return re.sub(r"(?<!\\)[&%#]", lambda m: _ESCAPES[m.group(0)], str(value))


def format_entry(
    etype: str, key: str, fields: list[tuple[str, Any]], wrap: int = 0
) -> str:
    """Format a BibTeX entry from an ordered list of ``(name, value)``."""
    fields = [(k, v) for k, v in fields if v not in (None, "", [])]
    width = max((len(k) for k, _ in fields), default=0)
    lines = [f"@{etype}{{{key},"]
    for name, value in fields:
        value = str(value)
        prefix = f"  {name.ljust(width)} = {{"
        if wrap and len(prefix) + len(value) > wrap:
            indent = " " * len(prefix)
            value = textwrap.fill(
                value,
                width=wrap,
                initial_indent=prefix,
                subsequent_indent=indent,
                break_long_words=False,
                break_on_hyphens=False,
            )[len(prefix) :]
        lines.append(f"{prefix}{value}}},")
    lines.append("}")
    return "\n".join(lines)
