# balbasty.github.io

Personal website of Yaël Balbastre, built with [Zensical](https://zensical.org)
and published on GitHub Pages: <https://balbasty.github.io>.

## Layout

```
zensical.toml        site configuration (navigation, colors, social links...)
docs/                Markdown pages, picture, CSS and JS
  index.md           About (+ latest news and selected publications)
  news.md            News
  publications.md    Publications
  cv.md              CV
  opensource.md      Open source
data/                content, edited by hand
  publications.yaml  publication library (single source of truth)
  news.yaml          news items
  cv.yaml            CV entries
  opensource.yaml    GitHub repositories, grouped in sections
sitegen/             Python code that turns data/*.yaml into HTML
main.py              exposes sitegen to the pages as macros ({{ news() }}, ...)
```

Pages that call macros have `render_macros: true` in their front matter.

## Build locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
zensical serve        # live preview on http://localhost:8000
zensical build        # static site in site/
```

Set `GITHUB_TOKEN` to avoid the GitHub API rate limit when the open-source
page fetches stars and forks (results are cached in `.sitegen-cache/` for a day).

The site is built and deployed by `.github/workflows/deploy.yml` (GitHub
Pages "GitHub Actions" source) on every push to `master`, and once a week to
refresh GitHub stars. Pull requests are built but not deployed.

## Publications

All publications live in `data/publications.yaml` (the schema is documented at
the top of `sitegen/publications.py`). Each entry renders with links,
highlights, abstract and a clean BibTeX entry that visitors can copy; the
toolbar filters by type and text, and downloads the BibTeX of what is shown.

```bash
# Add papers from a BibTeX file (Google Scholar, bioRxiv, publisher...)
python -m sitegen import paper.bib            # preview the YAML
python -m sitegen import paper.bib --append   # add to the library (top)

# Export the whole library as BibTeX (e.g. for a LaTeX CV)
python -m sitegen bibtex -o balbastre.bib
python -m sitegen bibtex --abstract -o balbastre.bib

# Sanity checks (duplicate keys, author format, unknown marks...)
python -m sitegen check
```

After importing, it is worth adding a short `venue` (the badge), links
(`pdf`, `code`, `data`...), `highlights` and author marks by hand.

**Author marks.** Joint first / senior authorship is written directly after
the author's name, e.g. `- Balbastre, Yaël †`. The symbols are declared under
`marks:` at the top of the file. In the BibTeX export they become biblatex
[data annotations](https://ctan.org/pkg/biblatex) (`author+an = {1=cofirst;
2=cofirst}`), which a LaTeX CV can typeset with, for example:

```latex
\renewcommand*{\mkbibnamefamily}[1]{%
  #1%
  \ifitemannotation{cofirst}{\textsuperscript{\dag}}{}%
  \ifitemannotation{colast}{\textsuperscript{\ddag}}{}}
```
