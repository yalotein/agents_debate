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

from tests.runner.support import fake_cli, first_in_queue, queue_debate, status, wait_until
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

ROOT = Path(__file__).resolve().parents[2]
# The same tag rule as scripts/scan_container.sh, so the gate keeps one runner image per checkout.
TAG = "agents-debate:scan-" + re.sub(r"[^a-zA-Z0-9_.-]", "-", ROOT.name) + "-runner"


def docker(*args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, **kw)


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
    cli_name = f"rescue-ad-cli-{uuid.uuid4().hex[:8]}"
    cli_check = docker(
        "run", "--rm", "--name", cli_name, "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
        "--tmpfs", "/home/appuser:rw,noexec,nosuid,size=16m,uid=10001,gid=10001,mode=0700",
        "--entrypoint", "/usr/local/bin/claude", TAG, "--version",
    )  # fmt: skip
    assert cli_check.returncode == 0, cli_check.stderr
    assert "Claude Code" in cli_check.stdout

    fake_cli(tmp_path, seconds=0.1, python="/usr/local/bin/python", seen_at="/fake")
    debate = first_in_queue(queue_debate(rounds=1))
    name = f"rescue-ad-runner-{uuid.uuid4().hex[:8]}"
    env = {**os.environ, "AD_RUNNER_DSN": in_container(os.environ["AD_RUNNER_DSN"])}
    started = docker(
        "run", "-d", "--rm", "--name", name, "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",
        "--tmpfs", "/home/appuser:rw,noexec,nosuid,size=64m,uid=10001,gid=10001,mode=0700",
        "-v", f"{tmp_path}:/fake", "-e", "PATH=/fake/bin:/app/.venv/bin:/usr/local/bin:/usr/bin:/bin",
        "-e", "AD_RUNNER_DSN", TAG, env=env,
    )  # fmt: skip
    assert started.returncode == 0, started.stderr
    try:
        wait_until(lambda: status(debate)[0] == "completed", 180, "the debate to complete")
        logs = docker("logs", name)
    finally:
        docker("stop", "-t", "30", name)
        docker("rm", "-f", name)

    assert status(debate) == ("completed", "max_rounds")
    said = logs.stdout + logs.stderr
    assert "offers claude_code" in said and f"debate {debate} claimed" in said
    assert (tmp_path / "pids").read_text().split(), "no speech ran the CLI inside the container"
