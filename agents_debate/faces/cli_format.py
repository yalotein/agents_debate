"""Human and structured output formatting for the CLI face (design 20 section 5).

Split out of :mod:`agents_debate.faces.cli` to stay under the 500-line house limit.
Every untrusted string passes through :mod:`agents_debate.faces.term` before reaching stdout
or stderr; every label and error text comes from the bilingual locale catalogue.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from datetime import UTC, datetime
from typing import Any

from ..errors import exit_code
from ..i18n import catalogue, tr
from ..service.registry import Cap
from .term import _clean, _lines


def _width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _cell(text: str, size: int) -> str:
    return text + " " * max(0, size - _width(text))


def _when(value: str | None) -> str:
    if not value:
        return "-"
    return datetime.fromisoformat(value).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _table(head: list[str], rows: list[list[str]]) -> None:
    rows = [[" ".join(value.split()) for value in row] for row in rows]  # one line per row
    sizes = [max(_width(row[i]) for row in [head, *rows]) for i in range(len(head))]
    for row in [head, *rows]:
        print("  ".join(_cell(value, size) for value, size in zip(row, sizes)).rstrip())


def _plain(body: dict, t: Any) -> None:
    """An agents_memory answer: its plain fields as lines, a list of records as a table."""
    for key, value in body.items():
        if isinstance(value, list):
            rows = [row for row in value if isinstance(row, dict)]
            head = [
                k for k, v in (rows[0] if rows else {}).items() if not isinstance(v, list | dict)
            ]
            _table(
                head,
                [["-" if row.get(k) is None else str(row.get(k)) for k in head] for row in rows],
            )
        elif value is not None and not isinstance(value, dict):
            print(t("cli.line", label=key, value=value))


def format_result_markdown(body: dict[str, Any]) -> str:
    """Render ``debate-result/1`` as terminal-safe bilingual Markdown (NEW-210). The Markdown a
    server stored is written here by an older server too: an image and every tag in it is text
    (design 12 section 5); ``markdown`` writes the rendered one so itself."""
    from ..protocol.result import no_images

    text = body.get("markdown")
    if isinstance(text, str) and text.strip():
        return no_images(_lines(text))
    from ..protocol.result import Document
    from ..protocol.result_markdown import markdown

    return _lines(markdown(Document.model_validate(body)))


def _doctor_cause(cause: str | None, lang: str) -> str:
    """Localized actionable cause for a failed ``system.doctor`` check (ruling F57)."""
    if not cause:
        return "-"
    cat = catalogue("zh" if lang == "zh" else "en")
    return cat.get(f"cli.doctor.cause.{cause}") or cause


def _show(cap: Cap, body: Any, lang: str) -> None:
    """Human output in the reader language; speech and topic text are never translated."""
    if cap.id == "result.get":  # the whole document as markdown; --json / --format json gives data
        print(format_result_markdown(body))
        return
    body = _clean(body)

    def t(key: str, **params: object) -> str:
        return tr(key, lang, **params)

    if cap.id == "debates.list":
        head = [t(f"cli.table.{name}") for name in ("id", "status", "language", "created", "title")]
        rows = [
            [
                d["id"],
                d["status"],
                d["language"] or "-",
                _when(d["created_at"]),
                (d["title"] or d["topic"])[:60],
            ]
            for d in body["items"]
        ]
        _table(head, rows)
        if body.get("next_cursor"):
            print(t("cli.list.next", cursor=body["next_cursor"]))
    elif cap.id == "events.list":
        for event in body["items"]:
            print(f"{event['seq']}  {event['type']}  {event['payload'].get('text') or ''}".rstrip())
    elif cap.id == "system.doctor":
        for check in body["checks"]:
            state = t("cli.doctor.ok") if check["ok"] else _doctor_cause(check.get("cause"), lang)
            print(t("cli.line", label=t("cli.doctor." + check["name"]), value=state))
    elif body is None:
        print(t("cli.done"))
    elif cap.id == "auth.login":
        print(t("cli.auth.signed_in", email=body["email"], until=_when(body["expires_at"])))
    elif "seats" not in body:
        _plain(body, t)
        if cap.id == "keys.create":
            print(t("cli.keys.shown_once"), file=sys.stderr)
    else:
        for name in ("id", "title", "topic", "status", "language", "created_by", "created_at"):
            value = _when(body[name]) if name == "created_at" else body[name]
            shown = value if value not in (None, "") else "-"
            print(t("cli.line", label=t("cli.field." + name), value=shown))
            if name == "status" and body.get("waiting_for"):
                # A queued debate says why it waits, right after its status (I-088).
                print(t("cli.line", label=t("cli.field.waiting_for"),
                        value=t("cli.waiting_for." + body["waiting_for"])))  # fmt: skip
        print(t("cli.line", label=t("cli.field.seats"), value="").rstrip())
        for seat in body["seats"]:
            kind = ", ".join(filter(None, (seat["stance"], seat["kind"], seat["model"])))
            print(f"  {seat['position'] + 1}. {seat['name']} ({kind})")


def _fail(body: dict, status: int, as_json: bool, lang: str) -> int:
    error = body["error"]
    if as_json:
        print(json.dumps(body, ensure_ascii=False))
    else:
        error = _clean(error)
        print(error["message"], file=sys.stderr)
        for item in error.get("details", {}).get("fields", []):
            reason = tr(f"error.field.{item['reason']}", lang)
            print(f"  {item['field']}: {reason}", file=sys.stderr)
        hint = catalogue("zh" if lang == "zh" else "en").get(f"error.{error['code']}.hint")
        if hint:
            print(hint, file=sys.stderr)
    return exit_code(error["code"], status)
