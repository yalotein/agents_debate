"""Live acceptance probes must be inert until an operator confirms them."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROBE_ROOT = ROOT / "tests" / "acceptance" / "scripts"


@pytest.mark.parametrize(
    ("script", "confirmation"),
    (
        ("d08_codex_http_failure_probe.py", "--confirm-local"),
        ("d08_codex_local_http_status_probe.py", "--confirm-local"),
        ("p05_codex_prompt_boundary_probe.py", "--confirm-live"),
        ("claude_debater_read_canary.py", "--confirm-live"),
        ("run_live_e03.py", "--confirm-live"),
        ("w06_codex_apptest_probe.py", "--confirm-live"),
        ("w15_codex_concurrent_browser_probe.py", "--confirm-live"),
        ("w18_codex_slow_provider_probe.py", "--confirm-live"),
    ),
)
def test_real_provider_probes_exit_before_external_work_without_confirmation(
    script: str, confirmation: str
):
    result = subprocess.run(
        [sys.executable, str(PROBE_ROOT / script)],
        cwd=ROOT,
        check=False,
        text=True,
        capture_output=True,
        timeout=20,
    )

    assert result.returncode == 2
    assert confirmation in result.stdout


def test_read_canary_fails_on_a_loose_tool_list_even_when_the_model_declines(monkeypatch):
    """Review F7: a polite refusal must not pass while Read was available."""
    import importlib.util

    from agents_debate.providers.base import AgentResult

    spec = importlib.util.spec_from_file_location(
        "read_canary", PROBE_ROOT / "claude_debater_read_canary.py"
    )
    canary = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(canary)

    from agents_debate.runner import canary as check  # the script runs the runner's canary

    class LooseProvider(check.ClaudeCodeProvider):
        def call_agent_streaming(self, *_a, **_k):
            init = {"type": "system", "subtype": "init", "tools": ["Read", "WebSearch"]}
            return AgentResult(
                success=True, result="I can't access local files.", trajectory=[init], metadata={}
            )

    monkeypatch.setattr(check, "ClaudeCodeProvider", LooseProvider)

    assert canary.main(["--confirm-live"]) == 1
