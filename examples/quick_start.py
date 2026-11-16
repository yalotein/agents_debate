"""Quick Start a New Debate

This is a simplified entry point to quickly start a new debate.
"""

import argparse
import os
import sys

from dotenv import load_dotenv

from rich.console import Console

console = Console()


def build_debate_config(
    topic="Should we implement universal basic income?",
    participants=None,
    max_rounds=3,
    provider_config=None,
):
    """Build the debate config, honoring MODERATOR_LLM_* for flow control.

    With MODERATOR_LLM_PROVIDER set, no provider/api_key is pinned and the
    orchestrator reads the MODERATOR_LLM_* variables itself (so this script
    runs without a MINIMAX key). Without them, the legacy MINIMAX default
    applies — kept for existing .env setups.
    """
    from agents_debate.core.config import AIProvider, DebateConfig, TerminationConfig

    flow_kwargs = {}
    if not os.getenv("MODERATOR_LLM_PROVIDER", "").strip():
        flow_kwargs = {
            "ai_provider": AIProvider.MINIMAX,
        }

    return DebateConfig(
        topic=topic,
        description="Monthly unconditional cash payment to all citizens",
        agents=participants or [],
        termination=TerminationConfig(max_rounds=max_rounds),
        provider_config=provider_config or {},
        **flow_kwargs,
    )


def quick_debate(
    *, confirmed: bool = False, provider_type: str = "claude_code", web_search: bool = True
) -> int:
    """Quick start a new debate"""

    if not confirmed:
        console.print(
            "No debate started. Pass --confirm-live to authorize model/provider activity."
        )
        return 2

    # Loading a repository-local .env is an entry-point concern.  Keeping it
    # out of module import makes build_debate_config() deterministic for API
    # users and prevents an imported example from mutating the caller's
    # process environment.
    load_dotenv()

    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.core.config import AgentConfig

    # ==================== Configure Your Debate ====================

    # 1. Set the topic
    TOPIC = "Should we implement universal basic income?"

    # 2. Set participants (modify according to your needs)
    PARTICIPANTS = [
        AgentConfig(
            name="Dr. Sociologist",
            stance="neutral",
            role="A sociologist researching social inequality and welfare systems, concerned with social justice and vulnerable group rights",
            temperature=0.7,
        ),
        AgentConfig(
            name="Prof. Economist",
            stance="neutral",
            role="An economist valuing market efficiency, fiscal sustainability, and incentive mechanisms",
            temperature=0.7,
        ),
        AgentConfig(
            name="Tech Founder",
            stance="neutral",
            role="A tech company founder focused on innovation, competition, and economic development",
            temperature=0.7,
        ),
        AgentConfig(
            name="Union Representative",
            stance="neutral",
            role="A union representative protecting worker rights, concerned with working conditions and income security",
            temperature=0.7,
        ),
    ]

    # 3. Set debate parameters
    MAX_ROUNDS = 3  # Maximum rounds

    # ==================== Create and Run Debate ====================

    console.print(f"\n{'='*60}")
    console.print(f"[bold cyan]🗣️  Starting Debate: {TOPIC}[/bold cyan]")
    console.print(f"{'='*60}\n")

    console.print(f"[dim]Participants: {', '.join([p.name for p in PARTICIPANTS])}[/dim]")
    console.print(f"[dim]Max rounds: {MAX_ROUNDS}[/dim]\n")

    # Create orchestrator (using the selected CLI-backed Provider Agent)
    orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type=provider_type)

    # Create configuration
    config = build_debate_config(
        topic=TOPIC,
        participants=PARTICIPANTS,
        max_rounds=MAX_ROUNDS,
        provider_config={"web_search": web_search},
    )

    # Run debate
    try:
        orchestrator.setup(config)
    except RuntimeError as exc:
        console.print("[red]Provider preflight failed; no debate was started.[/red]")
        console.print(f"[dim]{exc}[/dim]")
        return 1
    result = orchestrator.run_debate()

    # Display results
    if result.get("success"):
        console.print("\n[bold green]✓ Debate completed![/bold green]\n")
    else:
        console.print(f"\n[red]Debate failed: {result.get('error')}[/red]\n")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize live provider/model activity"
    )
    parser.add_argument(
        "--provider",
        choices=["claude_code", "codex"],
        default="claude_code",
        help="Debater CLI provider (default: claude_code)",
    )
    parser.add_argument(
        "--no-web-search", action="store_true", help="Disable live web research for debater turns"
    )
    args = parser.parse_args(argv)
    if not args.confirm_live:
        console.print("No debate started. Re-run with --confirm-live to authorize live activity.")
        return 2
    return quick_debate(
        confirmed=True,
        provider_type=args.provider,
        web_search=not args.no_web_search,
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        console.print("\n[yellow]Debate interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback

        traceback.print_exc()
