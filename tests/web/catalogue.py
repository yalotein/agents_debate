"""The web app's catalogues as the app holds them: the files of one language (``web/src/locales``)
merged into one dictionary, for a test that reads what a screen says instead of typing it."""

from __future__ import annotations

import json
from pathlib import Path

LOCALES = Path(__file__).resolve().parents[2] / "web/src/locales"


def catalogue(lang: str) -> dict:
    """Every key of the language's files, as ``src/i18n.ts`` merges them."""
    words: dict = {}
    for path in sorted(LOCALES.glob(f"{lang}*.json")):
        words.update(json.loads(path.read_text(encoding="utf-8")))
    return words
