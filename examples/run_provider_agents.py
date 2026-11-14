"""Test Provider Agent + LangGraph Orchestration

Test multiple Provider Agents collaborating in LangGraph.
"""

from rich.console import Console
from rich.panel import Panel
import argparse
import sys

console = Console()


def run_provider_agents(*, confirmed: bool = False, provider_type: str = "claude_code") -> int:
    """Test Provider Agent system"""
    if not confirmed:
        console.print(
            "No provider sessions started. Pass --confirm-live to authorize model activity."
        )
        return 2
    from dotenv import load_dotenv

    load_dotenv()

    from agents_debate.agents.provider_agent import create_provider_agent
    from agents_debate.core.persona import AgentType, DebateConfigV2, PersonaConfig
    from agents_debate.providers import create_provider
    from agents_debate.core.state import create_initial_state_v2

    print("\n")
    console.print(
        Panel(
            "[bold cyan]🗣️ Provider Agent + LangGraph Test[/bold cyan]\n\n"
            f"Using {provider_type} CLI as Provider Agent",
            border_style="cyan",
        )
    )

    # Check selected CLI
    provider = create_provider(provider_type)
    if not provider.is_available():
        console.print(f"[red]✗ {provider.get_name()} not available[/red]")
        return 1

    console.print(f"[green]✓ {provider.get_name()} available[/green]")

    # Create participant configuration
    participants = [
        PersonaConfig(
            name="Dr. Economist",
            agent_type=AgentType.AI,
            persona="A senior economist",
            background="Researching macroeconomics and market mechanisms for 30 years",
            values="Values efficiency, growth, and free markets",
            perspective="Analyzes problems from cost-benefit and incentive mechanisms",
        ),
        PersonaConfig(
            name="Green Activist",
            agent_type=AgentType.AI,
            persona="An environmental activist",
            background="Long-term focus on climate change and sustainable development",
            values="Values ecological protection and intergenerational equity",
            perspective="Analyzes from environmental impact and long-term consequences",
        ),
        PersonaConfig(
            name="Tech Founder",
            agent_type=AgentType.AI,
            persona="A tech company founder",
            background="Founded multiple startups, familiar with business operations",
            values="Values innovation, competition, and freedom",
            perspective="Analyzes from business viability and economic impact",
        ),
    ]

    console.print(f"\n[bold]Creating {len(participants)} Provider Agents:[/bold]")

    # Create Agents
    agents = {}
    for p in participants:
        agent = create_provider_agent(
            name=p.name,
            persona=p.persona,
            background=p.background,
            values=p.values,
            perspective=p.perspective,
            provider_type=provider_type,
        )
        agents[p.name] = agent
        console.print(f"  🤖 {p.name}: {p.persona}")

    # Create state
    config = DebateConfigV2(
        topic="Should we implement a 4-day work week?",
        description="Work 4 days per week, same salary",
        participants=participants,
        max_rounds=1,
    )

    state = create_initial_state_v2(
        topic=config.topic,
        participants=[p.model_dump() for p in participants],
        config=config.model_dump(),
    )

    console.print(f"\n[bold]Topic:[/bold] {config.topic}")
    console.print(f"[dim]{config.description}[/dim]")

    # Simulate one round of statements (manual orchestration, not using LangGraph)
    console.print("\n[bold cyan]Starting debate demo:[/bold cyan]\n")

    for agent_name in state["agent_order"]:
        agent = agents[agent_name]

        console.print(f"[dim]→ {agent_name} preparing to speak...[/dim]")

        # Generate response
        response = agent.generate_response(state)

        # Display response
        console.print(Panel(response, title=f"🤖 {agent_name}", border_style="green"))
        console.print()

        # Update state
        if agent_name in state["agents"]:
            state["agents"][agent_name]["speaks_count"] += 1

    console.print("[bold green]✓ Demo completed![/bold green]\n")
    console.print("[dim]Summary:[/dim]")
    console.print(f"[dim]• Each Agent uses {provider.get_name()}[/dim]")
    console.print("[dim]• Each persona remains consistent, viewpoints form naturally[/dim]")
    console.print("[dim]• Next step: Integrate into LangGraph automatic orchestration[/dim]\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize provider/model activity"
    )
    parser.add_argument("--provider", choices=["claude_code", "codex"], default="claude_code")
    args = parser.parse_args(argv)
    if not args.confirm_live:
        console.print(
            "No provider sessions started. Re-run with --confirm-live to authorize live activity."
        )
        return 2
    return run_provider_agents(confirmed=True, provider_type=args.provider)


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        console.print("\n[yellow]Test interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback

        traceback.print_exc()
