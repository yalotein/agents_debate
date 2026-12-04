"""The result document ``debate-result/1`` as markdown (design 11 section 8), from the models of
``result.py``: the text a host reads in the CLI and in the exported file."""

from __future__ import annotations

from typing import Any, Optional

from .result import CLAIM_MAP, Document, no_images, url_text


def _cell(value: Any) -> str:
    """Agent text in one table cell: no line break and no column break."""
    text = "-" if value is None or value == "" else str(value)
    return " ".join(text.split()).replace("|", "\\|")


def _table(head: list[str], rows: list[list[Any]], none: str) -> list[str]:
    if not rows:
        return [none, ""]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return lines + ["| " + " | ".join(_cell(v) for v in row) + " |" for row in rows] + [""]


def _joined(items: list[str]) -> str:
    return ", ".join(items) or "-"


def markdown(doc: Document) -> str:
    """The document as markdown in the debate's language, headings from ``result.md.*``. Agent
    text sits in one-line cells and list items, the judge's prose in a quote, so none of it can
    open a heading of its own; an image and every tag in it is text (``no_images``)."""
    from agents_debate.i18n import tr  # i18n imports utils, which imports the engine

    lang = doc.language or "en"

    def t(key: str, **params: object) -> str:
        return tr(key, lang, **params)

    def flag(value: Optional[bool]) -> str:
        return t({None: "result.md.unchecked", True: "result.md.yes", False: "result.md.no"}[value])

    def section(key: str) -> None:
        out.extend([f"## {t('result.md.heading.' + key)}", ""])

    def items(lines: list[str]) -> None:
        out.extend([*(f"- {line}" for line in lines), ""] if lines else [none, ""])

    none = t("result.md.none")
    seats = []
    for s in doc.seats:
        kind = filter(None, (s.stance, s.kind, s.model))  # an external seat's kind is a2a
        seats.append(f"{s.letter or '-'} {s.name} ({', '.join(kind)})")
    status = doc.status + (f" ({doc.status_reason})" if doc.status_reason else "")
    out = [f"# {_cell(doc.topic)}", ""]
    out += [
        t("result.md.summary", status=status, rounds=doc.rounds, seats=_cell(", ".join(seats))),
        "",
    ]

    section("verdict")
    syn = doc.synthesis
    if syn.recommendation is not None and syn.confidence is not None:
        out.append(tr("transcript.judge.recommendation", lang, text=_cell(syn.recommendation)))
        out += ["", tr("transcript.judge.confidence", lang, percent=f"{syn.confidence:.0%}"), ""]
    if syn.text:
        out += [*(f"> {line}".rstrip() for line in syn.text.splitlines()), ""]
    else:
        stopped = tr("speech_outcome.STOPPED", lang) + " " if syn.reason == "STOPPED" else ""
        out += [stopped + tr("result.synthesis.none", lang), ""]

    section("positions")
    rows: list[list[Any]] = [
        [p.seat, p.stance, p.position, p.confidence is not None and f"{p.confidence:.0%}" or None,
         p.would_change_my_mind]
        for p in doc.positions
    ]  # fmt: skip
    cols: tuple[str, ...] = ("seat", "stance", "position", "confidence", "change")
    out += _table([t(f"result.md.col.{c}") for c in cols], rows, none)

    section("claim_map")
    head = [
        t(f"result.md.col.{c}") for c in ("label", "seat", "round", "claim", "evidence", "replies")
    ]
    for name, state in CLAIM_MAP.items():
        rows = [
            [c.label, c.seat, c.round, c.text, _joined(c.evidence),
             "; ".join(f"{r.by} {r.move} (R{r.round}): {r.text}" for r in c.replies)]
            for c in getattr(doc, name)
        ]  # fmt: skip
        out += [f"### {t('result.md.state.' + state)}", "", *_table(head, rows, none)]

    section("concessions")
    items([t("result.md.conceded", label=c.label, seat=c.seat, round=c.conceded_round or "-")
           + f": {_cell(c.text)}" for c in doc.conceded])  # fmt: skip
    section("open_questions")
    items([t("result.md.question", label=q.label, by=q.from_, to=q.to or "-", status=q.status)
           + f": {_cell(q.text)}" for q in doc.open_questions])  # fmt: skip
    section("blind_spots")
    for source in dict.fromkeys(s.source for s in doc.blind_spots):
        out += [f"### {t('result.md.spot.' + source)}", ""]
        items([f"{_cell(s.text)} ({_joined(s.basis)})" for s in doc.blind_spots
               if s.source == source])  # fmt: skip
    if not doc.blind_spots:
        out += [none, ""]
    section("dissent")
    items([t("result.md.dissent", seat=d.seat, holds=_joined(d.holds), rejects=_joined(d.rejects))
           + f": {_cell(d.position)}" for d in doc.dissent])  # fmt: skip

    section("evidence")
    cols = ("source", "url", "cited_by", "supports", "against", "reachable", "grounded",
            "contradicted")  # fmt: skip
    rows = [
        [s.id, url_text(s.url), _joined(s.cited_by), _joined(s.supports), _joined(s.against),
         flag(s.reachable), flag(s.grounded), flag(s.contradicted)]
        for s in doc.evidence
    ]  # fmt: skip
    out += _table([t(f"result.md.col.{c}") for c in cols], rows, none)

    section("method")
    m, e = doc.method, doc.events
    judge = " ".join(filter(None, (m.judge.kind, m.judge.model))) if m.judge else "-"
    items([
        t("result.md.stages", stages=_joined(m.stages)),
        t("result.md.early_stop", value=flag(m.early_stop)),
        t("result.md.footers", **{k: m.footers.get(k, 0) for k in ("ok", "failed", "absent")}),
        t("result.md.misses", misses=_joined([f"{k} {v}" for k, v in sorted(m.misses.items())])),
        t("result.md.judge", judge=judge),
        t("result.md.memory", count=len(doc.memory.recalled)),
        t("result.md.events", first=e.first_seq or "-", last=e.last_seq or "-"),
    ])  # fmt: skip
    return no_images("\n".join(out).strip()) + "\n"
