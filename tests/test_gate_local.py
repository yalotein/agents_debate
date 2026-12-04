"""The local gate replaces CI (owner ruling F12): it must keep every step CI ran."""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "gate_local.sh"
HOOK = ROOT / "scripts" / "hooks" / "pre-push"

# One fragment per step of .github/workflows/ci.yml.
CI_STEPS = (
    "-m pytest -q -p no:cacheprovider tests",
    # examples/ is user-facing code too (NEW-080).
    "-m ruff check agents_debate/ tests/ examples/",
    "-m black --check agents_debate/ tests/ examples/",
    "-m mypy agents_debate/",
    "scan_secrets.py --self-test",
    'secrets-tracked) run "$step" "$PY" scripts/scan_secrets.py ;;',
    "scan_secrets.py --history",
    "-m pip_audit --skip-editable",
    "scripts/scan_container.sh",
    "-m build",
    "scan_secrets.py --artifacts",
    "verify_artifact_boundary.py",
    "http.create_app().openapi()",  # the server extra delivered fastapi
)


def test_gate_runs_every_ci_step_and_parses():
    text = GATE.read_text(encoding="utf-8")
    assert [step for step in CI_STEPS if step not in text] == []
    subprocess.run(["bash", "-n", str(GATE)], check=True)


def test_pre_push_hook_runs_the_gate():
    assert os.access(HOOK, os.X_OK) and os.access(GATE, os.X_OK)
    assert "scripts/gate_local.sh" in HOOK.read_text(encoding="utf-8")
    assert "git config core.hooksPath scripts/hooks" in (ROOT / "CONTRIBUTING.md").read_text(
        encoding="utf-8"
    )


def _tier2_setup(env: dict) -> str:
    # Both cases stop before the gate makes a scratch dir or starts anything.
    script = "repo_root=$PWD logdir=/nonexistent PY=python; . scripts/gate_tier2.sh; "
    script += 'tier2_setup; echo "$?|$t2_key"'
    result = subprocess.run(
        ["bash", "-c", script], cwd=ROOT, env={**os.environ, **env}, capture_output=True, text=True
    )
    return result.stdout.strip()


def test_tier2_without_an_am_checkout_or_a_runtime_names_the_missing_key(tmp_path):
    assert _tier2_setup({"AD_GATE_AM_ROOT": str(tmp_path)}) == "1|AD_GATE_AM_ROOT"

    _am_checkout(tmp_path)
    env = {"AD_GATE_AM_ROOT": str(tmp_path), "C": str(tmp_path / "no-runtime")}
    assert _tier2_setup(env) == "1|C"


def _am_checkout(folder: Path, python: Path | None = None) -> None:
    """What tier2_setup looks for in an agents_memory checkout; its python is ``python`` when
    given, else this one."""
    (folder / "agents_memory" / "platform").mkdir(parents=True)
    (folder / "agents_memory" / "platform" / "app.py").write_text("", encoding="utf-8")
    (folder / ".venv" / "bin").mkdir(parents=True)
    (folder / ".venv" / "bin" / "python").symlink_to(python or sys.executable)


# A stand-in for the container runtime: `run` notes the port it is asked to publish (RUNS) and
# fails (STARTS set: starts). With TAKE set, `run` first puts a listener on that port, as another
# process that took it between the stack's own check and its start (TAKEN keeps that process's
# pid): TAKE=1 on the first `run` only.
RUNTIME = r"""\
import os
import socket
import subprocess
import sys
import time

if sys.argv[1] == "run":
    port = sys.argv[sys.argv.index("-p") + 1].split(":")[1]
    with open(os.environ["RUNS"]) as notes:
        take = os.environ.get("TAKE") == "all" or (
            os.environ.get("TAKE") == "1" and notes.read() == ""
        )
    if take:
        listen = (
            "import socket, sys, time\n"
            "s = socket.socket()\n"
            "s.bind(('127.0.0.1', int(sys.argv[1])))\n"
            "s.listen(1)\n"
            "time.sleep(30)\n"
        )
        idle = subprocess.DEVNULL
        listener = subprocess.Popen(
            [sys.executable, "-c", listen, port], stdin=idle, stdout=idle, stderr=idle
        )
        with open(os.environ["TAKEN"], "a") as taken:
            taken.write(f"{listener.pid}\n")
        for _ in range(500):  # it listens before this runtime has "failed"
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", int(port))) == 0:
                    break
            time.sleep(0.01)
    with open(os.environ["RUNS"], "a") as notes:
        notes.write(f"{port}\n")
    sys.exit(0 if os.environ.get("STARTS") else 1)
"""

# A stand-in for the agents_memory venv's python: it notes each call's database addresses (the
# part of a DSN after the login, in ``addresses`` next to itself) and fails from its second call,
# so the setup stops there, before anything real runs.
RECORDER = r"""\
import os
import sys

seen = [arg.rpartition("@")[2] for arg in sys.argv[1:] if "postgresql://" in arg]
seen += [value.rpartition("@")[2] for value in os.environ.values() if "postgresql://" in value]
notes = os.path.join(os.path.dirname(os.path.abspath(__file__)), "addresses")
with open(notes, "a") as handle:
    handle.writelines(f"{address}\n" for address in seen)
sys.exit(0 if "-c" in sys.argv else 1)
"""


def _tier2_starts(
    folder: Path, env: dict, am_python: Path | None = None
) -> tuple[list[str], str, list[str]]:
    """tier2_setup on a stand-in runtime: the lines the setup printed, its ``exit|t2_detail``,
    and the ports the runtime was asked to publish, in order."""
    runtime, notes = folder / "runtime.py", folder / "runs"
    runtime.write_text(RUNTIME, encoding="utf-8")
    notes.touch()
    command, log = folder / "container", folder / "log"
    log.mkdir()
    command.write_text(
        f'#! /bin/bash\nexec "{sys.executable}" "{runtime}" "$@"\n', encoding="utf-8"
    )
    command.chmod(0o755)
    if am_python is not None:  # the checkout's python: a launcher, as the runtime's
        launcher = folder / "am-python"
        launcher.write_text(
            f'#! /bin/bash\nexec "{sys.executable}" "{am_python}" "$@"\n', encoding="utf-8"
        )
        launcher.chmod(0o755)
        am_python = launcher
    _am_checkout(folder, am_python)
    script = f"repo_root=$PWD logdir={log}; . scripts/gate_tier2.sh; "
    script += 'tier2_setup; echo "== $?|$t2_detail|$t2_pg"'
    base = {
        "C": str(command),
        "PY": sys.executable,
        "AD_GATE_AM_ROOT": str(folder),
        "RUNS": str(notes),
    }
    done = subprocess.run(
        ["bash", "-c", script],
        cwd=ROOT,
        env={**os.environ, **base, **env},
        capture_output=True,
        text=True,
    )
    *printed, last = done.stdout.splitlines()
    return printed, last.removeprefix("== "), notes.read_text().split()


def _port() -> int:
    """A loopback port the system picks, then leaves."""
    with socket.socket() as picked:
        picked.bind(("127.0.0.1", 0))
        return picked.getsockname()[1]


def _stop_listeners(folder: Path) -> None:
    with suppress(FileNotFoundError, ValueError, ProcessLookupError):
        for pid in (folder / "taken").read_text().split():
            os.kill(int(pid), signal.SIGTERM)


MOVED = "127.0.0.1:{} is in use by another process; the stack's Postgres is on 127.0.0.1:{} instead"


def test_tier2_publishes_postgres_on_the_port_it_is_asked_for(tmp_path):
    port = _port()
    printed, result, asked = _tier2_starts(tmp_path, {"AD_GATE_PG_PORT": str(port)})
    code, detail, name = result.split("|")
    assert printed == [] and asked == [str(port)]  # a start that fails for another reason: once
    assert code == "1"
    assert detail == f"could not start {name} on 127.0.0.1:{port} (see {tmp_path}/log/tier2-pg.log)"


@pytest.mark.parametrize(
    "closed", [False, True], ids=["a live connection", "a closed connection's remnant"]
)
def test_tier2_keeps_the_port_while_only_a_connections_end_is_on_it(tmp_path, closed):
    port = _port()
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    client = socket.socket()
    client.bind(("127.0.0.1", port))
    client.connect(server.getsockname())
    peer, _ = server.accept()
    if closed:  # the end on the port closed first, then its peer: TIME_WAIT stays on the port
        client.close()
        peer.close()
    try:
        printed, _, asked = _tier2_starts(tmp_path, {"AD_GATE_PG_PORT": str(port)})
    finally:
        peer.close()
        client.close()
        server.close()
    # The runtime binds over it (seen on Apple Container 1.4.1), so the stack does not move.
    assert printed == [] and asked == [str(port)]


def test_tier2_takes_another_port_when_another_process_listens_on_the_asked_for_one(tmp_path):
    port = _port()
    with socket.socket() as other:  # another process's server, on the port the run asks for
        other.bind(("127.0.0.1", port))
        other.listen(1)
        printed, result, asked = _tier2_starts(tmp_path, {"AD_GATE_PG_PORT": str(port)})
    code, detail, name = result.split("|")
    assert len(asked) == 1 and asked[0] != str(port)
    assert printed == [MOVED.format(port, asked[0])]
    assert code == "1"
    assert (
        detail
        == f"could not start {name} on 127.0.0.1:{asked[0]} (see {tmp_path}/log/tier2-pg.log)"
    )


@pytest.mark.parametrize("take", ["1", "all"])
def test_tier2_starts_again_when_the_port_is_taken_under_it(tmp_path, take):
    port = _port()
    env = {"AD_GATE_PG_PORT": str(port), "TAKE": take, "TAKEN": str(tmp_path / "taken")}
    try:
        printed, result, asked = _tier2_starts(tmp_path, env)
    finally:
        _stop_listeners(tmp_path)
    assert asked[0] == str(port)
    assert len(set(asked)) == len(asked) == (2 if take == "1" else 3)  # moved once, or gave up
    assert printed == [MOVED.format(held, fresh) for held, fresh in zip(asked, asked[1:])]
    assert f"on 127.0.0.1:{asked[-1]} (see " in result


@pytest.mark.parametrize("held", [False, True], ids=["free", "another process listens on it"])
def test_tier2_points_every_database_at_the_port_postgres_was_published_on(tmp_path, held):
    port, other = _port(), socket.socket()
    if held:
        other.bind(("127.0.0.1", port))
        other.listen(1)
    recorder = tmp_path / "recorder.py"
    recorder.write_text(RECORDER, encoding="utf-8")
    env = {"AD_GATE_PG_PORT": str(port), "STARTS": "1"}
    try:
        _, result, asked = _tier2_starts(tmp_path, env, recorder)
    finally:
        other.close()
    code, detail, _ = result.split("|")
    assert code == "1"  # the recorder's second call fails: the setup stops at the provision
    assert (
        detail
        == f"agents_memory provision or migrate failed (see {tmp_path}/log/tier2-am-setup.log)"
    )
    addresses = (tmp_path / "addresses").read_text().split()
    # The owner, read first; then owner, app, migrate and maintenance, handed to the provision.
    assert len(addresses) == 5
    assert set(addresses) == {f"127.0.0.1:{asked[0]}/agents_memory_qa"}
    assert (asked[0] != str(port)) is held


def test_gate_refuses_an_unknown_tier():
    result = subprocess.run(["bash", str(GATE), "--tier", "3"], capture_output=True, text=True)
    assert result.returncode == 2 and "--tier 1|2" in result.stderr


WEB_PARTS = (
    "install --frozen-lockfile",
    "pnpm -C web typecheck",
    "pnpm -C web lint",
    "pnpm -C web test",
    "pnpm -C web test:locales",  # the en/zh catalogue key-equality test
    "pnpm -C web build",
    "pnpm -C web check:api",
)


def _web_check(path: str) -> subprocess.CompletedProcess:
    script = f"eval \"$(sed -n '/^web_check() {{/,/^}}/p' {GATE})\"; PATH={path} web_check"
    return subprocess.run(["/bin/bash", "-c", script], cwd=ROOT, capture_output=True, text=True)


def test_tier1_runs_the_web_app_checks():
    text = GATE.read_text(encoding="utf-8")
    assert 'STEPS="tests ruff black mypy web ' in text
    assert [part for part in WEB_PARTS if part not in text] == []


def test_web_step_fails_without_node_or_pnpm(tmp_path):
    no_node = _web_check(str(tmp_path))
    assert no_node.returncode == 1 and "web: node is not on PATH" in no_node.stdout
    (tmp_path / "node").symlink_to("/usr/bin/true")
    no_pnpm = _web_check(str(tmp_path))
    assert no_pnpm.returncode == 1 and "web: pnpm is not on PATH" in no_pnpm.stdout


def test_the_contract_gate_runs_only_the_contract_file_and_a_skip_fails(tmp_path):  # row 8.4
    script = ROOT / "scripts" / "gate_contract.sh"
    assert "tier2_tests tests/contract/test_memory_front_door.py" in script.read_text("utf-8")
    env = {**os.environ, "AD_GATE_AM_ROOT": str(tmp_path), "TMPDIR": str(tmp_path)}
    result = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True)
    assert result.returncode == 1 and "SKIPPED: AD_GATE_AM_ROOT" in result.stdout
