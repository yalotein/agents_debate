"""Claude Code provider subprocess lifecycle.

These tests run a fake ``claude`` CLI (a bash script) so the provider's
real Popen path is exercised without the real CLI. They pin three
behaviors the GUI's stop button depends on:

- ``stop()`` kills the whole process group, including children the CLI
  spawned (otherwise ``communicate()`` blocks on orphans holding stdout).
- the timeout actually fires instead of hanging forever.
- ``call_agent_streaming`` supports ``stop()`` too — it used
  ``subprocess.run``, which cannot be interrupted.
"""

import json
import os
import stat
import threading
import time
from datetime import datetime

import pytest

from agents_debate.providers.claude_code_provider import ClaudeCodeProvider

# Spawns a child that inherits stdout, publishes the child's PID via
# $FAKE_MARKER, then both parent and child sleep. Killing only the parent
# leaves the child holding the stdout pipe — exactly the orphan case.
SPAWNER_SCRIPT = """#!/usr/bin/env bash
sleep 60 &
echo $! > "$FAKE_MARKER"
sleep 60
"""

SLEEPER_SCRIPT = """#!/usr/bin/env bash
sleep 60
"""


@pytest.fixture
def fake_claude(tmp_path, monkeypatch):
    """Put a fake claude CLI on PATH; returns (path, marker_path)."""

    def make(script: str) -> tuple:
        marker = tmp_path / "marker"
        cli = tmp_path / "claude"
        cli.write_text(script)
        cli.chmod(cli.stat().st_mode | stat.S_IXUSR)
        monkeypatch.setenv("FAKE_MARKER", str(marker))
        monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
        return str(cli), marker

    return make


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


class TestStopKillsProcessTree:
    def test_stop_kills_the_child_too(self, fake_claude):
        """A child holding the stdout pipe must die with the parent."""
        _, marker = fake_claude(SPAWNER_SCRIPT)
        provider = ClaudeCodeProvider(claude_path="claude", timeout=30)

        outcome = {}

        def run_debate():
            outcome["result"] = provider.call_agent("say something")

        thread = threading.Thread(target=run_debate)
        thread.start()
        try:
            for _ in range(100):  # wait for the spawner to publish the child PID
                if marker.exists():
                    break
                time.sleep(0.05)
            assert marker.exists(), "fake CLI never started"
            child_pid = int(marker.read_text().strip())
            assert pid_alive(child_pid)

            provider.stop()
            thread.join(timeout=5)
            assert not thread.is_alive(), "call_agent did not return after stop()"
        finally:
            provider.stop()
            thread.join(timeout=5)

        for _ in range(20):  # killpg delivery is near-instant but not synchronous
            if not pid_alive(child_pid):
                break
            time.sleep(0.05)
        assert not pid_alive(child_pid), "orphan child survived stop()"
        assert outcome["result"].success is False


class TestTimeoutFires:
    def test_call_agent_times_out(self, fake_claude):
        fake_claude(SLEEPER_SCRIPT)
        provider = ClaudeCodeProvider(claude_path="claude", timeout=1)
        result = provider.call_agent("say something")
        assert result.success is False
        assert "timeout" in result.error.lower()

    def test_streaming_times_out(self, fake_claude):
        fake_claude(SLEEPER_SCRIPT)
        provider = ClaudeCodeProvider(claude_path="claude", timeout=1)
        result = provider.call_agent_streaming("say something")
        assert result.success is False
        assert "timeout" in result.error.lower()


class TestStreamingStop:
    def test_streaming_can_be_stopped(self, fake_claude):
        """call_agent_streaming used subprocess.run: stop() was a no-op."""
        _, marker = fake_claude(SPAWNER_SCRIPT)
        provider = ClaudeCodeProvider(claude_path="claude", timeout=30)

        outcome = {}

        def run_debate():
            outcome["result"] = provider.call_agent_streaming("say something")

        thread = threading.Thread(target=run_debate)
        thread.start()
        try:
            for _ in range(100):
                if marker.exists():
                    break
                time.sleep(0.05)
            assert marker.exists(), "fake CLI never started"
            child_pid = int(marker.read_text().strip())

            provider.stop()
            thread.join(timeout=5)
            assert not thread.is_alive(), "streaming call did not return after stop()"
        finally:
            provider.stop()
            thread.join(timeout=5)

        for _ in range(20):
            if not pid_alive(child_pid):
                break
            time.sleep(0.05)
        assert not pid_alive(child_pid), "orphan child survived stop()"
        assert outcome["result"].success is False


class TestStreamJsonParsing:
    def test_parse_streaming_output(self):
        provider = ClaudeCodeProvider()
        events = [
            {"type": "system", "subtype": "init", "session_id": "sess-1"},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "hi"}]}},
            {
                "type": "result",
                "result": "final answer",
                "num_turns": 2,
                "duration_ms": 1500,
                "total_cost_usd": 0.25,
            },
        ]
        output = "\n".join(json.dumps(e) for e in events)
        parsed = provider._parse_streaming_output(output, start_time=datetime.now())
        assert parsed.success is True
        assert parsed.result == "final answer"
        assert parsed.session_id == "sess-1"
        assert parsed.num_turns == 2
        assert parsed.duration_ms == 1500
        assert parsed.cost_usd == 0.25
        assert len(parsed.trajectory) == 3

    def test_parse_skips_non_json_lines(self):
        provider = ClaudeCodeProvider()
        output = "warning noise\n" + json.dumps({"type": "result", "result": "ok"})
        parsed = provider._parse_streaming_output(output, start_time=datetime.now())
        assert parsed.success is True
        assert parsed.result == "ok"
        assert len(parsed.trajectory) == 1


class TestSandboxDefaults:
    def test_default_deny_blocks_file_egress_and_skill_tools(self):
        """Bash/Write/Edit/Task plus Read/WebFetch/Skill are denied by
        default: debate text is untrusted, and these tools turn it into
        file disclosure or network egress (review H-06)."""
        denied = ClaudeCodeProvider.DEFAULT_DISALLOWED_TOOLS
        for tool in ("Bash", "Write", "Edit", "Task", "Read", "WebFetch", "Skill"):
            assert tool in denied, f"{tool} must be denied by default"
        assert "WebSearch" not in denied, "mediated search stays available"
