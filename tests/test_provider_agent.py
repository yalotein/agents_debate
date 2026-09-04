"""Test Provider Agent + LangGraph Orchestration

Test multiple Provider Agents collaborating in LangGraph.
"""

import os
from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel

console = Console()


def test_provider_agents():
    """Test Provider Agent system"""

    from agents_debate.agents.provider_agent import create_provider_agent
    from agents_debate.core.persona import AgentType, DebateConfigV2, PersonaConfig
    from agents_debate.providers import ClaudeCodeProvider
    from agents_debate.core.state import create_initial_state_v2

    print("\n")
    console.print(Panel(
        "[bold cyan]🗣️ Provider Agent + LangGraph Test[/bold cyan]\n\n"
        "Using Claude Code as Provider Agent",
        border_style="cyan"
    ))

    # Check Claude CLI
    provider = ClaudeCodeProvider()
    if not provider.is_available():
        console.print("[red]✗ Claude CLI not available[/red]")
        return

    console.print("[green]✓ Claude CLI available[/green]")

    # Create participant configuration
    participants = [
        PersonaConfig(
            name="Dr. Economist",
            agent_type=AgentType.AI,
            persona="A senior economist",
            background="Researching macroeconomics and market mechanisms for 30 years",
            values="Values efficiency, growth, and free markets",
            perspective="Analyzes problems from cost-benefit and incentive mechanisms"
        ),
        PersonaConfig(
            name="Green Activist",
            agent_type=AgentType.AI,
            persona="An environmental activist",
            background="Long-term focus on climate change and sustainable development",
            values="Values ecological protection and intergenerational equity",
            perspective="Analyzes from environmental impact and long-term consequences"
        ),
        PersonaConfig(
            name="Tech Founder",
            agent_type=AgentType.AI,
            persona="A tech company founder",
            background="Founded multiple startups, familiar with business operations",
            values="Values innovation, competition, and freedom",
            perspective="Analyzes from business viability and economic impact"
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
            provider_type="claude_code"
        )
        agents[p.name] = agent
        console.print(f"  🤖 {p.name}: {p.persona}")

    # Create state
    config = DebateConfigV2(
        topic="Should we implement a 4-day work week?",
        description="Work 4 days per week, same salary",
        participants=participants,
        max_rounds=1
    )

    state = create_initial_state_v2(
        topic=config.topic,
        participants=[p.model_dump() for p in participants],
        config=config.model_dump()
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
        console.print(Panel(
            response,
            title=f"🤖 {agent_name}",
            border_style="green"
        ))
        console.print()

        # Update state
        if agent_name in state["agents"]:
            state["agents"][agent_name]["speaks_count"] += 1

    console.print("[bold green]✓ Demo completed![/bold green]\n")
    console.print("[dim]Summary:[/dim]")
    console.print("[dim]• Each Agent uses Claude Code Provider[/dim]")
    console.print("[dim]• Each persona remains consistent, viewpoints form naturally[/dim]")
    console.print("[dim]• Can easily switch to Codex Provider (to be implemented)[/dim]")
    console.print("[dim]• Next step: Integrate into LangGraph automatic orchestration[/dim]\n")


if __name__ == "__main__":
    try:
        test_provider_agents()
    except KeyboardInterrupt:
        console.print("\n[yellow]Test interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback
        traceback.print_exc()
