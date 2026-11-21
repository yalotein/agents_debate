"""Command Line Interface"""

import logging
import os
import sys
import threading
from typing import Any

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    TerminationConfig,
)
from agents_debate.orchestrator import DebateOrchestrator, quick_debate
from agents_debate.providers import create_provider
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import (
    print_error,
    print_info,
    print_success,
    print_warning,
)

logger = logging.getLogger(__name__)

console = Console()


def configure_logging() -> None:
    """Entry-point logging setup: INFO, or DEBUG with DEBATE_DEBUG=1.

    Verbose/PII-bearing output (raw message dumps, full payloads) lives at
    DEBUG in the library modules; only this entry point turns it on.
    """
    logging.basicConfig(level=logging.DEBUG if os.getenv("DEBATE_DEBUG") == "1" else logging.INFO)


def exit_code(result: dict) -> int:
    """Process exit code: 0 completed, 3 aborted or stopped, 1 any other failure."""
    if result.get("success"):
        return 0
    return 3 if result.get("status") in ("aborted", "stopped") else 1


def report_failure(what: str, result: dict) -> None:
    """Print why a run did not complete and exit non-zero."""
    print_error(f"{what} {result.get('status', 'failed')}; see the diagnostics log")
    sys.exit(exit_code(result))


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


def check_environment(provider_type: str = "claude_code") -> bool:
    """Check that a debater backend is available.

    Debaters are agent CLI sessions, not LLM API calls, so the requirement is
    the selected local CLI. This used to demand OPENROUTER_API_KEY and refuse to
    start on a deployment that intentionally has no LLM keys at all.
    """
    provider = create_provider(provider_type)
    ready, reason = provider.readiness()
    provider.cleanup()
    if not ready:
        print_error(reason)
        command = "codex login status" if provider_type == "codex" else "claude auth status"
        console.print(f"  [red]✗[/red] {provider.get_name()} must be installed and logged in")
        console.print()
        console.print(f"[dim]Install the selected CLI, then check with `{command}`[/dim]")
        return False

    # quick_debate defaults DebateConfig.ai_provider to OpenRouter. If a flow
    # provider is selected explicitly, only that provider's key (or the
    # explicit moderator key) can initialize it; an unrelated provider key
    # must not suppress this warning.
    flow_provider = os.getenv("MODERATOR_LLM_PROVIDER", "").strip().lower()
    supported_flow_providers = {"openrouter", "anthropic", "openai", "minimax"}
    if flow_provider:
        flow_key_configured = bool(os.getenv("MODERATOR_LLM_API_KEY")) or (
            flow_provider in supported_flow_providers
            and bool(os.getenv(f"{flow_provider.upper()}_API_KEY"))
        )
    else:
        flow_key_configured = bool(os.getenv("OPENROUTER_API_KEY"))

    # The flow-control LLM (early-stop judgment and the final summary) is
    # optional; without its matching provider/key the moderator and judge
    # fall back to heuristics.
    if not flow_key_configured:
        print_warning("No flow-control LLM configured; using heuristic termination and summary")

    return True


def _provider_config(_provider_type: str, web_research: bool) -> dict:
    """Build provider config from the shared, provider-neutral search option."""
    return {"web_search": web_research}


def interactive_mode(provider_type: str = "claude_code", web_research: bool = True):
    """Interactive mode"""
    print_banner()

    # Input topic
    console.print("[bold cyan]Please enter debate topic:[/bold cyan]")
    topic = console.input("> ").strip()

    if not topic:
        print_error("Topic cannot be empty")
        return

    if not check_environment(provider_type):
        console.print(
            "\n[yellow]Install and log in to the selected CLI, then run this again.[/yellow]\n"
        )
        sys.exit(1)

    console.print(
        "[bold cyan]Optional decision background and goal (leave blank to skip):[/bold cyan]"
    )
    description = console.input("> ").strip() or None

    console.print()

    # Input agents
    console.print(
        "[bold cyan]Please enter participating agents (format: name,stance,role,is_human):[/bold cyan]"
    )
    console.print("[dim]Example: Alice,support,Supporting Expert,human[/dim]")
    console.print("[dim]         Bob,oppose,Opposing Expert,ai[/dim]")
    console.print("[dim]         (enter empty line to finish)[/dim]")

    agents: list[dict[str, Any]] = []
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
            topic=topic,
            description=description,
            agents=agent_configs,
            termination=TerminationConfig(max_rounds=max_rounds),
            provider_config=_provider_config(provider_type, web_research),
        )

        orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type=provider_type)
        orchestrator.setup(config)
        if getattr(sys.stdin, "isatty", lambda: False)():
            # Keep CLI controls in this process so commands share the exact
            # MessageGateway used by the running orchestrator. A separate
            # `python -m agents_debate.commands` process has an isolated state.
            from agents_debate.commands import interactive_command_loop

            console.print(
                "[dim]During the debate, use /pause, /resume <message>, /status, "
                "or /stop. Type exit or Ctrl+D to leave the control prompt.[/dim]"
            )
            threading.Thread(
                target=interactive_command_loop,
                name="debate-cli-controls",
                daemon=True,
            ).start()
        result = orchestrator.run_debate()

        if result.get("success"):
            console.print()
            print_success("Debate completed!")
        else:
            report_failure("Debate", result)

    except Exception:
        print_error("Run failed; see sanitized application logs")
        log_failure(logger, "Interactive run failed")
        sys.exit(1)


def quick_mode(provider_default: str = "claude_code", web_research_default: bool = True):
    """Quick mode"""
    import argparse

    parser = argparse.ArgumentParser(description="agents_debate - Multi-Agent Debate Platform")
    parser.add_argument("topic", help="Debate topic")
    parser.add_argument(
        "--description",
        help="Shared decision brief: background, constraints, priorities, and desired outcome",
    )
    parser.add_argument("--rounds", "-r", type=int, default=5, help="Maximum rounds")
    parser.add_argument("--provider", choices=["claude_code", "codex"], default=provider_default)
    parser.add_argument(
        "--no-web-search",
        action="store_true",
        default=not web_research_default,
        help="Disable live web research for debater turns",
    )
    parser.add_argument(
        "--agents",
        "-a",
        nargs="+",
        help="Agent list (format: name:stance:role:ai|human|h)",
    )
    parser.add_argument(
        "--human",
        "-H",
        action="append",
        help="Add human participant (format: name:stance, can be used multiple times)",
    )

    args = parser.parse_args()

    if not 1 <= args.rounds <= 20:
        parser.error("--rounds must be between 1 and 20")

    valid_stances = {"support", "oppose", "neutral"}
    agents = []
    for agent_str in args.agents or []:
        parts = agent_str.split(":")
        if (
            len(parts) > 4
            or len(parts) < 2
            or not parts[0].strip()
            or parts[1].lower() not in valid_stances
            or (len(parts) > 3 and parts[3].lower() not in {"ai", "human", "h"})
        ):
            parser.error(
                f"invalid --agents value {agent_str!r}; expected "
                "name:support|oppose|neutral[:role[:ai|human|h]]"
            )
        agents.append(
            {
                "name": parts[0],
                "stance": parts[1].lower(),
                "role": parts[2] if len(parts) > 2 and parts[2] else "Participant",
                "is_human": len(parts) > 3 and parts[3].lower() in {"human", "h"},
            }
        )

    for human_str in args.human or []:
        parts = human_str.split(":")
        if (
            len(parts) > 3
            or len(parts) < 2
            or not parts[0].strip()
            or parts[1].lower() not in valid_stances
        ):
            parser.error(
                f"invalid --human value {human_str!r}; expected "
                "name:support|oppose|neutral[:role]"
            )
        agents.append(
            {
                "name": parts[0],
                "stance": parts[1].lower(),
                "role": parts[2] if len(parts) > 2 and parts[2] else "Human Participant",
                "is_human": True,
            }
        )

    print_banner()

    if not check_environment(args.provider):
        print_error("Environment configuration incomplete, cannot run")
        sys.exit(1)

    try:
        result = quick_debate(
            args.topic,
            agents or None,  # no agents: use the default (all AI)
            args.rounds,
            description=args.description,
            provider_type=args.provider,
            provider_config=_provider_config(args.provider, not args.no_web_search),
        )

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
            report_failure("Debate", result)

    except Exception:
        print_error("Run failed; see sanitized application logs")
        log_failure(logger, "Quick run failed")
        sys.exit(1)


def demo_mode(provider_type: str = "claude_code", web_research: bool = True):
    """Demo mode - run a real debate on one of the preset topics."""
    print_banner()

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

    if not check_environment(provider_type):
        print_error(
            "Demo requires the selected CLI to be installed and logged in; refusing to continue."
        )
        sys.exit(1)

    print_warning(
        "Demo mode runs a real CLI-backed debate (not a prerecorded simulation); "
        "it may use the authenticated provider account's quota. Runtime depends on "
        "the provider and debate settings."
    )

    console.print()

    # Run with default agents
    try:
        result = quick_debate(
            topic,
            max_rounds=5,
            provider_type=provider_type,
            provider_config=_provider_config(provider_type, web_research),
        )

        if result.get("success"):
            console.print()
            print_success("Demo completed!")
        else:
            report_failure("Demo", result)

    except Exception:
        print_error("Run failed; exception details omitted")
        log_failure(logger, "Demo run failed")
        sys.exit(1)


def main():
    """Main entry point"""
    import argparse

    # Loading a repository-local .env is an entry-point concern. Importing
    # agents_debate.cli as a library must not mutate the caller's environment.
    load_dotenv()

    # The CLI is the process entry point: this is where logging gets its
    # level (INFO, or DEBUG with DEBATE_DEBUG=1).
    configure_logging()

    # Ctrl-C / SIGTERM must kill debater CLI subprocesses (review H-31).
    from agents_debate.orchestrator import install_signal_reapers

    install_signal_reapers()

    parser = argparse.ArgumentParser(
        description="agents_debate - Multi-Agent Debate Platform",
        epilog=(
            'Quick mode: --quick "topic" [--rounds 1..20] '
            "[--agents name:stance:role:ai|human ...] [--human name:stance]"
        ),
    )
    parser.add_argument("--demo", "-d", action="store_true", help="Demo mode")
    parser.add_argument("--quick", "-q", action="store_true", help="Quick mode")
    parser.add_argument(
        "--provider",
        choices=["claude_code", "codex"],
        default="claude_code",
        help="Debater CLI provider",
    )
    parser.add_argument(
        "--no-web-search",
        action="store_true",
        help="Disable live web research for debater turns",
    )

    args, remaining = parser.parse_known_args()

    try:
        if args.demo:
            demo_mode(provider_type=args.provider, web_research=not args.no_web_search)
        elif args.quick:
            # Re-parse parameters for quick mode
            sys.argv = [sys.argv[0]] + remaining
            quick_mode(
                provider_default=args.provider,
                web_research_default=not args.no_web_search,
            )
        else:
            interactive_mode(provider_type=args.provider, web_research=not args.no_web_search)
    except EOFError:
        print_warning("Input closed; exiting without starting a debate.")
        sys.exit(0)


if __name__ == "__main__":
    main()
