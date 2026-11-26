"""One text catalogue for the engine (design 40, sections 2 and 3).

The catalogue of a language is three files by area under ``locales/``, each under the size
rule's 500 lines: ``<lang>.json`` (what every face shares: the bridges' lines, the errors,
the prompt rules, the publish reasons and the speech outcomes), ``<lang>.cli.json`` (the
command line) and ``<lang>.record.json`` (the debate's record and its renderings).
:func:`catalogue` merges them. They hold every system line, stage name, prompt rule line and
CLI text. Two settings stay apart: the reader language (who is looking: CLI, later HTTP and
web) and the debate language (what the debaters write in; stored transcript lines follow it).
"""

import json
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, Literal, Optional, cast

from agents_debate.utils.text_tokens import HAN_RUN

Lang = Literal["en", "zh"]
LANGS: tuple[Lang, ...] = ("en", "zh")
LOCALES_DIR = Path(__file__).resolve().parent / "locales"

logger = logging.getLogger(__name__)
_missing_logged: set[str] = set()


@lru_cache(maxsize=None)
def catalogue(lang: Lang) -> Dict[str, str]:
    """The flat key-to-text table of one language: its files merged, in key order. A key in two
    files of a language is refused here (tests/test_locale_catalog.py holds each to one)."""
    table: Dict[str, str] = {}
    for path in sorted(LOCALES_DIR.glob(f"{lang}*.json")):
        for key, text in json.loads(path.read_text(encoding="utf-8")).items():
            if key in table:
                raise ValueError(f"{key} is in two {lang} catalogue files: {path.name}")
            table[key] = text
    return dict(sorted(table.items()))


def lang_code(value: Optional[str]) -> Optional[Lang]:
    """``zh-CN``, ``zh_TW.UTF-8``, ``EN`` and the like to ``en``/``zh``; anything else None."""
    if not value:
        return None
    head = value.strip().lower().replace("_", "-").replace(".", "-").split("-")[0]
    return cast(Lang, head) if head in LANGS else None


def pick_lang(explicit: Optional[str], fallback: Optional[str]) -> Lang:
    """Reader language: an explicit choice, then a header or env value, then ``en``."""
    return lang_code(explicit) or lang_code(fallback) or "en"


def accept_language(header: Optional[str]) -> Optional[Lang]:
    """The first ``en`` or ``zh`` of an ``Accept-Language`` header, highest weight first."""
    ranked = []
    for index, part in enumerate((header or "").split(",")):
        tag, _, params = part.partition(";")
        weight = params.strip()
        try:
            q = float(weight[2:]) if weight.startswith("q=") else 1.0
        except ValueError:
            q = 0.0
        if q > 0:
            ranked.append((-q, index, tag))
    return next((code for *_, tag in sorted(ranked) if (code := lang_code(tag))), None)


def reader_lang(argv: list[str]) -> Lang:
    """A terminal's language: ``--lang`` in argv, then ``AGENTS_DEBATE_LANG``, then ``LANG``."""
    explicit = None
    for index, arg in enumerate(argv):
        if arg == "--lang" and index + 1 < len(argv):
            explicit = argv[index + 1]
        elif arg.startswith("--lang="):
            explicit = arg.split("=", 1)[1]
    env = [os.getenv("AGENTS_DEBATE_LANG"), os.getenv("LANG")]
    return pick_lang(explicit, next((value for value in env if lang_code(value)), None))


def resolve_debate_language(requested: Optional[str], topic: str) -> Lang:
    """Debate language; None is auto: ``zh`` when the topic holds a Han character."""
    if requested is not None:
        if requested not in LANGS:
            raise ValueError("language must be 'en' or 'zh'")
        return cast(Lang, requested)
    return "zh" if HAN_RUN.search(topic) else "en"


def tr(key: str, lang: str, **params: object) -> str:
    """Text for ``key``: the ``lang`` text, else English, else the key (logged once)."""
    text = catalogue(lang_code(lang) or "en").get(key) or catalogue("en").get(key)
    if text is None:
        if key not in _missing_logged:
            _missing_logged.add(key)
            logger.warning("Missing catalogue key: %s", key)
        return key
    return text.format_map(params) if params else text


class Localized(Exception):
    """An operator error from the catalogue: ``str()`` is the English, ``text()`` the reader's."""

    def __init__(self, key: str, **params: object) -> None:
        super().__init__(tr(key, "en", **params))
        self.key, self.params = key, params

    def text(self, lang: str) -> str:
        return tr(self.key, lang, **self.params)


def tr_n(key: str, n: int, lang: str, **params: object) -> str:
    """Counted text: ``key.one`` for 1, else ``key.other``; ``n`` is a placeholder."""
    return tr(f"{key}.{'one' if n == 1 else 'other'}", lang, n=n, **params)


def state_lang(state: object) -> str:
    """The debate language a run's state carries; ``en`` for states made before it existed."""
    config = state.get("config") if isinstance(state, dict) else None
    return (config or {}).get("language") or "en"
