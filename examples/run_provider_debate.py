"""Test Orchestrator + Provider Agent Integration

Test the existing orchestrator.py using ProviderAgent.
"""

import os
import argparse
import sys

from rich.console import Console
from rich.panel import Panel

console = Console()


def select_auxiliary_provider():
    """Return a provider and its matching key for optional flow-control calls."""
    from agents_debate.core.config import AIProvider

    for variable, provider in (
        ("MINIMAX_API_KEY", AIProvider.MINIMAX),
        ("ANTHROPIC_API_KEY", AIProvider.ANTHROPIC),
        ("OPENAI_API_KEY", AIProvider.OPENAI),
        ("OPENROUTER_API_KEY", AIProvider.OPENROUTER),
    ):
        key = os.getenv(variable)
        if key:
            return provider, key
    return AIProvider.OPENROUTER, None


def run_provider_debate(*, confirmed: bool = False) -> int:
    """Test orchestrator using Provider Agent"""
    if not confirmed:
        console.print(
            "No debate started. Pass --confirm-live to authorize provider/model activity."
        )
        return 2

    from dotenv import load_dotenv

    load_dotenv()

    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig
    from agents_debate.providers import ClaudeCodeProvider

    print("\n")
    console.print(
        Panel(
            "[bold cyan]🗣️ Orchestrator + Provider Agent Test[/bold cyan]\n\n"
            "Using existing orchestrator + Claude Code Provider",
            border_style="cyan",
        )
    )

    # Check Claude CLI
    provider = ClaudeCodeProvider()
    if not provider.is_available():
        console.print("[red]✗ Claude CLI not available[/red]")
        return 1

    console.print("[green]✓ Claude CLI available[/green]")

    # Check API Key (for auxiliary nodes)
    ai_provider, api_key = select_auxiliary_provider()
    if not api_key:
        console.print("[yellow]⚠ API Key not found, auxiliary features may be limited[/yellow]")
        console.print(
            "[dim]Hint: Set one of MINIMAX_API_KEY, ANTHROPIC_API_KEY, OPENAI_API_KEY, "
            "or OPENROUTER_API_KEY[/dim]\n"
        )

    # Create agent configuration
    agent_configs = [
        AgentConfig(
            name="Dr. Economist",
            stance="neutral",
            role="A senior economist researching macroeconomics and market mechanisms for 30 years, values efficiency, growth, and free markets, analyzes from cost-benefit perspective",
            temperature=0.7,
        ),
        AgentConfig(
            name="Green Activist",
            stance="neutral",
            role="An environmental activist focused on climate change and sustainable development, values ecological protection and intergenerational equity, analyzes from environmental impact",
            temperature=0.7,
        ),
        AgentConfig(
            name="Tech Founder",
            stance="neutral",
            role="A tech company founder who founded multiple startups, values innovation, competition, and freedom, analyzes from business viability",
            temperature=0.7,
        ),
    ]

    # Create debate configuration
    config = DebateConfig(
        topic="Should we implement a 4-day work week?",
        description="Work 4 days per week, same salary",
        agents=agent_configs,
        ai_provider=ai_provider,
        api_key=api_key,  # Pass for auxiliary nodes
        termination=TerminationConfig(max_rounds=2),
    )

    # Create orchestrator, enable Provider Agent
    orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")

    console.print("\n[bold cyan]Starting debate:[/bold cyan]\n")

    # Setup and run
    orchestrator.setup(config)
    result = orchestrator.run_debate()

    if result.get("success"):
        console.print("\n[bold green]✓ Debate completed![/bold green]\n")
        console.print("[dim]Summary:[/dim]")
        console.print("[dim]• Using existing LangGraph orchestrator[/dim]")
        console.print("[dim]• Agent switched to ProviderAgent (Claude Code CLI)[/dim]")
        console.print("[dim]• Fully compatible, no need to rewrite orchestrator[/dim]\n")
    else:
        console.print(f"\n[red]Debate failed: {result.get('error')}[/red]\n")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize provider/model activity"
    )
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        console.print("No debate started. Re-run with --confirm-live to authorize live activity.")
        return 2
    return run_provider_debate(confirmed=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        console.print("\n[yellow]Test interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback

        traceback.print_exc()
