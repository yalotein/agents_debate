"""Exercise old/current source GUI service stop/start and archive rollback locally."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STREAMLIT = ROOT / ".venv" / "bin" / "streamlit"
OLD_TAG = "v0.1.0"


def _run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(command, check=check, text=True, capture_output=True)


def _health(port: int) -> bool:
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/_stcore/health", timeout=1
        ) as response:
            return response.status == 200
    except (OSError, urllib.error.URLError):
        return False


def _unit_property(unit: str, key: str) -> str:
    result = _run(
        ["systemctl", "--user", "show", unit, f"--property={key}", "--value"], check=False
    )
    return result.stdout.strip()


def _unit_memory_peak(unit: str) -> int | None:
    value = _unit_property(f"{unit}.service", "MemoryPeak")
    return int(value) if value.isdigit() else None


def _start(unit: str, launcher: Path, temp: Path) -> int:
    try:
        _run(
            [
                "systemd-run",
                "--user",
                "--collect",
                "--unit",
                unit,
                "--property=Type=simple",
                "--property=MemoryMax=256M",
                "--property=MemorySwapMax=0",
                "--property=CPUQuota=200%",
                "--property=TasksMax=128",
                "--property=RuntimeMaxSec=120s",
                "--property=TimeoutStopSec=10s",
                "--property=KillMode=control-group",
                "--property=UMask=0077",
                str(launcher),
            ]
        )
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            if _health(int((temp / "port").read_text())):
                main_pid = int(_unit_property(f"{unit}.service", "MainPID") or "0")
                if main_pid:
                    return main_pid
            state = _unit_property(f"{unit}.service", "ActiveState")
            if state in {"failed", "inactive"}:
                detail = _run(
                    [
                        "systemctl",
                        "--user",
                        "show",
                        f"{unit}.service",
                        "--property=Result",
                        "--value",
                    ],
                    check=False,
                ).stdout.strip()
                raise RuntimeError(
                    f"{unit} failed before health check (state={state}, result={detail})"
                )
            time.sleep(0.25)
        raise TimeoutError(f"{unit} did not become healthy within 35 seconds")
    except BaseException:
        subprocess.run(
            ["systemctl", "--user", "stop", f"{unit}.service"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        raise


def _stop(unit: str, port: int) -> None:
    _run(["systemctl", "--user", "stop", f"{unit}.service"])
    if _health(port):
        raise AssertionError(f"health endpoint remained available after stopping {unit}")
    main_pid = _unit_property(f"{unit}.service", "MainPID")
    if main_pid not in ("", "0"):
        raise AssertionError(f"{unit} still reports a main process after stop")


def _copy_old_source(destination: Path) -> None:
    archive_path = destination.parent / "previous-tag.tar"
    with archive_path.open("wb") as archive_file:
        subprocess.run(
            ["git", "archive", "--format=tar", OLD_TAG, "agents_debate", "gui"],
            cwd=ROOT,
            stdout=archive_file,
            check=True,
        )
    destination.mkdir(mode=0o700)
    with tarfile.open(archive_path) as archive:
        archive.extractall(destination, filter="data")
    archive_path.unlink()


def _copy_current_source(destination: Path) -> None:
    destination.mkdir(mode=0o700)
    shutil.copytree(
        ROOT / "agents_debate",
        destination / "agents_debate",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copytree(
        ROOT / "gui", destination / "gui", ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )


def _write_launcher(path: Path, source_link: Path, output_dir: Path, home: Path, port: int) -> None:
    clean_env = {
        "PATH": f"{ROOT / '.venv' / 'bin'}:/usr/bin:/bin",
        "HOME": str(home),
        "PYTHONPATH": str(source_link),
        "PYTHONUNBUFFERED": "1",
        "PYTHON_DOTENV_DISABLED": "1",
        "AGENTS_DEBATE_OUTPUTS_DIR": str(output_dir),
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        "XDG_CACHE_HOME": str(home / ".cache"),
    }
    command = [
        str(STREAMLIT),
        "run",
        str(source_link / "gui" / "app.py"),
        "--server.address=127.0.0.1",
        f"--server.port={port}",
        "--server.headless=true",
    ]
    path.write_text(
        "#!/usr/bin/env python3\n"
        "import os\n"
        f"os.execve({str(STREAMLIT)!r}, {command!r}, {clean_env!r})\n",
        encoding="utf-8",
    )
    path.chmod(0o700)


def _switch_source(link: Path, target: Path) -> None:
    link.unlink(missing_ok=True)
    link.symlink_to(target, target_is_directory=True)


def _export_current_archive(source_link: Path, output_dir: Path, temp: Path) -> Path:
    script = """import sys
from agents_debate.core.state import create_initial_state, create_message
from agents_debate.utils.export import DebateExporter
from pathlib import Path
state = create_initial_state(topic='D15 synthetic upgrade rollback', agents=[{'name':'A','stance':'neutral'}], config={})
state['messages'] = [create_message(agent_name='A', content='Synthetic archive readability marker.', state=state)]
path = Path(DebateExporter.export_to_json(state, output_dir=Path(sys.argv[1])))
print(path)
"""
    env = {
        "PATH": f"{ROOT / '.venv' / 'bin'}:/usr/bin:/bin",
        "HOME": str(temp / "home"),
        "PYTHONPATH": str(source_link),
        "PYTHON_DOTENV_DISABLED": "1",
        "AGENTS_DEBATE_OUTPUTS_DIR": str(output_dir),
    }
    result = subprocess.run(
        [sys.executable, "-c", script, str(output_dir)],
        cwd=temp,
        env=env,
        check=True,
        text=True,
        capture_output=True,
    )
    archive_path = Path(result.stdout.strip())
    if not archive_path.is_file() or archive_path.stat().st_mode & 0o777 != 0o600:
        raise AssertionError("current source did not produce a private archive")
    return archive_path


def _verify_archive_with_old_source(old_source: Path, archive_path: Path, temp: Path) -> None:
    script = """import importlib.util, json, sys
from pathlib import Path
app_path = Path(sys.argv[1]) / 'gui' / 'app.py'
spec = importlib.util.spec_from_file_location('d15_old_gui', app_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
data = module._load_archived_result(sys.argv[2])
assert data['summary']['topic'] == 'D15 synthetic upgrade rollback'
assert data['messages'][0]['content'] == 'Synthetic archive readability marker.'
print(json.dumps({'legacy_reader_opened_current_archive': True}))
"""
    env = {
        "PATH": f"{ROOT / '.venv' / 'bin'}:/usr/bin:/bin",
        "HOME": str(temp / "home"),
        "PYTHONPATH": str(old_source),
        "PYTHON_DOTENV_DISABLED": "1",
    }
    result = subprocess.run(
        [sys.executable, "-c", script, str(old_source), str(archive_path)],
        cwd=temp,
        env=env,
        check=False,
        text=True,
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(f"old GUI could not read the current archive: {result.stderr[-1200:]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-local",
        action="store_true",
        help="Start and stop only bounded, temporary loopback GUI user units.",
    )
    args = parser.parse_args()
    if not args.confirm_local:
        print("No systemd unit started. Pass --confirm-local to run the local lifecycle probe.")
        return 2
    if not STREAMLIT.is_file():
        raise RuntimeError("the project virtualenv Streamlit executable is unavailable")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="agents-debate-d15-systemd-") as temporary:
        temp = Path(temporary)
        os.chmod(temp, 0o700)
        (temp / "port").write_text(str(port), encoding="utf-8")
        old_root = temp / "previous"
        current_root = temp / "current"
        _copy_old_source(old_root)
        _copy_current_source(current_root)
        source_link = temp / "active-source"
        _switch_source(source_link, old_root)
        outputs = temp / "outputs"
        home = temp / "home"
        outputs.mkdir(mode=0o700)
        home.mkdir(mode=0o700)
        launcher = temp / "launch-gui"
        _write_launcher(launcher, source_link, outputs, home, port)

        started_units: list[str] = []
        phases: dict[str, int] = {}
        unit_prefix = f"agents-debate-d15-{os.getpid()}"
        try:
            old_unit = f"{unit_prefix}-old"
            started_units.append(old_unit)
            phases["previous_tag_started_pid"] = _start(old_unit, launcher, temp)
            phases["previous_tag_memory_peak_bytes"] = _unit_memory_peak(old_unit)
            _stop(old_unit, port)
            started_units.remove(old_unit)
            phases["previous_tag_stopped"] = 1

            _switch_source(source_link, current_root)
            current_unit = f"{unit_prefix}-current"
            started_units.append(current_unit)
            phases["current_source_started_pid"] = _start(current_unit, launcher, temp)
            phases["current_source_memory_peak_bytes"] = _unit_memory_peak(current_unit)
            archive_path = _export_current_archive(source_link, outputs, temp)
            phases["current_archive_created"] = 1
            _stop(current_unit, port)
            started_units.remove(current_unit)
            phases["current_source_stopped"] = 1

            _switch_source(source_link, old_root)
            rollback_unit = f"{unit_prefix}-rollback"
            started_units.append(rollback_unit)
            phases["rollback_source_started_pid"] = _start(rollback_unit, launcher, temp)
            phases["rollback_source_memory_peak_bytes"] = _unit_memory_peak(rollback_unit)
            _verify_archive_with_old_source(old_root, archive_path, temp)
            phases["old_source_read_current_archive"] = 1
            _stop(rollback_unit, port)
            started_units.remove(rollback_unit)
            phases["rollback_source_stopped"] = 1
            print(
                json.dumps(
                    {
                        "result": "PASS",
                        "old_tag": OLD_TAG,
                        "phases": phases,
                        "health_http": 200,
                        "archive_mode": "0600",
                        "archive_survived_rollback": True,
                        "all_test_units_stopped": True,
                    },
                    sort_keys=True,
                )
            )
            return 0
        finally:
            for unit in reversed(started_units):
                subprocess.run(
                    ["systemctl", "--user", "stop", f"{unit}.service"],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )


if __name__ == "__main__":
    raise SystemExit(main())
