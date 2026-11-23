"""The runner image plays a debate end to end (rescue row 10.2, RC-23).

Builds ``Dockerfile --target runner`` under the tag scripts/scan_container.sh scans, then
``docker run``s it against the gate's throwaway Postgres with the fake debater CLI first on
PATH inside the container: the read canary is refused, the runner claims the queued debate and
completes it. Only the fake and the runner's DSN come in from outside; no login is in the image.
Gate tier 2 only; needs Docker.
"""

import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import pytest

from tests.runner.support import fake_cli, first_in_queue, one, queue_debate, status, wait_until
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

ROOT = Path(__file__).resolve().parents[2]
# The same tag rule as scripts/scan_container.sh, so the gate keeps one runner image per checkout.
TAG = "agents-debate:scan-" + re.sub(r"[^a-zA-Z0-9_.-]", "-", ROOT.name) + "-runner"
#: The runner's DSN for a container that has no network at all: nothing answers on the loopback's
#: port 1 either.
UNREACHABLE = "AD_RUNNER_DSN=postgresql://unused:unused@127.0.0.1:1/unused"
#: ``agents-debate runner`` as far as its canary, for a container that has no store to reach. The
#: runner checks the store first and stops there (ruling F57); the check is answered for it, and the
#: rest is the runner's own ``main``: the real CLI runs through ``claude_read_canary()`` and a kind
#: is refused, on stderr with exit 1, unless the canary was refused.
CANARY = """\
import sys
from agents_debate import runner

runner.store.preflight = lambda: None
sys.exit(runner.main([]))
"""


def docker(*args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, **kw)


def run_once(name: str, *args: str, timeout: int = 30, **kw) -> subprocess.CompletedProcess:
    """Run one short-lived container with a timeout and guaranteed cleanup."""
    try:
        return docker("run", "--name", name, *args, timeout=timeout, **kw)
    finally:
        docker("rm", "-f", name, timeout=15)


def wait_for_debate(name: str, debate: str, timeout: float = 180) -> str:
    """Wait for ``debate`` to complete; fail fast with logs if the container exits or times out."""

    def done_or_dead() -> bool:
        if status(debate)[0] == "completed":
            return True
        running = docker("inspect", "-f", "{{.State.Running}}", name, timeout=10).stdout.strip()
        if running != "true":
            logs = docker("logs", name, timeout=10)
            raise AssertionError(
                f"runner container {name} exited early:\n{logs.stdout}{logs.stderr}"
            )
        return False

    try:
        wait_until(done_or_dead, timeout, "the debate to complete")
    except AssertionError as exc:
        if "exited early" not in str(exc):
            logs = docker("logs", name, timeout=10)
            raise AssertionError(
                f"{exc}\n--- container logs ---\n{logs.stdout}{logs.stderr}"
            ) from exc
        raise
    logs = docker("logs", name, timeout=10)
    return logs.stdout + logs.stderr


def build_runner_image() -> None:
    old = docker("image", "inspect", "-f", "{{.Id}}", TAG).stdout.strip()
    built = docker("build", "-q", "--target", "runner", "-t", TAG, str(ROOT), timeout=1200)
    assert built.returncode == 0, built.stderr[-2000:]
    new = docker("image", "inspect", "-f", "{{.Id}}", TAG).stdout.strip()
    if old and old != new:
        docker("image", "rm", old)


def in_container(dsn: str) -> str:
    """The DSN as the container sees the host's loopback.

    shortcut: host.docker.internal is Docker Desktop's name for the host; a Linux Docker
    host needs ``--network host`` and the DSN unchanged, add that when the gate runs there.
    """
    parts = urlsplit(dsn)
    netloc = parts.netloc.replace(f"@{parts.hostname}:", "@host.docker.internal:")
    return urlunsplit(parts._replace(netloc=netloc))


def test_the_runner_image_completes_a_debate_with_the_cli_on_its_path(tmp_path):
    if shutil.which("docker") is None or docker("info").returncode != 0:
        pytest.fail("the runner image test needs Docker")
    build_runner_image()

    hardened = (
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "--tmpfs",
        "/home/appuser:rw,noexec,nosuid,size=16m,uid=10001,gid=10001,mode=0700",
    )

    cli_check = run_once(
        f"rescue-ad-cli-{uuid.uuid4().hex[:8]}",
        *hardened,
        "--entrypoint",
        "/usr/local/bin/claude",
        TAG,
        "--version",
        timeout=30,
    )
    assert cli_check.returncode == 0, cli_check.stderr
    assert "Claude Code" in cli_check.stdout

    # W102-01: /app, agents_debate/, and .venv stay root-owned and unwritable even without --read-only.
    app_check = run_once(
        f"rescue-ad-app-{uuid.uuid4().hex[:8]}",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--entrypoint",
        "/usr/local/bin/python",
        TAG,
        "-c",
        (
            "import os, pathlib\n"
            "for p in ('/app', '/app/agents_debate', '/app/.venv'):\n"
            "    assert os.stat(p).st_uid == 0, p\n"
            "    try:\n"
            "        (pathlib.Path(p) / 'PWNED').write_text('x')\n"
            "    except PermissionError:\n"
            "        pass\n"
            "    else:\n"
            "        raise AssertionError(f'{p} is writable by appuser')\n"
        ),
        timeout=30,
    )
    assert app_check.returncode == 0, app_check.stdout + app_check.stderr

    # W102-03: /home/appuser tmpfs copy-up keeps exact mode 700 (no setgid 2755 from Alpine adduser).
    home_mode = run_once(
        f"rescue-ad-home-{uuid.uuid4().hex[:8]}",
        *hardened,
        "--entrypoint",
        "stat",
        TAG,
        "-c",
        "%a",
        "/home/appuser",
        timeout=30,
    )
    assert home_mode.returncode == 0, home_mode.stderr
    assert home_mode.stdout.strip() == "700", f"unexpected /home/appuser mode: {home_mode.stdout!r}"

    # Ruling F57 (row J.2): with agents_memory's store out of reach the runner says so, in one
    # line, and exits 4 before it runs anything.
    store_down = run_once(
        f"rescue-ad-store-{uuid.uuid4().hex[:8]}",
        "--network",
        "none",
        *hardened,
        "-e",
        UNREACHABLE,
        TAG,
        timeout=60,
    )
    assert store_down.returncode == 4, store_down.stdout + store_down.stderr
    lines = [line for line in store_down.stderr.splitlines() if line.strip()]
    assert len(lines) == 1 and "AD_RUNNER_DSN" in lines[0], store_down.stderr

    # W102-09: real /usr/local/bin/claude executes through claude_read_canary() and fails closed
    # with no baked login inside the hardened container. `agents-debate runner` reaches its canary
    # only past the store check, which a container without a network can never pass, so the check
    # is answered for it (CANARY) and the rest is the runner's own main.
    canary = run_once(
        f"rescue-ad-canary-{uuid.uuid4().hex[:8]}",
        "--network",
        "none",
        *hardened,
        "-e",
        UNREACHABLE,
        "--entrypoint",
        "/app/.venv/bin/python",
        TAG,
        "-c",
        CANARY,
        timeout=60,
    )
    assert canary.returncode == 1, canary.stdout + canary.stderr
    assert (
        "INCONCLUSIVE" in canary.stderr and "not logged in" in canary.stderr.lower()
    ), canary.stderr

    fake_cli(tmp_path, seconds=0.1, python="/usr/local/bin/python", seen_at="/fake")
    debate = first_in_queue(queue_debate(rounds=1))
    name = f"rescue-ad-runner-{uuid.uuid4().hex[:8]}"
    try:
        env = {**os.environ, "AD_RUNNER_DSN": in_container(os.environ["AD_RUNNER_DSN"])}
        started = docker(
            "run", "-d", "--name", name, "--read-only", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges:true",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",
            "--tmpfs", "/home/appuser:rw,noexec,nosuid,size=64m,uid=10001,gid=10001,mode=0700",
            "-v", f"{tmp_path}:/fake",
            "-e", "PATH=/fake/bin:/app/.venv/bin:/usr/local/bin:/usr/bin:/bin",
            "-e", "AD_RUNNER_DSN", TAG, env=env, timeout=30,
        )  # fmt: skip
        assert started.returncode == 0, started.stderr
        said = wait_for_debate(name, debate, timeout=180)
    finally:
        try:
            try:
                docker("stop", "-t", "30", name, timeout=45)
            finally:
                docker("rm", "-f", name, timeout=15)
        finally:
            one(
                "UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL"
                " WHERE id = %s AND status IN ('queued', 'running', 'paused') RETURNING id",
                debate,
            )

    assert status(debate) == ("completed", "max_rounds")
    assert "offers claude_code" in said and f"debate {debate} claimed" in said
    assert (tmp_path / "pids").read_text().split(), "no speech ran the CLI inside the container"
