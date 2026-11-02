"""Run a live debate that writes to agents_memory (explicit confirmation required).

Usage::

    export AGENTS_MEMORY_DSN=...          # agents_memory am_app DSN
    export PYTHONPATH=/path/to/agents_memory
    python examples/verify_memory_integration.py --confirm-live
"""

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv


def main(argv=None) -> int:
    """Run a costed Claude debate and write findings to the configured DB."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="confirm this command may run Claude and write an investigation to agents_memory",
    )
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print(
            "No debate or database write performed. Re-run with --confirm-live "
            "to authorize the live integration test."
        )
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    if not os.getenv("AGENTS_MEMORY_DSN"):
        print("Set AGENTS_MEMORY_DSN first (see docs/agents_memory_integration.md).")
        return 2

    try:
        from extensions.memory.repo import MemoryRepo  # noqa: F401
    except ImportError:
        try:
            from agents_memory.extensions.memory.repo import MemoryRepo  # noqa: F401
        except ImportError:
            print("agents_memory is not importable; install it or add its checkout to PYTHONPATH.")
            return 2

    from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
    from agents_debate.orchestrator import DebateOrchestrator

    config = DebateConfig(
        topic="Should AI agents share memory across debates?",
        agents=[
            AgentConfig(
                name="Pro-Share",
                stance="support",
                role="An engineer who believes shared memory makes agents more coherent",
            ),
            AgentConfig(
                name="Anti-Share",
                stance="oppose",
                role="A privacy engineer worried about cross-context contamination",
            ),
        ],
        termination=TerminationConfig(max_rounds=1),
    )

    orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")
    try:
        orchestrator.setup(config)
        client = orchestrator.memory_client
        if not (client and client.enabled):
            print(
                "Memory is not enabled; verify the DSN, database reachability, and package setup."
            )
            return 1

        result = orchestrator.run_debate()
        recalled = client.recall_investigation()
        findings = (recalled.get("what_matters_now") or []) + (recalled.get("decided") or [])
        print(f"Debate success: {bool(result.get('success'))}")
        print(f"Recalled finding count: {len(findings)}")
        if result.get("success") and findings:
            print("Live agents_memory integration check passed.")
            return 0
        print("Live integration incomplete; inspect sanitized application logs.")
        return 1
    except Exception as exc:
        print(f"Live integration failed: {type(exc).__name__}")
        return 1
    finally:
        orchestrator.stop_all_providers()
        client = getattr(orchestrator, "memory_client", None)
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
