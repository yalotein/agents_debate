"""Quick Start a New Debate

This is a simplified entry point to quickly start a new debate.
"""

import os
from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel

console = Console()


def build_debate_config(topic="Should we implement universal basic income?", participants=None, max_rounds=3):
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
            "api_key": os.getenv("MINIMAX_API_KEY"),
        }

    return DebateConfig(
        topic=topic,
        description="Monthly unconditional cash payment to all citizens",
        agents=participants or [],
        termination=TerminationConfig(max_rounds=max_rounds),
        **flow_kwargs,
    )


def quick_debate():
    """Quick start a new debate"""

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
            temperature=0.7
        ),
        AgentConfig(
            name="Prof. Economist",
            stance="neutral",
            role="An economist valuing market efficiency, fiscal sustainability, and incentive mechanisms",
            temperature=0.7
        ),
        AgentConfig(
            name="Tech Founder",
            stance="neutral",
            role="A tech company founder focused on innovation, competition, and economic development",
            temperature=0.7
        ),
        AgentConfig(
            name="Union Representative",
            stance="neutral",
            role="A union representative protecting worker rights, concerned with working conditions and income security",
            temperature=0.7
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

    # Create orchestrator (using Provider Agent)
    orchestrator = DebateOrchestrator(
        use_provider_agent=True,  # Participants use Claude Code CLI
        provider_type="claude_code"
    )

    # Create configuration
    config = build_debate_config(topic=TOPIC, participants=PARTICIPANTS, max_rounds=MAX_ROUNDS)

    # Run debate
    orchestrator.setup(config)
    result = orchestrator.run_debate()

    # Display results
    if result.get("success"):
        console.print(f"\n[bold green]✓ Debate completed![/bold green]\n")
    else:
        console.print(f"\n[red]Debate failed: {result.get('error')}[/red]\n")


if __name__ == "__main__":
    try:
        quick_debate()
    except KeyboardInterrupt:
        console.print("\n[yellow]Debate interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback
        traceback.print_exc()
