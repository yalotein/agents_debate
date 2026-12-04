"""Terminal-safe output of other people's text, shared by the CLI and its compositions."""

from __future__ import annotations

import unicodedata
from typing import Any


def _clean(value: Any) -> Any:
    """Other people's text, safe for a terminal: control and format characters become U+FFFD,
    except newline and tab, so a speech keeps its paragraphs (CR could overwrite a line)."""
    if isinstance(value, str):
        return "".join(
            "\ufffd" if c not in "\t\n" and unicodedata.category(c) in ("Cc", "Cf") else c
            for c in value
        )
    if isinstance(value, list):
        return [_clean(item) for item in value]
    if isinstance(value, dict):
        return {_clean(key): _clean(item) for key, item in value.items()}
    return value


def _lines(text: str) -> str:
    """Other people's multi-line text, each line made safe by :func:`_clean`."""
    return "\n".join(_clean(line) for line in text.rstrip().splitlines())
