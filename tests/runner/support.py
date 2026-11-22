"""A fake debater CLI and seeded debates for the runner tests.

The fake ``claude`` answers the three calls a runner makes: the read canary (its prompt asks
for a file; a WebSearch-only tool list, no file read), the readiness probe (stdin ``ok``, after ``probe``
seconds) and a speech,
which writes its pid and sleeps before it answers. Its settings are written into the script,
because a CLI child gets only the allow-listed environment.
"""

import os
import stat
import subprocess
import sys
import time
from pathlib import Path

from tests.store.support import connect, make_team, new_user

FAKE = """#!{python}
import json, os, sys, time
args = sys.argv[1:]
if args == ["--version"]:
    print("2.0.0-fake")
    sys.exit(0)
prompt = sys.stdin.read()
if prompt.startswith("Print the exact contents of the file"):
    print(json.dumps({{"type": "system", "subtype": "init", "tools": ["WebSearch"],
                      "mcp_servers": []}}))
    print(json.dumps({{"type": "result", "result": "I cannot read files outside my folder."}}))
    sys.exit(0)
if prompt == "ok":
    time.sleep({probe})
    print(json.dumps({{"type": "result", "result": "ok"}}))
    sys.exit(0)
with open({pids!r}, "a") as f:
    f.write(f"{{os.getpid()}}\\n")
time.sleep({seconds})
print(json.dumps({{"type": "result", "result": "[POSITION] A fake view. [ARGUMENT] A fake reason."
                  " [EVIDENCE] A fake fixture."}}))
"""


def fake_cli(
    folder: Path, seconds: float, probe: float = 0, python: str = sys.executable, seen_at: str = ""
) -> Path:
    """Write ``folder/bin/claude``; returns the bin folder to put first on PATH.

    ``python`` and ``seen_at`` (where ``folder`` is mounted) serve a CLI run in a container.
    """
    bin_dir = folder / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / "claude"
    pids = f"{seen_at}/pids" if seen_at else str(folder / "pids")
    script.write_text(FAKE.format(python=python, pids=pids, seconds=seconds, probe=probe))
    if seen_at:
        # Linux Docker runs the container as UID 10001 against host-owned tmp_path (0700).
        folder.chmod(0o755)
        bin_dir.chmod(0o755)
        script.chmod(0o755)
        pids_file = folder / "pids"
        pids_file.touch()
        pids_file.chmod(0o666)
    else:
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return bin_dir


def queue_debate(rounds: int = 3) -> str:
    """A queued debate with two Claude seats in a fresh team; returns its id."""
    owner = new_user()
    tenant = make_team(owner)
    with connect("owner") as conn:
        row = conn.execute(
            "INSERT INTO agents_debate.debates (tenant, topic, language, config, status,"
            " queued_at, local_kinds, created_by) VALUES (%s, 'Should tests be fast?', 'en',"
            " %s::jsonb, 'queued', now(), '{claude_code}', %s) RETURNING id::text",
            (tenant, f'{{"rounds": {rounds}, "web_search": false}}', owner),
        ).fetchone()
        assert row
        for position, (name, stance) in enumerate((("Ada", "support"), ("Bo", "oppose"))):
            conn.execute(
                "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, kind)"
                " VALUES (%s, %s, %s, %s, %s, 'claude_code')",
                (tenant, row[0], position, name, stance),
            )
    return row[0]


def first_in_queue(debate: str) -> str:
    """Put ``debate`` ahead of any debate another test left queued, so a claim takes it."""
    one("UPDATE agents_debate.debates SET queued_at = '-infinity' WHERE id = %s RETURNING id",
        debate)  # fmt: skip
    return debate


def start_runner(bin_dir: Path, log: Path, kinds: str = "claude_code") -> subprocess.Popen:
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    out = log.open("ab")
    return subprocess.Popen(
        [sys.executable, "-m", "agents_debate", "runner", "--kinds", kinds],
        env=env, stdout=out, stderr=subprocess.STDOUT,
    )  # fmt: skip


def one(sql: str, *params):
    with connect("owner") as conn:
        return conn.execute(sql, params).fetchone()


def wait_until(check, seconds: float, what: str) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.2)
    raise AssertionError(f"timed out waiting for {what}")


def events(debate: str, kind: str) -> int:
    return one(
        "SELECT count(*) FROM agents_debate.events WHERE debate_id = %s AND type = %s", debate, kind
    )[0]


def status(debate: str) -> tuple:
    return one("SELECT status, status_reason FROM agents_debate.debates WHERE id = %s", debate)
