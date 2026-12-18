"""Loads the separate HTML, CSS and SVG files.

- HTML snippets live in  templates/*.html          (placeholders look like ${name})
- Stylesheets live in    assets/styles/*.css
- Illustrations live in  assets/illustrations/*.svg (placeholders ${a} ${s} ${d} = page colours)
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=None)
def _read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def html(name: str, **values) -> str:
    """Fill templates/<name>.html with the given values."""
    return Template(_read(f"templates/{name}.html").rstrip("\n")).substitute(**values)


def css(name: str) -> str:
    """Return assets/styles/<name>.css wrapped in a <style> tag, ready for st.markdown."""
    return "<style>\n" + _read(f"assets/styles/{name}.css") + "</style>"


def svg(name: str, **values) -> str:
    """Fill assets/illustrations/<name>.svg with the given colours."""
    return Template(_read(f"assets/illustrations/{name}.svg").rstrip("\n")).substitute(**values)
