"""Persona-based Debate Demo

Demonstrates the new persona-driven debate system.
"""

import argparse
import os
import sys

from rich.console import Console
from rich.panel import Panel

console = Console()


def demo_persona_debate(*, confirmed: bool = False) -> int:
    """Demonstrate persona-based debate"""
    if not confirmed:
        console.print(
            "No model call made. Pass --confirm-live to authorize paid OpenRouter activity."
        )
        return 2

    from dotenv import load_dotenv

    load_dotenv()

    from agents_debate.core.persona import (
        PersonaConfig,
        DebateConfigV2,
        AgentType,
    )
    from agents_debate.agents.persona_agent import PersonaAgent
    from agents_debate.agents.human_agent import HumanAgent
    from agents_debate.utils.llm import create_llm_client, AIProvider
    from agents_debate.core.state import create_initial_state_v2

    print("\n")
    console.print(
        Panel(
            "[bold cyan]🗣️ Persona-based Debate Demo[/bold cyan]\n\n"
            "No preset stances, only identity and viewpoints\n"
            "Viewpoints form naturally during conversation",
            border_style="cyan",
        )
    )

    # 1. Create configuration
    console.print("\n[bold]Creating Participants:[/bold]")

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
        # Human participant
        PersonaConfig(
            name="You",
            agent_type=AgentType.HUMAN,
            persona="An ordinary citizen concerned about this topic",
            background="",
            values="Pursues social fairness and individual freedom",
            perspective="Considers from the perspective of ordinary people's lives",
        ),
    ]

    for p in participants:
        marker = "👤" if p.agent_type == AgentType.HUMAN else "🤖"
        console.print(f"  {marker} [cyan]{p.name}[/cyan]: {p.persona}")

    # 3. Create configuration
    config = DebateConfigV2(
        topic="Should we implement a 4-day work week?",
        description="Work 4 days per week, same salary. Do you think this is a good idea?",
        participants=participants,
        max_rounds=2,
    )

    console.print(f"\n[bold]Topic:[/bold] {config.topic}")
    console.print(f"[dim]{config.description}[/dim]")

    # 4. Check environment
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        console.print("\n[yellow]⚠️ OPENROUTER_API_KEY not found[/yellow]")
        console.print("[dim]Please set OPENROUTER_API_KEY in .env file[/dim]\n")
        return 2

    # 5. Create LLM client
    console.print("\n[bold]Initializing...[/bold]")
    llm_client = create_llm_client(
        provider=AIProvider.OPENROUTER, api_key=api_key, model=config.model
    )

    # 6. Create agents
    agents = {}
    for p in participants:
        if p.agent_type == AgentType.HUMAN:
            agent = HumanAgent(name=p.name, persona=p.persona)
        else:
            agent = PersonaAgent(
                name=p.name,
                persona=p.persona,
                background=p.background,
                values=p.values,
                perspective=p.perspective,
                llm_client=llm_client,
            )
        agents[p.name] = agent

    console.print(f"✓ Created {len(agents)} participants")

    # 7. Create initial state
    state = create_initial_state_v2(
        topic=config.topic,
        participants=[p.model_dump() for p in participants],
        config=config.model_dump(),
    )

    console.print("✓ State initialization complete")

    # 8. Simulate one round of statements
    console.print("\n" + "=" * 50)
    console.print("[bold cyan]Starting debate demo (1 round of statements)[/bold cyan]")
    console.print("=" * 50 + "\n")

    for agent_name in state["agent_order"]:
        agent = agents[agent_name]
        marker = "👤" if isinstance(agent, HumanAgent) else "🤖"

        console.print(f"[dim]{marker} {agent_name} preparing to speak...[/dim]")

        # Generate response
        response = agent.generate_response(state)

        # Display response
        console.print(
            Panel(
                response,
                title=f"{marker} {agent_name}",
                border_style="cyan" if isinstance(agent, HumanAgent) else "green",
            )
        )
        console.print()

        # Update state (simplified)
        if agent_name in state["agents"]:
            state["agents"][agent_name]["speaks_count"] += 1

    console.print("[bold green]Demo completed![/bold green]")
    console.print("\n[dim]This is persona-based debate:[/dim]")
    console.print("[dim]• No preset stances, viewpoints form naturally based on identity[/dim]")
    console.print("[dim]• The economist may support or oppose, depending on their analysis[/dim]")
    console.print(
        "[dim]• Each person speaks from their own perspective, not assigned stances[/dim]\n"
    )
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="authorize paid OpenRouter model calls for this persona debate",
    )
    if not parser.parse_args(argv).confirm_live:
        console.print(
            "No model call made. Re-run with --confirm-live to authorize paid OpenRouter activity."
        )
        return 2
    return demo_persona_debate(confirmed=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        console.print("\n[yellow]Demo interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback

        traceback.print_exc()
