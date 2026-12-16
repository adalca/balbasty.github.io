"""Command line tools for the publication library.

    python -m sitegen import paper.bib            # print YAML for new entries
    python -m sitegen import paper.bib --append   # add them to the library
    python -m sitegen bibtex -o publications.bib  # export the whole library
    python -m sitegen check                       # sanity-check the library
"""

from __future__ import annotations

import argparse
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
    "booktitle", "school", "editors", "volume", "number", "pages", "year",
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
    print(f"{len(data['publications'])} entries, {errors} problem(s)")
    return 1 if errors else 0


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

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
