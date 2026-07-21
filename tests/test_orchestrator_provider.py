"""Test Orchestrator + Provider Agent Integration

Test the existing orchestrator.py using ProviderAgent.
"""

import os
from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel

console = Console()


def test_orchestrator_with_provider():
    """Test orchestrator using Provider Agent"""

    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.core.config import (
        DebateConfig, AgentConfig, TerminationConfig, AIProvider
    )
    from agents_debate.providers import ClaudeCodeProvider

    print("\n")
    console.print(Panel(
        "[bold cyan]🗣️ Orchestrator + Provider Agent Test[/bold cyan]\n\n"
        "Using existing orchestrator + Claude Code Provider",
        border_style="cyan"
    ))

    # Check Claude CLI
    provider = ClaudeCodeProvider()
    if not provider.is_available():
        console.print("[red]✗ Claude CLI not available[/red]")
        return

    console.print("[green]✓ Claude CLI available[/green]")

    # Check API Key (for auxiliary nodes)
    api_key = os.getenv("MINIMAX_API_KEY") or os.getenv("OPENROUTER_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        console.print("[yellow]⚠ API Key not found, auxiliary features may be limited[/yellow]")
        console.print("[dim]Hint: Set MINIMAX_API_KEY, OPENROUTER_API_KEY or ANTHROPIC_API_KEY environment variable[/dim]\n")

    # Create agent configuration
    agent_configs = [
        AgentConfig(
            name="Dr. Economist",
            stance="neutral",
            role="A senior economist researching macroeconomics and market mechanisms for 30 years, values efficiency, growth, and free markets, analyzes from cost-benefit perspective",
            temperature=0.7
        ),
        AgentConfig(
            name="Green Activist",
            stance="neutral",
            role="An environmental activist focused on climate change and sustainable development, values ecological protection and intergenerational equity, analyzes from environmental impact",
            temperature=0.7
        ),
        AgentConfig(
            name="Tech Founder",
            stance="neutral",
            role="A tech company founder who founded multiple startups, values innovation, competition, and freedom, analyzes from business viability",
            temperature=0.7
        ),
    ]

    # Select available AI Provider
    if os.getenv("MINIMAX_API_KEY"):
        ai_provider = AIProvider.MINIMAX
    elif os.getenv("ANTHROPIC_API_KEY"):
        ai_provider = AIProvider.ANTHROPIC
    else:
        ai_provider = AIProvider.OPENROUTER

    # Create debate configuration
    config = DebateConfig(
        topic="Should we implement a 4-day work week?",
        description="Work 4 days per week, same salary",
        agents=agent_configs,
        ai_provider=ai_provider,
        api_key=api_key,  # Pass for auxiliary nodes
        termination=TerminationConfig(max_rounds=2)
    )

    # Create orchestrator, enable Provider Agent
    orchestrator = DebateOrchestrator(
        use_provider_agent=True,
        provider_type="claude_code"
    )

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


if __name__ == "__main__":
    try:
        test_orchestrator_with_provider()
    except KeyboardInterrupt:
        console.print("\n[yellow]Test interrupted[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        import traceback
        traceback.print_exc()
