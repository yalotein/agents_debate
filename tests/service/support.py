"""People on the gate's agents_memory platform, for the tier-2 identity tests.

AD never imports agents_memory. An account is made the way an operator makes one: AM's own
command ``am admin users create`` run from AM's checkout and venv (``AD_GATE_AM_ROOT``) against
the throwaway database. Everything after that goes through AD's pass-through.
"""

import json
import os
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

from agents_debate.identity import Platform
from agents_debate.web_session import forward
from tests.tier2 import QA_DSN, throwaway

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = f"throwaway-{uuid.uuid4().hex}"


@dataclass(frozen=True)
class Person:
    user_id: str
    email: str
    token: str  # an ams_ session


def am_root() -> Path:
    return Path(os.environ.get("AD_GATE_AM_ROOT") or ROOT.parent / "agents_memory")


def person() -> Person:
    """A new active account, signed in through AD's ``auth.login`` pass-through."""
    assert throwaway(QA_DSN)
    email = f"ad-{uuid.uuid4().hex[:12]}@example.test"
    root = am_root()
    command = [str(root / ".venv/bin/python"), "-m", "extensions.memory.cli", "--json"]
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
