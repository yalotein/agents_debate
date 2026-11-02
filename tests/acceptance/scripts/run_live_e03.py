#!/usr/bin/env python3
"""Run the real two-agent, five-stage E03 acceptance check.

This uses the authenticated Claude Code CLI for up to ten speeches. No second
LLM/API provider, research tool, memory database, or citation network check is
used. Transcript text is held in memory only and never printed or saved by this
runner. Archives are verified inside a private temporary directory and removed
when the run ends.

Usage: python "tests/acceptance/scripts/run_live_e03.py" --confirm-live
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import tempfile
from pathlib import Path
from typing import Any

AGENTS = ("Access Advocate", "Budget Steward")
EXPECTED_STAGES = ("opening", "rebuttal", "counter", "additional", "closing")
DISALLOWED_TOOLS = ["Bash", "Read", "Write", "Edit", "Task", "WebFetch", "WebSearch", "Skill"]
MODEL_ENV_KEYS = (
    "OPENROUTER_API_KEY",
    "MINIMAX_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "MODERATOR_LLM_PROVIDER",
    "MODERATOR_LLM_MODEL",
    "MODERATOR_LLM_API_KEY",
    "AGENTS_MEMORY_DSN",
    "AGENTS_MEMORY_API_KEY",
)


def summarize_state(state: dict[str, Any]) -> dict[str, Any]:
    """Extract only the structural E03 assertions; never return speech text."""
    from agents_debate.core.state import MessageRole
    from agents_debate.nodes.moderator_node import ModeratorNode

    speeches = []
    for message in state.get("messages", []):
        role = message.get("role")
        role_value = getattr(role, "value", role)
        if role_value == MessageRole.AGENT.value and message.get("agent_name") in AGENTS:
            speeches.append(message)

    rounds = sorted(
        {
            message.get("round_number")
            for message in speeches
            if isinstance(message.get("round_number"), int)
        }
    )
    per_round = {
        number: sum(message.get("round_number") == number for message in speeches)
        for number in rounds
    }
    speaker_counts = {
        name: sum(message.get("agent_name") == name for message in speeches) for name in AGENTS
    }
    return {
        "rounds": rounds,
        "stages": [ModeratorNode.stage_for_round(number, 5).value for number in rounds],
        "per_round": per_round,
        "speaker_counts": speaker_counts,
        "judge_conclusion": any(
            message.get("agent_name") == "Judge" for message in state.get("messages", [])
        ),
        "speech_count": len(speeches),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Authorize a real Claude CLI debate (up to ten model requests).",
    )
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print("No debate started. Pass --confirm-live to authorize live model activity.")
        return 2

    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.orchestrator import DebateOrchestrator

    saved_env = dict(os.environ)
    app: DebateOrchestrator | None = None
    archive_path: Path | None = None
    temp_root: str | None = None
    try:
        for key in MODEL_ENV_KEYS:
            os.environ.pop(key, None)
        os.environ["AGENTS_DEBATE_CITATION_CHECK"] = "0"
        os.environ["PYTHON_DOTENV_DISABLED"] = "1"

        with tempfile.TemporaryDirectory(prefix="agents-debate-e03-") as output_dir:
            temp_root = output_dir
            os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = output_dir
            config = DebateConfig(
                topic="Should public libraries extend weekend opening hours when budgets are limited?",
                description=(
                    "Use concise, reasoned arguments. Do not use web search or claim "
                    "unsupported statistics."
                ),
                agents=[
                    AgentConfig(
                        name=AGENTS[0],
                        stance="support",
                        role=(
                            "Argue that weekend access is an important public service; "
                            "address practical trade-offs."
                        ),
                    ),
                    AgentConfig(
                        name=AGENTS[1],
                        stance="oppose",
                        role=(
                            "Argue that extending hours should not be prioritized without "
                            "sustainable staffing and funding; address alternatives."
                        ),
                    ),
                ],
                termination=TerminationConfig(
                    max_rounds=5,
                    consensus_threshold=1.0,
                    convergence_threshold=1.0,
                    idle_rounds=5,
                    enable_early_termination=False,
                ),
                enable_research=False,
                verbose=False,
                provider_config={"timeout": 180, "disallowed_tools": DISALLOWED_TOOLS},
            )
            app = DebateOrchestrator(
                use_provider_agent=True,
                provider_type="claude_code",
                post_speech_delay=0,
            )
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                app.setup(config)
                result = app.run_debate()

            if not result.get("success"):
                print("debate_success=False; details suppressed")
                return 1

            state = result.get("state") or {}
            summary = summarize_state(state)
            archive_path = Path(result.get("export_path") or "")
            private_archive = archive_path.is_file() and archive_path.resolve().is_relative_to(
                Path(output_dir).resolve()
            )
            passed = (
                summary["rounds"] == [1, 2, 3, 4, 5]
                and summary["stages"] == list(EXPECTED_STAGES)
                and summary["per_round"] == {number: 2 for number in range(1, 6)}
                and summary["speaker_counts"] == {AGENTS[0]: 5, AGENTS[1]: 5}
                and summary["judge_conclusion"]
                and private_archive
            )
            print(
                "debate_success=True",
                f"rounds={summary['rounds']}",
                f"stages={summary['stages']}",
                f"per_round={summary['per_round']}",
                f"speaker_counts={summary['speaker_counts']}",
                f"judge_conclusion={summary['judge_conclusion']}",
                f"private_archive={private_archive}",
                f"assertions_passed={passed}",
            )
            if not passed:
                return 1

        print(
            "temporary_archive_cleanup="
            + str(
                archive_path is not None
                and not archive_path.exists()
                and temp_root is not None
                and not Path(temp_root).exists()
            )
        )
        return 0
    finally:
        if app is not None:
            app.stop_all_providers()
        os.environ.clear()
        os.environ.update(saved_env)


if __name__ == "__main__":
    raise SystemExit(main())
