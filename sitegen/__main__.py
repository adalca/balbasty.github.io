"""Command line tools for the publication library.

    python -m sitegen import paper.bib            # print YAML for new entries
    python -m sitegen import paper.bib --append   # add them to the library
    python -m sitegen bibtex -o publications.bib  # export the whole library
    python -m sitegen check                       # sanity-check the library
    python -m sitegen cachebust site              # after `zensical build`
"""

from __future__ import annotations

import argparse
import re
import sys
import textwrap
from pathlib import Path
from typing import Any

import yaml

from . import DATA, bibtex, publications

LIBRARY = DATA / "publications.yaml"

# Order in which entry fields are written to the YAML file
FIELD_ORDER = [
    "key", "type", "category", "title", "authors", "venue", "journal",
    "booktitle", "series", "school", "editors", "volume", "number", "pages", "year",
    "month", "publisher", "address", "doi", "arxiv", "biorxiv", "url",
    "links", "highlights", "selected", "abstract",
]


class Block(str):
    """A string written as a YAML literal block (used for abstracts)."""


class _Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def _block_representer(dumper: yaml.SafeDumper, value: str):
    text = textwrap.fill(" ".join(value.split()), width=76, break_long_words=False)
    return dumper.represent_scalar("tag:yaml.org,2002:str", text + "\n", style="|")


_Dumper.add_representer(Block, _block_representer)


def dump_entries(entries: list[dict[str, Any]]) -> str:
    ordered = []
    for e in entries:
        keys = [k for k in FIELD_ORDER if k in e] + [k for k in e if k not in FIELD_ORDER]
        entry = {k: e[k] for k in keys}
        if entry.get("abstract"):
            entry["abstract"] = Block(entry["abstract"])
        ordered.append(entry)
    text = yaml.dump(
        ordered, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=10000
    )
    # blank line between entries
    return text.replace("\n- key:", "\n\n- key:")


def cmd_import(args: argparse.Namespace) -> int:
    text = Path(args.file).read_text(encoding="utf-8") if args.file != "-" else sys.stdin.read()
    entries = [publications.from_bibtex(e) for e in bibtex.parse_bibtex(text)]
    if not args.append:
        print(dump_entries(entries))
        return 0
    library = LIBRARY.read_text(encoding="utf-8")
    keys = {e["key"] for e in publications.load(LIBRARY)["publications"]}
    new = [e for e in entries if e["key"] not in keys]
    for e in entries:
        if e["key"] in keys:
            print(f"skipping {e['key']}: key already in library", file=sys.stderr)
    if not new:
        return 0
    # new entries are inserted at the top of the list (newest first)
    block = "\n".join("  " + line if line else line for line in dump_entries(new).splitlines())
    marker = "publications:\n"
    head, _, tail = library.partition(marker)
    LIBRARY.write_text(head + marker + "\n" + block + "\n\n" + tail.lstrip("\n"), encoding="utf-8")
    print(f"added {len(new)} entries: {', '.join(e['key'] for e in new)}", file=sys.stderr)
    return 0


def cmd_bibtex(args: argparse.Namespace) -> int:
    data = publications.load(LIBRARY)
    text = publications.to_bibfile(data, abstract=args.abstract)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    data = publications.load(LIBRARY)
    errors = 0
    warnings: list[str] = []
    seen = set()
    for i, e in enumerate(data["publications"]):
        where = e.get("key", f"#{i}")
        for field in ("key", "title", "authors", "year"):
            if not e.get(field):
                print(f"{where}: missing '{field}'")
                errors += 1
        if e.get("key") in seen:
            print(f"{where}: duplicate key")
            errors += 1
        seen.add(e.get("key"))
        if e.get("category") not in publications.CATEGORIES:
            print(f"{where}: unknown category {e.get('category')!r}")
            errors += 1
        for a in e.get("authors", []):
            name, mark = publications.split_mark(a)
            if name != "others" and "," not in name:
                print(f"{where}: author {a!r} is not in 'Last, First' form")
                errors += 1
            for s in mark:
                if s not in data["marks"]:
                    print(f"{where}: unknown author mark {s!r}")
                    errors += 1
        if str(e.get("doi", "")).startswith("http"):
            print(f"{where}: doi should be bare (no https://doi.org/)")
            errors += 1
        # house style (warnings: they do not fail the build)
        warn = lambda msg: warnings.append(f"{where}: {msg}")  # noqa: E731
        cat = e.get("category")
        if cat == "preprint" and e.get("journal") not in (None, "arXiv", "bioRxiv", "medRxiv"):
            warn(f"preprint journal should be 'arXiv', 'bioRxiv' or 'medRxiv', not {e['journal']!r}")
        if cat == "preprint" and e.get("publisher"):
            warn("preprints do not need a publisher")
        if e.get("type") == "article" and cat == "journal":
            if e.get("publisher"):
                warn("journal articles do not need a publisher")
            for field in ("volume", "pages"):
                if not e.get(field):
                    warn(f"journal article without '{field}'")
        if e.get("type") == "inproceedings":
            bt = e.get("booktitle", "")
            if not re.search(r"\([^()]*\b(19|20)\d\d\)$", bt):
                warn(f"booktitle should end with '(ACRONYM YEAR)': {bt!r}")
            if not e.get("pages") and cat == "conference":
                warn("proceedings paper without 'pages'")
        if str(e.get("doi", "")).lower().startswith("10.48550/") and cat != "preprint":
            warn("published paper with an arXiv DOI (use the publisher's DOI)")
        if not e.get("venue"):
            warn("no 'venue' (short badge label)")
        if not (e.get("links") or {}).get("pdf"):
            warn("no PDF link")
    for w in warnings:
        print("warning:", w)
    print(f"{len(data['publications'])} entries, {errors} problem(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def cmd_cachebust(args: argparse.Namespace) -> int:
    """Append ``?v=<hash>`` to local CSS/JS links of the built site, so that
    browsers fetch the new files after a deploy instead of a cached copy."""
    import hashlib

    site = Path(args.site)
    pattern = re.compile(r'((?:href|src)=")([^":?#]+\.(?:css|js))(")')
    hashes: dict[Path, str] = {}
    n = 0
    for page in site.rglob("*.html"):
        text = page.read_text(encoding="utf-8")

        def add_hash(m: re.Match) -> str:
            target = (page.parent / m.group(2)).resolve()
            if not target.is_file():
                return m.group(0)
            if target not in hashes:
                hashes[target] = hashlib.sha1(target.read_bytes()).hexdigest()[:10]
            return f"{m.group(1)}{m.group(2)}?v={hashes[target]}{m.group(3)}"

        new = pattern.sub(add_hash, text)
        if new != text:
            page.write_text(new, encoding="utf-8")
            n += 1
    print(f"cache-busted {len(hashes)} asset(s) in {n} page(s)", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sitegen", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("import", help="convert BibTeX entries to YAML")
    p.add_argument("file", help="BibTeX file ('-' for stdin)")
    p.add_argument("--append", action="store_true", help="add entries to data/publications.yaml")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("bibtex", help="export the library as BibTeX")
    p.add_argument("-o", "--output", help="output file (default: stdout)")
    p.add_argument("--abstract", action="store_true", help="include abstracts")
    p.set_defaults(func=cmd_bibtex)

    p = sub.add_parser("check", help="check the library for common mistakes")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("cachebust", help="add content hashes to CSS/JS links of the built site")
    p.add_argument("site", nargs="?", default="site", help="built site directory (default: site)")
    p.set_defaults(func=cmd_cachebust)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
