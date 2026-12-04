"""The event catalogue (design 10 section 4; ruling F29: the archive import's two types).

Fails when code writes a stored type that is not in ``EVENT_TYPES``, when a capability says it
emits one that is not, or when the envelope can lose ``v``. Every quoted ``family.word`` in the
package's Python and SQL counts as a write unless it is listed below as something else.
"""

import re
from pathlib import Path

import agents_debate
from agents_debate.faces.http import create_app
from agents_debate.faces.stream import frame, stored
from agents_debate.identity import Platform
from agents_debate.service.events import EVENT_TYPES, LIVE_FRAMES, Event, envelope
from agents_debate.service.registry import CAPS

PACKAGE = Path(agents_debate.__file__).parent
FAMILIES = (
    "debate|speech|round|turn|seat|intervention|control|result|claim|reply|question|blind_spot"
    "|memory"
)
LITERAL = re.compile(rf"""['"]((?:{FAMILIES})\.[a-z_]+)['"]""")
NOT_EVENTS = {
    "debate.deleted": "an audit_log action (design 12 section 8)",
    "memory.share_with_remote_enabled": "an audit_log action (design 12 section 8)",
    "turn.completed": "a line of the Codex CLI's own JSON output",
    "turn.failed": "a line of the Codex CLI's own JSON output (its read canary reads it)",
    "result.get": "a capability id (design 20 section 3.2)",
    "memory.publish": "a capability id (design 20 section 3.2)",
}
#: Design 10 section 4, Waves 4, 5, 7 and 8, plus ruling F29.
DESIGN = {
    "debate.created", "debate.updated", "debate.queued", "debate.started", "debate.resumed",
    "round.started", "turn.offered", "turn.claimed", "speech.accepted", "speech.failed",
    "seat.assigned", "seat.muted", "intervention.posted", "intervention.delivered",
    "intervention.dropped", "control.paused", "control.resumed", "control.stop_requested",
    "result.ready", "debate.completed", "debate.imported", "speech.imported",
    "claim.added", "claim.status_changed", "reply.added", "question.added", "question.answered",
    "blind_spot.added", "memory.recalled", "memory.published",
}  # fmt: skip


def written() -> dict[str, str]:
    """Every quoted ``family.word`` and the first file that quotes it. The catalogue's own list
    (``service/events.py``) does not count: it quotes every type, written or not (ADWEB-3)."""
    found: dict[str, str] = {}
    for path in [*PACKAGE.rglob("*.py"), *PACKAGE.rglob("*.sql")]:
        if path.parent.name == "service" and path.name == "events.py":
            continue
        for match in LITERAL.finditer(path.read_text("utf-8")):
            found.setdefault(match.group(1), str(path.relative_to(PACKAGE)))
    return found


def test_every_type_the_code_writes_is_in_the_catalogue():
    found = written()
    unknown = {t: where for t, where in found.items()
               if t not in EVENT_TYPES and t not in LIVE_FRAMES and t not in NOT_EVENTS}  # fmt: skip
    assert not unknown, f"add these to EVENT_TYPES (design 10 section 4) or NOT_EVENTS: {unknown}"
    assert {"speech.imported", "debate.imported", "speech.accepted"} <= set(found)


def test_every_type_in_the_catalogue_is_written_somewhere():
    """R1 lenses:ADWEB-3: ``seat.muted`` sat in the catalogue and nowhere else, and the web waited
    on an event that never came. A type nothing writes is not read from the catalogue alone."""
    found = written()
    assert [t for t in EVENT_TYPES if t not in found] == []


def test_the_catalogue_is_the_design_and_capabilities_emit_only_from_it():
    assert set(EVENT_TYPES) == DESIGN and len(EVENT_TYPES) == len(DESIGN)
    assert not set(EVENT_TYPES) & set(LIVE_FRAMES)
    assert {t for cap in CAPS for t in cap.emits} <= set(EVENT_TYPES)


def test_meta_lists_the_catalogue():
    app = create_app(Platform("http://127.0.0.1:9"))
    meta = next(r for r in app.routes if getattr(r, "path", "") == "/ad/v1/meta")
    assert meta.endpoint()["event_types"] == list(EVENT_TYPES)
    assert meta.endpoint()["memory_tools"]["record_finding"][-1] == "idempotency_key"


def test_an_envelope_always_carries_v_and_a_frame_carries_the_envelope():
    assert Event.model_fields["v"].is_required()
    debate = "00000000-0000-4000-8000-000000000001"
    row = (3, "speech.accepted", "seat", "s1", 1, None, {"text": "a\nb"}, "2026-11-22T09:30:00Z")
    event = envelope(debate, row)  # type: ignore[arg-type]
    text = stored(event).decode()
    lines = text.split("\n")
    assert lines[:2] == ["id: 3", "event: speech.accepted"] and text.endswith("\n\n")
    assert lines[2].startswith('data: {"v":1,') and '"text":"a\\nb"' in lines[2]
    assert frame("reset", {"reason": "slow"}) == b'event: reset\ndata: {"reason":"slow"}\n\n'
