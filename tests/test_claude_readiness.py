"""Claude readiness: one sandboxed `claude -p` call must log in, once per process."""

import json
import os
import stat

import pytest

from agents_debate import cli
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider

ACCOUNT_DETAIL = "private-account-detail"


@pytest.fixture
def fake_claude(tmp_path, monkeypatch):
    """A fake claude on PATH: `--version` answers; `-p` logs argv and stdin, then
    prints ``envelope``. Returns the list-of-calls reader."""
    calls = tmp_path / "calls.jsonl"

    def make(envelope: dict, exit_code: int = 0):
        cli_path = tmp_path / "claude"
        cli_path.write_text(
            "#!/usr/bin/env python3\nimport json, sys\n"
            "if sys.argv[1:] == ['--version']:\n    print('2.1.296'); sys.exit(0)\n"
            f"open({str(calls)!r}, 'a').write(json.dumps("
            "{'argv': sys.argv[1:], 'stdin': sys.stdin.read()}) + '\\n')\n"
            f"print({json.dumps(json.dumps(envelope))})\nsys.exit({exit_code})\n"
        )
        cli_path.chmod(cli_path.stat().st_mode | stat.S_IXUSR)
        monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
        return lambda: (
            [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
        )

    return make


def _ready(**kwargs):
    provider = ClaudeCodeProvider(**kwargs)
    try:
        return provider.readiness()
    finally:
        provider.cleanup()


def test_not_logged_in_when_sandboxed_is_not_ready_and_says_what_to_do(fake_claude):
    probes = fake_claude(
        {
            "type": "result",
            "is_error": True,
            "result": f"Not logged in · Please run /login {ACCOUNT_DETAIL}",
        },
        exit_code=1,
    )

    ready, reason = _ready()

    assert ready is False
    assert "not logged in" in reason
    assert "CLAUDE_CODE_OAUTH_TOKEN" in reason and "claude setup-token" in reason
    assert "shell that starts agents_debate" in reason
    assert ACCOUNT_DETAIL not in reason
    (probe,) = probes()
    argv = probe["argv"]
    assert probe["stdin"] == "ok"
    assert argv[argv.index("--setting-sources") + 1] == ""
    assert argv[argv.index("--tools") + 1] == ""
    assert "--strict-mcp-config" in argv
    assert argv[argv.index("--output-format") + 1] == "json"
    assert argv[argv.index("--model") + 1] == "haiku"


def test_other_is_error_is_not_ready(fake_claude):
    fake_claude(
        {"type": "result", "is_error": True, "subtype": "error", "result": "API Error: 529"}
    )

    ready, reason = _ready(model="sonnet")

    assert ready is False
    assert "test call failed" in reason
    assert "529" not in reason


def test_a_failure_is_not_cached(fake_claude):
    probes = fake_claude({"type": "result", "is_error": True, "result": "Not logged in"})

    assert _ready()[0] is False
    assert _ready()[0] is False
    assert len(probes()) == 2


def test_ready_probes_once_per_process_across_check_environment_and_setup(fake_claude):
    """Reviewer F10: a CLI run checks readiness in check_environment, then in setup."""
    probes = fake_claude({"type": "result", "is_error": False, "result": "ok"})

    assert cli.check_environment("claude_code") is True
    assert _ready(model="opus") == (True, "ready")

    assert len(probes()) == 1


def test_reports_existing_non_executable_cli_actionably(tmp_path, monkeypatch):
    cli_path = tmp_path / "claude"
    cli_path.write_text("#!/bin/sh\necho 2.1.296\n")
    cli_path.chmod(0o600)
    monkeypatch.setattr("subprocess.run", lambda *args, **kwargs: pytest.fail("must not run"))

    ready, reason = _ready(claude_path=str(cli_path))

    assert ready is False
    assert "not executable" in reason.lower()


def test_reports_failed_version_probe_as_updateable_cli_failure(tmp_path):
    cli_path = tmp_path / "claude"
    cli_path.write_text("#!/bin/sh\necho unsupported-cli >&2\nexit 2\n")
    cli_path.chmod(cli_path.stat().st_mode | stat.S_IXUSR)

    ready, reason = _ready(claude_path=str(cli_path))

    assert ready is False
    assert "version check failed" in reason.lower()
    assert "update" in reason.lower()
