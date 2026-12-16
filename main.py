"""Macros available in the Markdown pages of the website.

Zensical loads this file (see ``[project.markdown_extensions.zensical.extensions.macros]``
in ``zensical.toml``) and calls ``define_env``. Pages that use macros declare
``render_macros: true`` in their front matter. The actual logic lives in the
``sitegen`` package, which also provides a command line interface
(``python -m sitegen --help``).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Reload so that `zensical serve` picks up changes to the package
import importlib  # noqa: E402

import sitegen  # noqa: E402
from sitegen import bibtex, icons, pages, publications  # noqa: E402

for _mod in (sitegen, icons, bibtex, publications, pages):
    importlib.reload(_mod)

DATA = ROOT / "data"


def define_env(env):
    def _library():
        return publications.Renderer(publications.load(DATA / "publications.yaml"))

    @env.macro
    def publication_list():
        """Full, filterable list of publications grouped by year."""
        return _library().page()

    @env.macro
    def selected_publications(limit=None):
        """Compact list of the publications marked `selected: true`."""
        return _library().selected(limit)

    @env.macro
    def news(limit=None, by_year=False):
        """News items, newest first."""
        return pages.news(pages.load_yaml(DATA / "news.yaml"), limit=limit, by_year=by_year)

    @env.macro
    def cv():
        return pages.cv(pages.load_yaml(DATA / "cv.yaml"))

    @env.macro
    def opensource():
        return pages.opensource(pages.load_yaml(DATA / "opensource.yaml"))

    @env.macro
    def icon(name):
        """Inline SVG icon, e.g. {{ icon('lucide/mail') }}."""
        return icons.icon(name)
