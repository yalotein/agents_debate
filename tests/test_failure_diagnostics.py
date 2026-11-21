"""A failed run reports itself: error envelopes fail, causes reach the log, the CLI exits non-zero."""

import json
import logging
import stat
import sys
from datetime import datetime

import pytest

from agents_debate import cli
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.utils.diagnostics import log_failure


def test_is_error_result_envelope_is_a_failure_not_a_speech():
    envelope = {
        "type": "result",
        "subtype": "success",
        "is_error": True,
        "result": "Credit balance is too low",
    }
    result = ClaudeCodeProvider(claude_path="claude")._parse_output(
        json.dumps(envelope), datetime.now()
    )

    assert result.success is False
    assert result.result == ""
    assert result.error == "Claude Code CLI reported an error (success)"


def test_failed_cli_stderr_tail_is_logged_only_at_debug(tmp_path, caplog):
    cli_path = tmp_path / "claude"
    cli_path.write_text(
        "#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\n"
        "sys.stderr.write('x' * 5000 + 'STDERR_TAIL_CANARY')\nsys.exit(7)\n"
    )
    cli_path.chmod(cli_path.stat().st_mode | stat.S_IXUSR)
    provider = ClaudeCodeProvider(claude_path=str(cli_path), timeout=10)
    try:
        with caplog.at_level(logging.INFO):
            quiet = provider.call_agent("hello")
        assert "STDERR_TAIL_CANARY" not in caplog.text
        with caplog.at_level(logging.DEBUG, logger="agents_debate.providers"):
            loud = provider.call_agent("hello")
    finally:
        provider.cleanup()

    assert quiet.error == loud.error == "Claude Code CLI exited with status 7"
    tail = next(r.getMessage() for r in caplog.records if "stderr tail" in r.getMessage())
    assert tail.endswith("STDERR_TAIL_CANARY")
    assert len(tail) < 2200  # last 2 KB only


def test_log_failure_records_type_and_frames_but_not_message(caplog, monkeypatch):
    monkeypatch.delenv("DEBATE_DEBUG", raising=False)
    logger = logging.getLogger("agents_debate.test_diagnostics")
    with caplog.at_level(logging.DEBUG, logger=logger.name):
        try:
            raise ValueError("PRIVATE_EXCEPTION_TEXT")
        except ValueError:
            log_failure(logger, "Thing failed", "fixed cause")

    assert "Thing failed; cause: fixed cause; ValueError at test_failure_diagnostics.py:" in (
        caplog.text
    )
    assert "PRIVATE_EXCEPTION_TEXT" not in caplog.text

    monkeypatch.setenv("DEBATE_DEBUG", "1")
    with caplog.at_level(logging.DEBUG, logger=logger.name):
        try:
            raise ValueError("PRIVATE_EXCEPTION_TEXT")
        except ValueError:
            log_failure(logger, "Thing failed")
    assert "PRIVATE_EXCEPTION_TEXT" in caplog.text


@pytest.mark.parametrize(
    ("result", "code"),
    [
        ({"success": True, "status": "completed"}, 0),
        ({"success": False, "status": "aborted"}, 3),
        ({"success": False, "status": "stopped"}, 3),
        ({"success": False, "status": "failed"}, 1),
        ({"success": False, "status": "refused"}, 1),
    ],
)
def test_quick_mode_exit_code_follows_status(monkeypatch, result, code):
    monkeypatch.setattr(sys, "argv", ["agents-debate", "topic"])
    monkeypatch.setattr(cli, "print_banner", lambda: None)
    monkeypatch.setattr(cli, "check_environment", lambda *_: True)
    monkeypatch.setattr(cli, "quick_debate", lambda *_a, **_k: result)

    with pytest.raises(SystemExit) as exited:
        cli.quick_mode()
        raise SystemExit(0)

    assert exited.value.code == code


def test_streaming_call_treats_is_error_envelope_as_a_failure(monkeypatch):
    """Review F10: call_agent_streaming used its own parser without the is_error check."""
    events = [
        {"type": "system", "subtype": "init", "session_id": "s"},
        {"type": "result", "subtype": "success", "is_error": True, "result": "API Error: 529"},
    ]
    provider = ClaudeCodeProvider(claude_path="claude")
    monkeypatch.setattr(
        provider,
        "_run_cli_with_retry",
        lambda *_a: ("\n".join(json.dumps(e) for e in events), None),
    )

    result = provider.call_agent_streaming("speak")

    assert result.success is False
    assert "529" not in result.result


def test_judge_moderator_and_memory_failures_log_their_cause(caplog, monkeypatch):
    from agents_debate.nodes.judge_node import JudgeNode
    from agents_debate.nodes.moderator_node import ModeratorNode
    from agents_debate.utils.memory import MemoryClient

    monkeypatch.delenv("DEBATE_DEBUG", raising=False)

    class Broken:
        def __getattr__(self, _name):
            def fail(*_args, **_kwargs):
                raise RuntimeError("PRIVATE_EXCEPTION_TEXT")

            return fail

    memory = MemoryClient(dsn=None)
    memory.enabled, memory._repo = True, Broken()
    judge = JudgeNode(None, feishu_chat_id="oc_test", feishu_bot_manager=Broken())
    judge.memory_client = Broken()
    moderator = ModeratorNode(None, feishu_chat_id="oc_test", feishu_bot_manager=Broken())

    with caplog.at_level(logging.WARNING, logger="agents_debate"):
        judge._close_memory_investigation("conclusion", decided=True)
        judge._send_to_feishu("conclusion")
        moderator._send_to_feishu("speech")
        memory.record_finding("a claim", "A")

    for what in (
        "Judge memory investigation close failed; RuntimeError at",
        "Judge Feishu send failed; RuntimeError at",
        "Moderator Feishu send failed; RuntimeError at",
        "Failed to start investigation; RuntimeError at",
        "Failed to record finding; RuntimeError at",
    ):
        assert what in caplog.text
    assert "PRIVATE_EXCEPTION_TEXT" not in caplog.text
