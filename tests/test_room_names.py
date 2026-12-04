"""Room display names (ruling F40, Join row J.3 / NEW-277).

Verifies the single F40 display-name helper is shared by interventions and SSE presence frames:
when a member's email is available, ``presence`` emits the part before ``@`` rather than a raw
account id or full email address, matching ``interventions.sender_name``.
"""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces import stream
from agents_debate.faces.http import create_app
from agents_debate.identity import Platform, Principal, display_name
from agents_debate.service.context import Ctx
from agents_debate.service.events import EventPage, presence_person
from agents_debate.service.interventions import sender_name
from agents_debate.service.live import Hub


def _ctx(user_id: str, email: str | None, sender: str | None = None) -> Ctx:
    return Ctx(
        principal=Principal(user_id, email, "session", None, None, "en"),
        lang="en",
        request_id="req_test",
        platform=Platform("http://127.0.0.1:9"),
        workspace="team_" + "a" * 32,
        bearer="ams_test",
        sender=sender,
    )


@pytest.mark.parametrize(
    ("email", "user_id", "expected"),
    [
        ("alice@example.test", "usr_9f8e7d6c5b4a", "alice"),
        ("  lin.chen@corp.example  ", "ad-1234567890ab", "lin.chen"),
        ("bob", "usr_0001", "bob"),
        ("@example.test", "usr_fallback", "usr_fallback"),
        ("   ", "usr_blank", "usr_blank"),
        ("", "usr_empty", "usr_empty"),
        (None, "usr_none", "usr_none"),
    ],
)
def test_display_name_follows_ruling_f40(email: str | None, user_id: str, expected: str):
    assert display_name(email, user_id) == expected


def test_presence_and_interventions_share_f40_sender_name():
    ctx = _ctx("usr_9f8e7d6c5b4a", "dr.lin@example.test")
    entry = presence_person(ctx, "host")
    assert entry == {"user_id": "usr_9f8e7d6c5b4a", "display_name": "dr.lin", "role": "host"}
    assert entry["display_name"] == sender_name(ctx)
    assert "usr_9f8e7d6c5b4a" not in entry["display_name"]
    assert "@" not in entry["display_name"]

    no_email = _ctx("usr_legacy_01", None)
    assert presence_person(no_email, "participant") == {
        "user_id": "usr_legacy_01",
        "display_name": "usr_legacy_01",
        "role": "participant",
    }
    assert sender_name(no_email) == "usr_legacy_01"

    bridged = _ctx("usr_9f8e7d6c5b4a", "dr.lin@example.test", sender="Dr. Lin")
    assert sender_name(bridged) == "Dr. Lin"


def test_sse_stream_presence_frame_emits_f40_display_name(monkeypatch):
    monkeypatch.delenv("AD_DSN", raising=False)
    hub = Hub()
    monkeypatch.setattr(stream, "HUB", hub)
    debate_id = uuid4()
    principal = Principal("usr_raw_account_id", "alice@example.test", "session", None, None, "en")

    def fake_enter(_cap, ctx: Ctx, bearer: str | None, ws: str | None) -> None:
        ctx.principal = principal
        ctx.bearer = bearer
        ctx.workspace = ws

    monkeypatch.setattr(stream, "enter", fake_enter)
    monkeypatch.setattr(stream, "room", lambda _ctx, _did: ("host", None))
    monkeypatch.setattr(
        stream, "read_page", lambda _ctx, _did, _after, _limit: EventPage(items=[], last_seq=0)
    )

    # Stop the stream right after the initial presence frame is sent.
    orig_frames = stream.frames

    async def first_presence(ctx, did, sent, waiter):
        async for chunk in orig_frames(ctx, did, sent, waiter):
            yield chunk
            if b"event: presence\n" in chunk:
                return

    monkeypatch.setattr(stream, "frames", first_presence)

    app = create_app(Platform("http://127.0.0.1:9"))
    with TestClient(app) as client:
        resp = client.get(
            f"/ad/v1/w/me/debates/{debate_id}/events/stream",
            headers={"Authorization": "Bearer ams_test"},
        )
    assert resp.status_code == 200
    events = []
    event_name = None
    for line in resp.text.splitlines():
        if line.startswith("event: "):
            event_name = line[7:]
        elif line.startswith("data: ") and event_name:
            events.append((event_name, json.loads(line[6:])))
            event_name = None
    presence = [data for name, data in events if name == "presence"]
    assert presence == [
        {"users": [{"user_id": "usr_raw_account_id", "display_name": "alice", "role": "host"}]}
    ]
