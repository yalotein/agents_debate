"""Unit checks for the sanitized E03 live-result collector."""

import importlib.util
from pathlib import Path

from agents_debate.core.state import MessageRole

SCRIPT = Path(__file__).parents[1] / "tests" / "acceptance" / "scripts" / "run_live_e03.py"
SPEC = importlib.util.spec_from_file_location("run_live_e03", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_summarize_state_accepts_enum_and_serialized_agent_roles():
    state = {
        "messages": [
            {
                "role": MessageRole.AGENT if round_number % 2 else "agent",
                "agent_name": name,
                "round_number": round_number,
                "content": "private speech text is never returned by the summary",
            }
            for round_number in range(1, 6)
            for name in ("Access Advocate", "Budget Steward")
        ]
        + [
            {
                "role": "agent",
                "agent_name": "Judge",
                "round_number": 5,
                "content": "conclusion",
            }
        ]
    }

    summary = MODULE.summarize_state(state)

    assert summary["rounds"] == [1, 2, 3, 4, 5]
    assert summary["stages"] == ["opening", "cross_exam", "rebuttal", "rebuttal", "closing"]
    assert summary["per_round"] == {number: 2 for number in range(1, 6)}
    assert summary["speaker_counts"] == {"Access Advocate": 5, "Budget Steward": 5}
    assert summary["judge_conclusion"] is True
    assert summary["speech_count"] == 10
    assert "content" not in summary


def test_live_runner_requires_explicit_confirmation(capsys):
    assert MODULE.main([]) == 2
    assert "No debate started" in capsys.readouterr().out
