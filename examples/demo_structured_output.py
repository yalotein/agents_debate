"""Run a real structured-output debate (requires a MiniMax API key)."""

import os
import sys
import argparse
from pathlib import Path

from dotenv import load_dotenv


def main(argv: list[str] | None = None) -> int:
    """Build and run the example only when explicitly executed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true", help="Authorize model API calls")
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        print("No model call made. Re-run with --confirm-live to authorize API costs.")
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    if not os.getenv("MINIMAX_API_KEY"):
        print("MINIMAX_API_KEY is required for this live model-costing example.")
        return 2

    # Support running this file directly from a source checkout.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from agents_debate.agents.structured_agent import StructuredDebateAgent
    from agents_debate.core.config import (
        AIProvider,
        AgentConfig,
        DebateConfig,
        TerminationConfig,
    )
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.utils.llm import AIProvider as LLMProvider
    from agents_debate.utils.llm import create_llm_client
    from agents_debate.utils.research import create_research_storage

    llm_client = create_llm_client(provider=LLMProvider.MINIMAX)
    research_storage = create_research_storage()
    agents = [
        StructuredDebateAgent(
            name="Tech Expert",
            stance="support",
            role="Technology optimist who believes in rapid AI development",
            llm_client=llm_client,
            research_storage=research_storage,
            structured_format="yaml",
            parse_output=True,
        ),
        StructuredDebateAgent(
            name="Conservative Expert",
            stance="oppose",
            role="Cautiously views AI development, focuses on risks and limitations",
            llm_client=llm_client,
            research_storage=research_storage,
            structured_format="yaml",
            parse_output=True,
        ),
        StructuredDebateAgent(
            name="Neutral Analyst",
            stance="neutral",
            role="Objective analysis, weighing pros and cons",
            llm_client=llm_client,
            research_storage=research_storage,
            structured_format="yaml",
            parse_output=True,
        ),
    ]

    config = DebateConfig(
        topic="AI will surpass human intelligence within 10 years",
        agents=[AgentConfig(name=a.name, stance=a.stance, role=a.role) for a in agents],
        termination=TerminationConfig(max_rounds=2),
        shuffle_speakers=True,
        ai_provider=AIProvider.MINIMAX,
        enable_research=True,
    )
    orchestrator = DebateOrchestrator()
    orchestrator.setup(config, prebuilt_agents={agent.name: agent for agent in agents})

    print("\n" + "=" * 60)
    print("🎯 Structured Debate Test")
    print("=" * 60 + "\n")
    result = orchestrator.run_debate()

    print("\n" + "=" * 60)
    print("📊 Test Complete")
    print("=" * 60)
    print(f"\nSuccess: {result.get('success')}")
    if result.get("export_path"):
        print(f"Exported to: {result['export_path']}")
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
