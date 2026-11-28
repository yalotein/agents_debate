"""Test Orchestrator + Provider Agent Integration

Test the engine's DebateOrchestrator using ProviderAgent.
"""

import argparse
import sys

from rich.console import Console
from rich.panel import Panel

console = Console()


def run_provider_debate(
    *, confirmed: bool = False, provider_type: str = "claude_code", web_search: bool = True
) -> int:
    """Test orchestrator using Provider Agent"""
    if not confirmed:
        console.print(
            "No debate started. Pass --confirm-live to authorize provider/model activity."
        )
        return 2

    from dotenv import load_dotenv

    load_dotenv()

    from agents_debate.engine import DebateOrchestrator
    from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig
    from agents_debate.providers import create_provider

    print("\n")
    console.print(
        Panel(
            "[bold cyan]🗣️ Orchestrator + Provider Agent Test[/bold cyan]\n\n"
            f"Using existing orchestrator + {provider_type} Provider",
            border_style="cyan",
        )
    )

    # Check the selected CLI provider; a refusal says why (Codex needs the switch and a REFUSED canary: F35)
    provider = create_provider(provider_type)
    ready, reason = provider.readiness()
    if not ready:
        console.print(f"[red]✗ {provider.get_name()} not available[/red]")
        print(reason)
        return 1

    console.print(f"[green]✓ {provider.get_name()} available[/green]")

    # Create agent configuration
    agent_configs = [
        AgentConfig(
            name="Dr. Economist",
            stance="neutral",
            role="A senior economist researching macroeconomics and market mechanisms for 30 years, values efficiency, growth, and free markets, analyzes from cost-benefit perspective",
        ),
        AgentConfig(
            name="Green Activist",
            stance="neutral",
            role="An environmental activist focused on climate change and sustainable development, values ecological protection and intergenerational equity, analyzes from environmental impact",
        ),
        AgentConfig(
            name="Tech Founder",
            stance="neutral",
            role="A tech company founder who founded multiple startups, values innovation, competition, and freedom, analyzes from business viability",
        ),
    ]

    # Create debate configuration
    config = DebateConfig(
        topic="Should we implement a 4-day work week?",
        description="Work 4 days per week, same salary",
        agents=agent_configs,
        provider_config={"web_search": web_search},
        termination=TerminationConfig(max_rounds=2),
    )

    # Create orchestrator, enable Provider Agent
    orchestrator = DebateOrchestrator(provider_type=provider_type)

    console.print("\n[bold cyan]Starting debate:[/bold cyan]\n")

    # Setup and run
    orchestrator.setup(config)
    result = orchestrator.run_debate()

    if result.get("success"):
        console.print("\n[bold green]✓ Debate completed![/bold green]\n")
        console.print("[dim]Summary:[/dim]")
        console.print("[dim]• Using existing LangGraph orchestrator[/dim]")
        console.print(f"[dim]• Agent switched to ProviderAgent ({provider.get_name()})[/dim]")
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
    parser.add_argument(
        "--provider",
        choices=["claude_code", "codex"],
        default="claude_code",
        help=(
            "Debater CLI provider (default: claude_code; codex runs only with AD_ENABLE_CODEX=1 "
            "and where its read canary prints REFUSED, ruling F35)"
        ),
    )
    parser.add_argument(
        "--no-web-search", action="store_true", help="Disable live web research for debater turns"
    )
    args = parser.parse_args(argv)
    if not args.confirm_live:
        console.print("No debate started. Re-run with --confirm-live to authorize live activity.")
        return 2
    return run_provider_debate(
        confirmed=True,
        provider_type=args.provider,
        web_search=not args.no_web_search,
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        console.print("\n[yellow]Test interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback

        traceback.print_exc()
