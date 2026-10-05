"""Command Line Interface"""

import logging
import os
import shutil
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    TerminationConfig,
)
from agents_debate.orchestrator import DebateOrchestrator, quick_debate
from agents_debate.utils.display import (
    print_error,
    print_info,
    print_success,
    print_warning,
)

# Load environment variables. Importing this module should not have side
# effects, but the CLI is the process entry point, so reading .env here keeps
# every command path consistent.
load_dotenv()

logger = logging.getLogger(__name__)

console = Console()


def configure_logging() -> None:
    """Entry-point logging setup: INFO, or DEBUG with DEBATE_DEBUG=1.

    Verbose/PII-bearing output (raw message dumps, full payloads) lives at
    DEBUG in the library modules; only this entry point turns it on.
    """
    logging.basicConfig(level=logging.DEBUG if os.getenv("DEBATE_DEBUG") == "1" else logging.INFO)


def print_banner():
    """Print banner"""
    banner = """
╔════════════════════════════════════════════════════════════╗
║                                                              ║
║        🗣️  agents_debate - Multi-Agent Debate Platform     ║
║                                                              ║
║        Multi-Agent Discussion & Decision System             ║
║        Based on LangGraph                                    ║
║                                                              ║
╚════════════════════════════════════════════════════════════╝
    """
    console.print(banner)


def check_environment() -> bool:
    """Check that a debater backend is available.

    Debaters are agent CLI sessions, not LLM API calls, so the requirement is
    the `claude` binary. This used to demand OPENROUTER_API_KEY and refuse to
    start on a deployment that intentionally has no LLM keys at all.
    """
    if shutil.which("claude") is None:
        print_error("Claude Code CLI not found on PATH")
        console.print("  [red]✗[/red] `claude` is required: debaters are Claude Code sessions")
        console.print()
        console.print(
            "[dim]Install it from https://claude.ai/code, then run `claude --version`[/dim]"
        )
        return False

    # The flow-control LLM (early-stop judgment and the final summary) is
    # optional; without it the moderator and judge fall back to heuristics.
    if not os.getenv("MODERATOR_LLM_PROVIDER") and not any(
        os.getenv(f"{name}_API_KEY") for name in ("OPENROUTER", "ANTHROPIC", "OPENAI", "MINIMAX")
    ):
        print_warning("No flow-control LLM configured; using heuristic termination and summary")

    return True


def interactive_mode():
    """Interactive mode"""
    print_banner()

    if not check_environment():
        console.print("\n[yellow]Install the Claude Code CLI, then run this again.[/yellow]\n")
        return

    # Input topic
    console.print("[bold cyan]Please enter debate topic:[/bold cyan]")
    topic = console.input("> ").strip()

    if not topic:
        print_error("Topic cannot be empty")
        return

    console.print()

    # Input agents
    console.print(
        "[bold cyan]Please enter participating agents (format: name,stance,role,is_human):[/bold cyan]"
    )
    console.print("[dim]Example: Alice,support,Supporting Expert,human[/dim]")
    console.print("[dim]         Bob,oppose,Opposing Expert,ai[/dim]")
    console.print("[dim]         (enter empty line to finish)[/dim]")

    agents = []
    while True:
        agent_input = console.input("> ").strip()
        if not agent_input:
            break

        parts = [p.strip() for p in agent_input.split(",")]
        if len(parts) < 2:
            print_warning("Incorrect format, please use: name,stance,role,is_human")
            continue

        name = parts[0]
        stance = parts[1]
        role = parts[2] if len(parts) > 2 else "Participant"
        is_human_str = parts[3] if len(parts) > 3 else "ai"

        # Check stance
        if stance not in ["support", "oppose", "neutral"]:
            print_warning(f"Invalid stance: {stance}, should be support/oppose/neutral")
            continue

        # Check if human
        is_human = is_human_str.lower() in ["human", "h", "", ""]

        agents.append({"name": name, "stance": stance, "role": role, "is_human": is_human})

        human_marker = "👤" if is_human else "🤖"
        console.print(f"[dim]Added: {human_marker} {name} ({stance})[/dim]")

    # Use default agents (if none entered)
    if not agents:
        print_info("Using default agent configuration")
        agents = [
            {"name": "Alice", "stance": "support", "role": "Supporting Expert"},
            {"name": "Bob", "stance": "oppose", "role": "Opposing Expert"},
            {"name": "Charlie", "stance": "neutral", "role": "Neutral Advisor"},
        ]

    console.print()

    # Input max rounds
    console.print("[bold cyan]Maximum debate rounds (default 5):[/bold cyan]")
    rounds_input = console.input("> ").strip()
    max_rounds = int(rounds_input) if rounds_input.isdigit() else 5

    console.print()

    # Create config and run
    try:
        agent_configs = [AgentConfig(**a) for a in agents]
        config = DebateConfig(
            topic=topic, agents=agent_configs, termination=TerminationConfig(max_rounds=max_rounds)
        )

        orchestrator = DebateOrchestrator()
        orchestrator.setup(config)
        result = orchestrator.run_debate()

        if result.get("success"):
            console.print()
            print_success("Debate completed!")
        else:
            print_error(f"Debate failed: {result.get('error')}")

    except Exception as e:
        print_error(f"Run failed: {e}")
        logger.exception("Interactive run failed")


def quick_mode():
    """Quick mode"""
    import argparse

    parser = argparse.ArgumentParser(description="agents_debate - Multi-Agent Debate Platform")
    parser.add_argument("topic", help="Debate topic")
    parser.add_argument("--rounds", "-r", type=int, default=5, help="Maximum rounds")
    parser.add_argument(
        "--agents", "-a", nargs="+", help="Agent list (format: name:stance:role:type)"
    )
    parser.add_argument(
        "--human",
        "-H",
        action="append",
        help="Add human participant (format: name:stance, can be used multiple times)",
    )

    args = parser.parse_args()

    print_banner()

    if not check_environment():
        print_error("Environment configuration incomplete, cannot run")
        sys.exit(1)

    # Parse agents
    agents = []

    # Parse --agents parameter
    if args.agents:
        for agent_str in args.agents:
            parts = agent_str.split(":")
            if len(parts) < 2:
                print_warning(f"Invalid format: {agent_str}")
                continue

            agent = {
                "name": parts[0],
                "stance": parts[1],
                "role": parts[2] if len(parts) > 2 else "Participant",
            }
            # Check if 4th parameter is human/h
            if len(parts) > 3 and parts[3].lower() in ["human", "h"]:
                agent["is_human"] = True
            else:
                agent["is_human"] = False

            agents.append(agent)

    # Parse --human parameter (shortcut)
    if args.human:
        for human_str in args.human:
            parts = human_str.split(":")
            if len(parts) < 2:
                print_warning(f"Invalid human format: {human_str}")
                continue

            agents.append(
                {
                    "name": parts[0],
                    "stance": parts[1],
                    "role": parts[2] if len(parts) > 2 else "Human Participant",
                    "is_human": True,
                }
            )

    # If no agents, use default (all AI)
    if not agents:
        agents = None  # Use default

    try:
        result = quick_debate(args.topic, agents, args.rounds)

        if result.get("success"):
            console.print()
            print_success("Debate completed!")

            # Print conclusion
            console.print(
                Panel(
                    result.get("conclusion", "No conclusion"),
                    title="🏁 Final Conclusion",
                    border_style="green",
                )
            )
        else:
            print_error(f"Debate failed: {result.get('error')}")
            sys.exit(1)

    except Exception as e:
        print_error(f"Run failed: {e}")
        logger.exception("Quick run failed")
        sys.exit(1)


def demo_mode():
    """Demo mode - Use preset examples"""
    print_banner()

    if not check_environment():
        print_warning("Environment configuration incomplete, demo may not run properly")
        console.print()
        response = console.input("Continue? (y/N): ").strip().lower()
        if response != "y":
            return

    # Preset examples
    demo_topics = [
        "Should 4-day work week be implemented?",
        "Will AI replace human jobs?",
        "Is remote work more efficient than office work?",
        "Should plastic bags be completely banned?",
    ]

    console.print("[bold cyan]Please select demo topic:[/bold cyan]")
    for i, topic in enumerate(demo_topics, 1):
        console.print(f"  {i}. {topic}")

    choice = console.input("\nPlease enter option (1-4): ").strip()

    try:
        choice_idx = int(choice) - 1
        if 0 <= choice_idx < len(demo_topics):
            topic = demo_topics[choice_idx]
        else:
            print_error("Invalid option")
            return
    except ValueError:
        print_error("Invalid input")
        return

    console.print()

    # Run with default agents
    try:
        result = quick_debate(topic, max_rounds=5)

        if result.get("success"):
            console.print()
            print_success("Demo completed!")
        else:
            print_error(f"Demo failed: {result.get('error')}")

    except Exception as e:
        print_error(f"Run failed: {e}")


def main():
    """Main entry point"""
    import argparse

    # The CLI is the process entry point: this is where logging gets its
    # level (INFO, or DEBUG with DEBATE_DEBUG=1).
    configure_logging()

    # Ctrl-C / SIGTERM must kill debater CLI subprocesses (review H-31).
    from agents_debate.orchestrator import install_signal_reapers

    install_signal_reapers()

    parser = argparse.ArgumentParser(description="agents_debate - Multi-Agent Debate Platform")
    parser.add_argument("--demo", "-d", action="store_true", help="Demo mode")
    parser.add_argument("--quick", "-q", action="store_true", help="Quick mode")

    args, remaining = parser.parse_known_args()

    if args.demo:
        demo_mode()
    elif args.quick:
        # Re-parse parameters for quick mode
        import sys

        sys.argv = [sys.argv[0]] + remaining
        quick_mode()
    else:
        interactive_mode()


if __name__ == "__main__":
    main()
