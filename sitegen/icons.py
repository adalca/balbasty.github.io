"""Inline SVG icons from the icon sets bundled with Zensical."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=None)
def _icons_dir() -> Path | None:
    try:
        import zensical_ui
    except ImportError:  # pragma: no cover
        return None
    path = Path(zensical_ui.__file__).parent / "templates" / ".icons"
    return path if path.is_dir() else None


@lru_cache(maxsize=None)
def icon(name: str) -> str:
    """Return the inline SVG of an icon, e.g. ``icon("lucide/file-text")``."""
    root = _icons_dir()
    if root is None:
        return ""
    path = root / f"{name}.svg"
    if not path.exists():
        return ""
    svg = path.read_text(encoding="utf-8").strip()
    return f'<span class="twemoji">{svg}</span>'
