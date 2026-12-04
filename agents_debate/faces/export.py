"""``agents-debate debates export ID [--format md|json] [-o PATH]`` (NEW-211, design 20 5.1).

A client-side composition (like ``debates watch``, ``run`` and ``seat``): fetches debate metadata
(``debates.get``), every stored event (``events.list``, paginated), the structured result
(``result.get``, graceful on 404 ``RESULT_NOT_READY``) and the claim ledger (``ledger.get``), then
outputs clean bilingual Markdown (topic, brief, seats, transcript and structured result) or a JSON
bundle to stdout or ``--output PATH``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.error import URLError

from ..i18n import catalogue, tr
from ..protocol.result import no_images, url_text
from ..service.registry import BY_ID
from .cli_format import _when, format_result_markdown
from .term import _clean, _lines

LETTERS = "ABCDEFGH"
#: An address that may be written as a link: http(s) in any case, as the web's export keeps it
#: (web/src/pages/report/record.ts). A speech imported from an old archive holds any address.
WEB_ADDRESS = re.compile(r"^https?://", re.IGNORECASE)


def add(parent: Any, t: Any) -> None:
    """Attach the ``debates export`` leaf under ``debates``."""
    leaf = parent(("debates",)).add_parser(
        "export", help=t("cli.cmd.export"), description=t("cli.cmd.export")
    )
    leaf.add_argument("debate_id", metavar="ID", help=t("cli.flag.debate_id"))
    leaf.add_argument(
        "--format",
        dest="format",
        choices=["md", "json"],
        help=t("cli.flag.export_format"),
    )
    leaf.add_argument("-o", "--output", dest="output", metavar="PATH", help=t("cli.flag.output"))
    leaf.set_defaults(op="export")


def _call(
    client: Any, cap_id: str, fields: dict[str, Any], workspace: str | None
) -> tuple[int, Any]:
    try:
        status, body = client.call(BY_ID[cap_id], fields, workspace)
        return int(status), body
    except (URLError, OSError):
        return 0, None


def _all_events(client: Any, debate_id: str, workspace: str | None) -> tuple[int, Any]:
    items: list[dict[str, Any]] = []
    after = 0
    while True:
        status, page = _call(
            client,
            "events.list",
            {"debate_id": debate_id, "after_seq": after, "limit": 200, "wait_s": 0},
            workspace,
        )
        if status != 200:
            return status, page
        batch = page.get("items") or []
        if not batch:
            break
        items.extend(batch)
        next_after = int(batch[-1]["seq"])
        if next_after <= after or next_after >= int(page.get("last_seq", 0)):
            break
        after = next_after
    return 200, items


def _one_line(value: Any) -> str:
    text = "-" if value is None or value == "" else str(value)
    return " ".join(_clean(text).split())


def _cell(value: Any) -> str:
    return _one_line(value).replace("|", "\\|")


def _link_text(value: Any) -> str:
    """A source's title as the text of a Markdown link: one line, its backslashes and brackets
    written escaped, so a title a seat wrote cannot close the link and open one of its own with
    another address (ADSEC-2). A pipe stays as typed: a list item's link is no table cell, and
    escaping it here doubled the backslash (ADSEC-4)."""
    return _one_line(value).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _quote(text: str) -> list[str]:
    cleaned = _lines(text)
    if not cleaned:
        return []
    return [*(f"> {line}".rstrip() for line in cleaned.splitlines()), ""]


def _table(head: list[str], rows: list[list[Any]], none: str) -> list[str]:
    if not rows:
        return [none, ""]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return lines + ["| " + " | ".join(_cell(v) for v in row) + " |" for row in rows] + [""]


def _demote_result_md(md: str) -> list[str]:
    """Shift ``debate-result/1`` Markdown headings down one level and drop its top ``# topic``."""
    lines = md.splitlines()
    start = 0
    if lines and lines[0].startswith("# "):
        start = 1
        while start < len(lines) and not lines[start].strip():
            start += 1
    out: list[str] = []
    for line in lines[start:]:
        if line.startswith("#"):
            hashes = len(line) - len(line.lstrip("#"))
            if hashes < len(line) and line[hashes] == " ":
                out.append("#" * min(hashes + 1, 6) + line[hashes:])
                continue
        out.append(line)
    return out


def _seat_letters(seats: list[dict[str, Any]]) -> dict[str, str]:
    letters: dict[str, str] = {}
    for s in seats:
        if s.get("stance") != "judge" and len(letters) < len(LETTERS):
            letters[str(s["id"])] = LETTERS[len(letters)]
    return letters


def _stance_label(stance: str | None, lang: str) -> str:
    if not stance:
        return "-"
    if stance == "judge":
        return tr("export.md.stance.judge", lang)
    cat = catalogue("zh" if lang == "zh" else "en")
    return cat.get(f"transcript.stance.{stance}") or stance


def _stage_label(stage: str | None, lang: str) -> str:
    if not stage:
        return ""
    mapped = {"counter": "rebuttal", "additional": "rebuttal"}.get(stage, stage)
    cat = catalogue("zh" if lang == "zh" else "en")
    return cat.get(f"transcript.stage.{mapped}") or stage


def _sources_from(payload: dict[str, Any]) -> list[tuple[str, str]]:
    """A speech's sources as ``(title, address)``: an address that is not http(s) is left out,
    never written as a link (ADSEC-3)."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for key in ("evidence", "resources"):
        for item in payload.get(key) or []:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if not WEB_ADDRESS.match(url) or url in seen:
                continue
            seen.add(url)
            found.append((_link_text(item.get("title") or url), url_text(url)))
    return found


def render_debate_markdown(
    debate: dict[str, Any],
    events: list[dict[str, Any]],
    result: dict[str, Any] | None,
    ledger: dict[str, Any] | None,
    reader_lang: str = "en",
) -> str:
    """Render debate metadata, seats, transcript and structured result/ledger as Markdown."""
    lang = "zh" if (debate.get("language") or reader_lang) == "zh" else "en"
    cat = catalogue(lang)

    def t(key: str, **params: object) -> str:
        return tr(key, lang, **params)

    none = t("result.md.none")
    seats = debate.get("seats") or []
    by_id = {str(s["id"]): s for s in seats}
    letters = _seat_letters(seats)

    topic = _cell(debate.get("topic") or "")
    title = _cell(debate.get("title") or "")
    status = str(debate.get("status") or "")
    if debate.get("status_reason"):
        status = f"{status} ({debate['status_reason']})"

    out: list[str] = [f"# {topic}", ""]
    if title and title != "-" and title != topic:
        out += [t("export.md.title", title=title), ""]
    out += [
        t(
            "export.md.summary",
            status=_cell(status),
            done=debate.get("round", 0),
            planned=debate.get("rounds", 0),
            language=_cell(debate.get("language") or lang),
        ),
        "",
    ]
    meta = [
        t("export.md.debate_id", id=_cell(debate.get("id"))),
        t("export.md.created", at=_when(debate.get("created_at"))),
    ]
    if debate.get("ended_at"):
        meta.append(t("export.md.ended", at=_when(debate.get("ended_at"))))
    out += [*(f"- {line}" for line in meta), ""]

    if debate.get("brief"):
        out += [f"## {t('export.md.heading.brief')}", "", *_quote(str(debate["brief"]))]

    out += [f"## {t('export.md.heading.seats')}", ""]
    seat_head = [
        t("result.md.col.seat"),
        t("export.md.col.name"),
        t("result.md.col.stance"),
        t("export.md.col.kind"),
        t("export.md.col.agent_or_model"),
    ]
    seat_rows = [
        [
            letters.get(str(s["id"]), "-"),
            s.get("name"),
            _stance_label(s.get("stance"), lang),
            s.get("kind"),
            s.get("agent") or s.get("model") or s.get("external") or "-",
        ]
        for s in seats
    ]
    out += _table(seat_head, seat_rows, none)

    out += [f"## {t('export.md.heading.transcript')}", ""]
    transcript_count = 0
    for event in events:
        kind = event.get("type")
        payload = event.get("payload") or {}
        seat = by_id.get(str(event.get("seat_id"))) if event.get("seat_id") else None
        if kind in ("speech.accepted", "speech.imported"):
            transcript_count += 1
            speaker = _cell((seat or {}).get("name") or payload.get("speaker") or "-")
            stance = _stance_label((seat or {}).get("stance"), lang)
            rnd = event.get("round")
            stage = _stage_label(payload.get("stage"), lang)
            details = [stance] if stance != "-" else []
            if rnd is not None:
                details.append(t("export.md.round_stage", round=rnd, stage=stage or "-"))
            out += [f"### {speaker} ({', '.join(details)})" if details else f"### {speaker}", ""]
            out += _quote(str(payload.get("text") or ""))
            sources = _sources_from(payload)
            if sources:
                out += [*(f"- [{label}]({url})" for label, url in sources), ""]
        elif kind == "speech.failed":
            transcript_count += 1
            speaker = _cell((seat or {}).get("name") or "-")
            code = str(payload.get("code") or "AGENT_FAILED")
            reason = cat.get(f"speech_outcome.{code}") or code
            out += [
                "- "
                + t(
                    "export.md.speech_failed",
                    speaker=speaker,
                    round=event.get("round") or "-",
                    reason=_cell(reason),
                ),
                "",
            ]
        elif kind == "intervention.posted":
            transcript_count += 1
            sender = _cell(payload.get("sender") or "-")
            ikind = _cell(payload.get("kind") or "comment")
            target = by_id.get(str(payload.get("target_seat_id") or ""))
            if target:
                line = t(
                    "export.md.intervention_target",
                    sender=sender,
                    kind=ikind,
                    target=_cell(target.get("name")),
                )
            else:
                line = t("export.md.intervention", sender=sender, kind=ikind)
            out += [f"**{line}**", "", *_quote(str(payload.get("text") or ""))]
    if not transcript_count:
        out += [none, ""]

    out += [f"## {t('export.md.heading.result')}", ""]
    if result is not None:
        out += _demote_result_md(format_result_markdown(result)) + [""]
    else:
        imported = next(
            (e.get("payload") for e in events if e.get("type") == "debate.imported"), None
        )
        conclusion = (imported or {}).get("conclusion") if isinstance(imported, dict) else None
        if isinstance(conclusion, dict) and conclusion.get("content"):
            out += _quote(str(conclusion["content"]))
        else:
            out += [t("export.md.result_pending"), ""]
        if ledger and (
            ledger.get("claims") or ledger.get("questions") or ledger.get("blind_spots")
        ):
            out += [f"### {t('export.md.heading.ledger')}", ""]
            claim_head = [
                t("result.md.col.label"),
                t("result.md.col.seat"),
                t("result.md.col.round"),
                t("cli.field.status"),
                t("result.md.col.claim"),
            ]
            claim_rows = [
                [
                    c.get("label"),
                    letters.get(str(c.get("seat_id")), "-"),
                    c.get("round"),
                    c.get("status"),
                    c.get("text"),
                ]
                for c in ledger.get("claims") or []
            ]
            out += _table(claim_head, claim_rows, none)
            if ledger.get("questions"):
                out += [f"#### {t('result.md.heading.open_questions')}", ""]
                for q in ledger["questions"]:
                    by = letters.get(str(q.get("seat_id")), "room") if q.get("seat_id") else "room"
                    to = letters.get(str(q.get("to_seat_id")), "-") if q.get("to_seat_id") else "-"
                    out.append(
                        "- "
                        + t(
                            "result.md.question",
                            label=_cell(q.get("label")),
                            by=by,
                            to=to,
                            status=_cell(q.get("status")),
                        )
                        + f": {_cell(q.get('text'))}"
                    )
                out.append("")
            if ledger.get("blind_spots"):
                out += [f"#### {t('result.md.heading.blind_spots')}", ""]
                for spot in ledger["blind_spots"]:
                    basis = ", ".join(spot.get("basis") or []) or "-"
                    out.append(f"- {_cell(spot.get('text'))} ({_cell(basis)})")
                out.append("")

    return _lines("\n".join(out)) + "\n"


def export(ns: argparse.Namespace, _parser: Any, lang: str) -> int:
    """Execute ``agents-debate debates export``."""
    from .cli_client import client_for
    from .cli_format import _fail

    workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or None
    client = client_for(ns, lang)
    debate_id = ns.debate_id

    status, debate = _call(client, "debates.get", {"debate_id": debate_id}, workspace)
    if status == 0:
        print(tr("cli.error.unreachable", lang, url=client.url), file=sys.stderr)
        return 4
    if status >= 400:
        return _fail(debate, status, ns.json, lang)

    status, events = _all_events(client, debate_id, workspace)
    if status == 0:
        print(tr("cli.error.unreachable", lang, url=client.url), file=sys.stderr)
        return 4
    if status >= 400:
        return _fail(events, status, ns.json, lang)

    status, result = _call(client, "result.get", {"debate_id": debate_id}, workspace)
    if status == 0:
        print(tr("cli.error.unreachable", lang, url=client.url), file=sys.stderr)
        return 4
    if status == 404:
        result = None
    elif status >= 400:
        return _fail(result, status, ns.json, lang)

    status, ledger = _call(client, "ledger.get", {"debate_id": debate_id}, workspace)
    if status == 0:
        print(tr("cli.error.unreachable", lang, url=client.url), file=sys.stderr)
        return 4
    if status == 404:
        ledger = None
    elif status >= 400:
        return _fail(ledger, status, ns.json, lang)

    fmt = ns.format or ("json" if ns.json else "md")
    if fmt == "json":
        payload = {"debate": debate, "events": events, "result": result, "ledger": ledger}
        rendered = json.dumps(payload, ensure_ascii=False) + "\n"
    else:
        # Speech, intervention and source text is agent output: an image and every tag in it is
        # written as text (design 12 section 5), so a viewer of the file loads nothing from an
        # agent's address.
        rendered = no_images(render_debate_markdown(debate, events, result, ledger, lang))

    if ns.output:
        try:
            Path(ns.output).write_text(rendered, encoding="utf-8")
        except OSError:
            print(tr("cli.error.unwritable", lang, path=ns.output), file=sys.stderr)
            return 3
    else:
        print(rendered, end="")
    return 0
