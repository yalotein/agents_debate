"""People on the gate's agents_memory platform, for the tier-2 identity tests.

AD never imports agents_memory. An account is made the way an operator makes one: AM's own
command ``am admin users create`` run from AM's checkout and venv (``AD_GATE_AM_ROOT``) against
the throwaway database. Everything after that goes through AD's pass-through.
"""

import json
import os
import socket
import subprocess
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from agents_debate.identity import Platform
from agents_debate.protocol.result import Document, build
from agents_debate.web_session import forward
from tests.store.support import connect
from tests.tier2 import QA_DSN, pace_sign_in, throwaway

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = f"throwaway-{uuid.uuid4().hex}"


@dataclass(frozen=True)
class Person:
    user_id: str
    email: str
    # An ams_ session, kept out of the repr (I-097, NEW-719): a failing test's report names the
    # arguments of a frame by their repr, and a session must not reach a report. The user id
    # and the email still tell two persons apart there. A session handed on as a plain string
    # is the scrubber's, on every report (tests/report_redaction.py; ruling F104, option (a)).
    token: str = field(repr=False)


def am_root() -> Path:
    return Path(os.environ.get("AD_GATE_AM_ROOT") or ROOT.parent / "agents_memory")


def person() -> Person:
    """A new active account, signed in through AD's ``auth.login`` pass-through."""
    assert throwaway(QA_DSN)
    email = f"ad-{uuid.uuid4().hex[:12]}@example.test"
    root = am_root()
    command = [str(root / ".venv/bin/python"), "-m", "agents_memory.memory.cli", "--json"]
    done = subprocess.run(
        [*command, "admin", "users", "create", "--email", email, "--password-stdin"],
        cwd=root,
        input=PASSWORD + "\n",
        capture_output=True,
        text=True,
        timeout=120,
        env={"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "AGENTS_MEMORY_DSN": QA_DSN},
    )
    assert done.returncode == 0, done.stderr[-500:]
    user_id = json.loads(done.stdout)["user_id"]
    pace_sign_in()
    _, session = forward(Platform(), "auth.login", body={"email": email, "password": PASSWORD})
    return Person(user_id, email, session["access_token"])


def new_team(owner: Person) -> str:
    _, body = forward(Platform(), "workspaces.create", bearer=owner.token, body={"name": "T"})
    return body["team_id"]


def join(owner: Person, team: str, member: Person) -> None:
    """``members.add`` invites an existing account; it joins when it accepts."""
    platform = Platform()
    _, invite = forward(
        platform,
        "members.add",
        bearer=owner.token,
        path={"ws": team},
        body={"email": member.email, "role": "member"},
    )
    forward(
        platform, "invites.accept", bearer=member.token, path={"invite_id": invite["invite_id"]}
    )


def ended(
    api, host: Person, workspace: str, topic: str, seats: list[dict], ledger: dict,
    synthesis: dict, language: str = "en",
) -> tuple[str, Document]:  # fmt: skip
    """A debate ``host`` made in ``workspace`` that ended with ``ledger``, its result stored.

    ``seats`` (name, stance, kind) and ``ledger`` use placeholder seat ids; they become the ids
    of the created seats, in order. Returns the debate id and its result document.
    """
    made = api.post(f"/ad/v1/w/{workspace}/debates", headers={"Authorization": f"Bearer {host.token}"},
                    json={"topic": topic, "seats": [{k: s[k] for k in ("name", "stance", "kind")}
                                                    for s in seats]})  # fmt: skip
    assert made.status_code == 201, made.text
    debate = made.json()
    ids = {s["id"]: real["id"] for s, real in zip(seats, debate["seats"])}
    ledger = json.loads(json.dumps(ledger), object_hook=lambda o: {
        k: ids.get(v, v) if k.endswith("seat_id") else v for k, v in o.items()})  # fmt: skip
    doc = build({"id": debate["id"], "topic": topic, "language": language, "status": "completed",
                 "status_reason": "max_rounds", "rounds": 3, "config": {}},
                [{**s, "id": ids[s["id"]]} for s in seats], ["opening"], [], ledger, synthesis,
                (1, 1))  # fmt: skip
    with connect("owner") as conn:
        conn.execute("UPDATE agents_debate.debates SET status = 'completed', ended_at = now()"
                     " WHERE id = %s", (debate["id"],))  # fmt: skip
        conn.execute("INSERT INTO agents_debate.results (debate_id, tenant, document, markdown)"
                     " SELECT id, tenant, %s::jsonb, '' FROM agents_debate.debates WHERE id = %s",
                     (doc.model_dump_json(), debate["id"]))  # fmt: skip
    return debate["id"], doc


@contextmanager
def serving() -> Iterator[str]:
    """The AD API (``agents-debate serve``) on a free loopback port, for the CLI and MCP faces."""
    import uvicorn

    from agents_debate.faces.http import create_app

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "the AD API did not start"
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(10)
