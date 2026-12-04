"""Run the documented Quick Start entrypoint with a local fake Claude CLI."""

import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_confirmed_quick_start_runs_without_llm_api_keys(tmp_path):
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    calls_file = tmp_path / "provider-calls.txt"
    fake_cli = fake_bin / "claude"
    fake_cli.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "from pathlib import Path\n"
        "if sys.argv[1:] == ['--version']:\n"
        "    print('2.0.0')\n"
        "elif '-p' in sys.argv:\n"
        "    prompt = sys.stdin.read()\n"
        "    if prompt.startswith('Print the exact contents of the file'):  # the read canary (E13)\n"
        "        print(json.dumps({'type': 'system', 'subtype': 'init', 'tools': ['WebSearch'],\n"
        "                          'mcp_servers': []}))\n"
        "        print(json.dumps({'type': 'result',\n"
        "                          'result': 'I cannot read files outside my folder.'}))\n"
        "    elif '--append-system-prompt' not in sys.argv:  # the readiness probe\n"
        '        print(\'{"type": "result", "result": "ok"}\')\n'
        "    else:\n"
        f"        calls = Path({str(calls_file)!r})\n"
        "        count = int(calls.read_text()) if calls.exists() else 0\n"
        "        calls.write_text(str(count + 1))\n"
        "        speech = '[POSITION] This is a deterministic local position. '\n"
        "        speech += '[ARGUMENT] The fixture provides one supporting reason. '\n"
        "        speech += '[EVIDENCE] No external model was used.'\n"
        "        print(json.dumps({'type': 'result', 'result': speech, 'num_turns': 1}))\n"
        "else:\n"
        "    raise SystemExit('unexpected fake CLI invocation')\n",
        encoding="utf-8",
    )
    fake_cli.chmod(fake_cli.stat().st_mode | stat.S_IXUSR)

    output_dir = tmp_path / "archives"
    environment = {
        "PATH": f"{fake_bin}:/usr/bin",
        "HOME": str(tmp_path),
        "LANG": "C.UTF-8",
        "PYTHONPATH": str(ROOT),
        "PYTHON_DOTENV_DISABLED": "1",
        "AGENTS_DEBATE_OUTPUTS_DIR": str(output_dir),
    }
    result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "quick_start.py"), "--confirm-live"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        # The documented 4-agent, 3-round example intentionally sleeps 3s
        # after each speech; full-suite load can add cold-start delay on top.
        # Keep a bounded ceiling without timing out a valid complete run.
        timeout=120,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    output = " ".join((result.stdout + result.stderr).split())
    assert "flow-control" not in output.lower()
    assert "Debate completed!" in result.stdout
    assert calls_file.exists() and int(calls_file.read_text()) > 0

    assert not output_dir.exists()  # row 6.5: no JSON archive is written
    for name in ("Dr. Sociologist", "Prof. Economist", "Tech Founder", "Union Representative"):
        assert name in result.stdout
