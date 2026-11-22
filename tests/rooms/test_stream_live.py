"""Live rooms on real services (design 10 section 6; plan Wave 5 check: two stream readers see
the same order). The API runs on a loopback port, so the stream is read the way a browser or
``curl`` reads it. Events come from two writers at once: the host's edits through the API and
a runner's appends (written here with the owner DSN, the same statements and the same NOTIFY).
"""

import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import httpx
import pytest

from agents_debate.identity import Platform
from agents_debate.web_session import forward
from tests.service.support import join, new_team, person, serving
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [
    {"name": "Ana", "stance": "support", "kind": "claude_code"},
    {"name": "Ben", "stance": "oppose", "kind": "claude_code"},
]


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


@pytest.fixture(scope="module")
def room():
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as url:
        yield url, a, b, team


def new_debate(url: str, who, team: str) -> str:
    made = httpx.post(f"{url}/ad/v1/w/{team}/debates", headers=auth(who),
                      json={"topic": "Should rooms be live?", "seats": SEATS})  # fmt: skip
    assert made.status_code == 201, made.text
    return made.json()["id"]


def append(debate_id: str, count: int = 1, kind: str = "round.started") -> None:
    """What a runner writes: the seq statement, the rows, one NOTIFY at commit."""
    with connect("owner") as conn:
        for _ in range(count):
            (seq,) = conn.execute(
                "UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = %s"
                " RETURNING next_seq - 1", (debate_id,),
            ).fetchone()  # fmt: skip
            conn.execute(
                "INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind,"
                " actor_id, payload) SELECT tenant, id, %s, %s, 'runner', 'r1', '{}'"
                " FROM agents_debate.debates WHERE id = %s", (seq, kind, debate_id),
            )  # fmt: skip
        conn.execute("SELECT pg_notify('ad_events', %s)", (debate_id,))


class Frames:
    def __init__(self, response: httpx.Response) -> None:
        self.lines = response.iter_lines()

    def next(self) -> tuple[int | None, str, dict] | None:
        """The next frame, or None when the server closed the stream."""
        seq, event = None, None
        for line in self.lines:
            if line.startswith("id: "):
                seq = int(line[4:])
            elif line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
            elif line == "" and event:
                return seq, event, data
        return None

    def until(self, done) -> list[tuple[int | None, str, dict]]:
        seen = []
        while (got := self.next()) is not None:
            seen.append(got)
            if done(got):
                break
        return seen


@contextmanager
def stream(url: str, who, team: str, debate_id: str, last: int | None = None):
    headers = auth(who) | ({"Last-Event-ID": str(last)} if last is not None else {})
    path = f"{url}/ad/v1/w/{team}/debates/{debate_id}/events/stream"
    with httpx.Client(timeout=httpx.Timeout(20.0)) as client:
        with client.stream("GET", path, headers=headers) as response:
            assert response.status_code == 200, response.read()
            assert response.headers["content-type"].startswith("text/event-stream")
            yield Frames(response)


def seqs(frames) -> list[int]:
    return [seq for seq, _event, _data in frames if seq is not None]


def test_two_readers_see_one_order_and_a_late_reader_resumes_after_3(room):
    url, a, b, team = room
    debate = new_debate(url, a, team)  # seq 1
    with stream(url, a, team, debate) as ra, stream(url, b, team, debate) as rb:
        with ThreadPoolExecutor(4) as pool:  # two writers at once: the API and a "runner"
            edits = [
                pool.submit(
                    httpx.patch,
                    f"{url}/ad/v1/w/{team}/debates/{debate}",
                    headers=auth(a),
                    json={"title": f"t{i}"},
                )
                for i in range(5)
            ]
            runs = [pool.submit(append, debate) for _ in range(5)]  # fmt: skip
            assert all(f.result().status_code == 200 for f in edits)
            for run in runs:
                run.result()
        got_a, got_b = (r.until(lambda f: f[0] == 11) for r in (ra, rb))
    assert seqs(got_a) == seqs(got_b) == list(range(1, 12))
    assert [e for _s, e, _d in got_a if _s] == [e for _s, e, _d in got_b if _s]
    rooms = [d["users"] for _s, e, d in got_a if e == "presence"]
    assert any(
        {(u["user_id"], u["display_name"], u["role"]) for u in users}
        == {
            (a.user_id, a.email.split("@")[0], "host"),
            (b.user_id, b.email.split("@")[0], "participant"),
        }
        for users in rooms
    )
    first = next(d for _s, e, d in got_a if e == "debate.created")
    assert first["v"] == 1 and first["actor"] == {"kind": "user", "id": a.user_id}
    with stream(url, b, team, debate, last=3) as late:
        assert seqs(late.until(lambda f: f[0] == 11)) == list(range(4, 12))


def test_a_long_poll_waits_for_the_next_event_and_every_face_reads_the_same(room):
    url, a, _b, team = room
    debate = new_debate(url, a, team)
    path = f"{url}/ad/v1/w/{team}/debates/{debate}/events"
    timer = threading.Timer(1.0, append, (debate,))
    timer.start()
    started = time.monotonic()
    page = httpx.get(path, params={"after_seq": 1, "wait_s": 15}, headers=auth(a), timeout=30)
    assert page.status_code == 200 and time.monotonic() - started < 10
    assert [(e["seq"], e["type"]) for e in page.json()["items"]] == [(2, "round.started")]
    assert page.json()["last_seq"] == 2
    empty = httpx.get(path, params={"after_seq": 2, "wait_s": 1}, headers=auth(a))
    assert empty.json() == {"items": [], "last_seq": 2}
    env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": a.token}
    done = subprocess.run(
        [sys.executable, "-m", "agents_debate", "--json", "--workspace", team, "debates",
         "events", debate], capture_output=True, text=True, timeout=60, env=env,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == httpx.get(path, headers=auth(a)).json()


def test_turn_progress_while_a_turn_is_open(room):
    url, a, _b, team = room
    debate = new_debate(url, a, team)
    with connect("owner") as conn:
        turn_id = conn.execute(
            "WITH t AS (INSERT INTO agents_debate.turns (tenant, debate_id, seat_id, round, stage,"
            " attempt, status, created_at) SELECT tenant, debate_id, id, 1, 'opening', 1,"
            " 'offered', now() - interval '3 seconds' FROM agents_debate.seats"
            " WHERE debate_id = %s AND position = 0 RETURNING id)"
            " UPDATE agents_debate.debates SET current_turn_id = (SELECT id FROM t) WHERE id = %s"
            " RETURNING current_turn_id::text",
            (debate, debate),
        ).fetchone()[0]  # fmt: skip
    with stream(url, a, team, debate) as reader:
        offered = reader.until(lambda f: f[1] == "turn.progress")[-1][2]
    assert offered["turn_id"] == turn_id and offered["phase"] == "offered"
    assert offered["elapsed_s"] >= 3
    with connect("owner") as conn:
        conn.execute(
            "UPDATE agents_debate.turns SET status = 'claimed',"
            " claimed_at = now() - interval '5 seconds' WHERE id = %s",
            (turn_id,),
        )
    with stream(url, a, team, debate) as reader:
        frames = reader.until(lambda f: f[1] == "turn.progress")
    progress = frames[-1][2]
    assert progress["phase"] == "writing" and progress["elapsed_s"] >= 5 and progress["turn_id"]


def test_limits_slow_readers_and_removed_members_get_reset_frames(room):
    url, a, b, team = room
    debate = new_debate(url, a, team)
    others = [new_debate(url, a, team) for _ in range(4)]
    with stream(url, b, team, debate), stream(url, b, team, others[0]), \
            stream(url, b, team, others[1]), stream(url, b, team, others[2]), \
            stream(url, b, team, others[3]):  # fmt: skip
        with stream(url, b, team, debate) as sixth:  # 5 per user
            assert sixth.until(lambda f: False) == [(None, "reset", {"reason": "limit"})]

    with stream(url, a, team, debate) as slow:
        slow.until(lambda f: f[1] == "ping")
        append(debate, 300)  # more than 256 behind at one read
        tail = slow.until(lambda f: f[1] == "reset")
        assert tail[-1] == (None, "reset", {"reason": "slow"}) and slow.next() is None
        last = max(seqs(tail), default=1)
    with stream(url, a, team, debate, last=last) as back:  # catching up has no such cut
        assert seqs(back.until(lambda f: f[0] == 301)) == list(range(last + 1, 302))

    c = person()
    join(a, team, c)
    with stream(url, c, team, debate) as gone:
        gone.until(lambda f: f[0] == 301)
        forward(Platform(), "members.remove", bearer=a.token,
                path={"ws": team, "user_id": c.user_id})  # fmt: skip
        append(debate)  # the wake-up reads through the gate, which now says no
        assert gone.until(lambda f: f[1] == "reset")[-1] == (None, "reset", {"reason": "auth"})


def test_the_events_route_has_a_rate_per_credential(room):
    url, a, _b, team = room
    debate = new_debate(url, a, team)
    d = person()  # a fresh credential: its own count
    join(a, team, d)
    path = f"{url}/ad/v1/w/{team}/debates/{debate}/events"
    with httpx.Client(headers=auth(d)) as client:
        codes = [client.get(path).status_code for _ in range(60)]
        refused = client.get(path)
    assert codes == [200] * 60
    assert refused.status_code == 429 and refused.json()["error"]["code"] == "RATE_LIMITED"
    assert 0 < int(refused.headers["Retry-After"]) <= 60
    assert httpx.get(path, headers=auth(a)).status_code == 200  # another credential
