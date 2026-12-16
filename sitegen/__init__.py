"""Helpers that turn the YAML files in ``data/`` into website content.

They are exposed to Zensical pages as macros (see ``main.py``) and on the
command line (``python -m sitegen --help``).
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
