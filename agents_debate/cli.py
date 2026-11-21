"""Command Line Interface"""

import argparse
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
from agents_debate.i18n import Lang, lang_code, pick_lang, tr
from agents_debate.engine import DebateOrchestrator, quick_debate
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

#: The reader language of this terminal; main() sets it before the parser is built.
_lang = "en"


def t(key: str, **params: object) -> str:
    """Catalogue text in the reader language."""
    return tr(key, _lang, **params)


def reader_lang(argv: list[str]) -> str:
    """``--lang`` from argv, then ``AGENTS_DEBATE_LANG``, then ``LANG``, else ``en``."""
    explicit = None
    for index, arg in enumerate(argv):
        if arg == "--lang" and index + 1 < len(argv):
            explicit = argv[index + 1]
        elif arg.startswith("--lang="):
            explicit = arg.split("=", 1)[1]
    env = [os.getenv("AGENTS_DEBATE_LANG"), os.getenv("LANG")]
    return pick_lang(explicit, next((value for value in env if lang_code(value)), None))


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


def report_failure(key: str, result: dict) -> None:
    """Print why a run did not complete and exit non-zero."""
    print_error(t(key, status=result.get("status", "failed")))
    sys.exit(exit_code(result))


def print_banner():
    """Print banner"""
    console.print(Panel(f"{t('cli.banner.title')}\n{t('cli.banner.subtitle')}", expand=False))


def check_environment(provider_type: str = "claude_code") -> bool:
    """Check that a debater backend is available.

    Debaters and the judge are agent CLI sessions, not model API calls, so the
    only requirement is the selected local CLI, installed and logged in.
    """
    provider = create_provider(provider_type)
    ready, reason = provider.readiness()
    provider.cleanup()
    if not ready:
        print_error(reason)
        command = "codex login status" if provider_type == "codex" else "claude auth status"
        console.print(f"  [red]✗[/red] {t('cli.env.must_login', name=provider.get_name())}")
        console.print()
        console.print(f"[dim]{t('cli.env.check_with', command=command)}[/dim]")
        return False

    return True


def _provider_config(_provider_type: str, web_research: bool) -> dict:
    """Build provider config from the shared, provider-neutral search option."""
    return {"web_search": web_research}


def interactive_mode(
    provider_type: str = "claude_code", web_research: bool = True, language: Lang | None = None
):
    """Interactive mode"""
    print_banner()

    # The CLI check runs before any question is asked (review DTR-12).
    if not check_environment(provider_type):
        console.print(f"\n[yellow]{t('cli.wizard.cli_missing')}[/yellow]\n")
        sys.exit(1)

    # Input topic
    console.print(f"[bold cyan]{t('cli.wizard.topic')}[/bold cyan]")
    topic = console.input("> ").strip()

    if not topic:
        print_error(t("cli.wizard.topic_empty"))
        return

    console.print(f"[bold cyan]{t('cli.wizard.brief')}[/bold cyan]")
    description = console.input("> ").strip() or None

    console.print()

    # Input agents
    console.print(f"[bold cyan]{t('cli.wizard.agents')}[/bold cyan]")
    console.print(f"[dim]{t('cli.wizard.agents_example')}[/dim]")

    agents: list[dict[str, Any]] = []
    while True:
        agent_input = console.input("> ").strip()
        if not agent_input:
            break

        parts = [p.strip() for p in agent_input.split(",")]
        if len(parts) < 2:
            print_warning(t("cli.wizard.bad_format"))
            continue

        name = parts[0]
        stance = parts[1]
        role = parts[2] if len(parts) > 2 else ""  # empty: DebateConfig's default role
        is_human_str = parts[3] if len(parts) > 3 else "ai"

        # Check stance
        if stance not in ["support", "oppose", "neutral"]:
            print_warning(t("cli.wizard.bad_stance", stance=stance))
            continue

        if is_human_str.lower() not in {"ai", "human", "h"}:
            print_warning(t("cli.wizard.bad_format"))
            continue
        is_human = is_human_str.lower() in {"human", "h"}

        agents.append({"name": name, "stance": stance, "role": role, "is_human": is_human})

        human_marker = "👤" if is_human else "🤖"
        console.print(
            f"[dim]{t('cli.wizard.added', marker=human_marker, name=name, stance=stance)}[/dim]"
        )

    # Use default agents (if none entered)
    if not agents:
        print_info(t("cli.wizard.default_agents"))
        agents = [
            {"name": "Alice", "stance": "support"},
            {"name": "Bob", "stance": "oppose"},
            {"name": "Charlie", "stance": "neutral"},
        ]

    console.print()

    # Input max rounds
    console.print(f"[bold cyan]{t('cli.wizard.rounds')}[/bold cyan]")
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
            language=language,
        )

        announce_size(len(agent_configs), max_rounds)
        orchestrator = DebateOrchestrator(provider_type=provider_type)
        orchestrator.setup(config)
        if any(a.is_human for a in agent_configs):
            # One reader on the terminal: a human debater's turn prompt reads
            # stdin, so a control loop beside it would swallow the statement.
            console.print(f"[dim]{t('cli.controls.off_human')}[/dim]")
        elif getattr(sys.stdin, "isatty", lambda: False)():
            # Keep CLI controls in this process so commands share the exact
            # MessageGateway used by the running orchestrator. A separate
            # `python -m agents_debate.commands` process has an isolated state.
            from agents_debate.commands import interactive_command_loop

            console.print(f"[dim]{t('cli.controls.help')}[/dim]")
            threading.Thread(
                target=interactive_command_loop,
                name="debate-cli-controls",
                daemon=True,
            ).start()
        result = orchestrator.run_debate()

        if result.get("success"):
            console.print()
            print_success(t("cli.debate.completed"))
        else:
            report_failure("cli.debate.not_completed", result)

    except Exception:
        print_error(t("cli.run_failed"))
        log_failure(logger, "Interactive run failed")
        sys.exit(1)


def announce_size(agent_count: int, rounds: int) -> None:
    """Say how big the run is before it starts (review USER-09)."""
    print_info(t("cli.size", speeches=agent_count * rounds, agents=agent_count, rounds=rounds))


def build_parser() -> argparse.ArgumentParser:
    """The one CLI parser. Abbreviations are off and unknown words exit 2."""
    parser = argparse.ArgumentParser(
        description=t("cli.banner.title"), allow_abbrev=False, epilog=t("cli.parser.epilog")
    )
    parser.add_argument("topic", nargs="?", help=t("cli.flag.topic"))
    parser.add_argument("--demo", "-d", action="store_true", help=t("cli.flag.demo"))
    parser.add_argument("--quick", "-q", action="store_true", help=t("cli.flag.quick"))
    parser.add_argument(
        "--provider",
        choices=["claude_code", "codex"],
        default="claude_code",
        help=t("cli.flag.provider"),
    )
    parser.add_argument("--no-web-search", action="store_true", help=t("cli.flag.no_web_search"))
    parser.add_argument("--description", help=t("cli.flag.description"))
    parser.add_argument("--rounds", "-r", type=int, help=t("cli.flag.rounds"))
    parser.add_argument("--agents", "-a", nargs="+", help=t("cli.flag.agents"))
    parser.add_argument("--human", "-H", action="append", help=t("cli.flag.human"))
    parser.add_argument("--language", choices=["en", "zh"], help=t("cli.flag.language"))
    # Read by reader_lang() before the parser exists; declared so help lists it.
    parser.add_argument("--lang", choices=["en", "zh"], help=t("cli.flag.lang"))
    return parser


QUICK_ONLY_OPTIONS = ("description", "rounds", "agents", "human")


def quick_mode(args: argparse.Namespace | None = None):
    """Quick mode: one debate on the topic given on the command line."""
    parser = build_parser()
    if args is None:
        args = parser.parse_args()
    if not args.topic:
        parser.error(t("cli.error.quick_needs_topic"))
    rounds = 5 if args.rounds is None else args.rounds

    if not 1 <= rounds <= 20:
        parser.error(t("cli.error.rounds_range"))

    valid_stances = {"support", "oppose", "neutral"}
    agents = []
    for agent_str in args.agents or []:
        parts = agent_str.split(":")
        if (
            len(parts) > 5
            or len(parts) < 2
            or not parts[0].strip()
            or parts[1].lower() not in valid_stances
            or (len(parts) > 3 and parts[3].lower() not in {"ai", "human", "h"})
            or (len(parts) > 4 and parts[4] not in {"claude_code", "codex"})
        ):
            parser.error(t("cli.error.bad_agents", value=repr(agent_str)))
        agents.append(
            {
                "name": parts[0],
                "stance": parts[1].lower(),
                "role": parts[2] if len(parts) > 2 else "",
                "is_human": len(parts) > 3 and parts[3].lower() in {"human", "h"},
                "provider": parts[4] if len(parts) > 4 else None,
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
            parser.error(t("cli.error.bad_human", value=repr(human_str)))
        agents.append(
            {
                "name": parts[0],
                "stance": parts[1].lower(),
                "role": parts[2] if len(parts) > 2 else "",
                "is_human": True,
            }
        )

    print_banner()

    if not check_environment(args.provider):
        print_error(t("cli.env.incomplete"))
        sys.exit(1)

    announce_size(len(agents) or 3, rounds)  # quick_debate's default is three agents
    try:
        result = quick_debate(
            args.topic,
            agents or None,  # no agents: use the default (all AI)
            rounds,
            description=args.description,
            provider_type=args.provider,
            provider_config=_provider_config(args.provider, not args.no_web_search),
            language=args.language,
        )

        if result.get("success"):
            console.print()
            print_success(t("cli.debate.completed"))
            console.print(
                Panel(
                    result.get("conclusion") or t("cli.conclusion.none"),
                    title=t("cli.conclusion.title"),
                    border_style="green",
                )
            )
        else:
            report_failure("cli.debate.not_completed", result)

    except Exception:
        print_error(t("cli.run_failed"))
        log_failure(logger, "Quick run failed")
        sys.exit(1)


def demo_mode(
    provider_type: str = "claude_code", web_research: bool = True, language: Lang | None = None
):
    """Demo mode - run a real debate on one of the preset topics."""
    print_banner()

    if not check_environment(provider_type):
        print_error(t("cli.demo.cli_missing"))
        sys.exit(1)

    # Preset topics in the reader language; the debate language follows the topic.
    demo_topics = [t(f"cli.demo.topic.{i}") for i in range(1, 5)]

    console.print(f"[bold cyan]{t('cli.demo.select')}[/bold cyan]")
    for i, topic in enumerate(demo_topics, 1):
        console.print(f"  {i}. {topic}")

    choice = console.input("\n" + t("cli.demo.option")).strip()

    try:
        choice_idx = int(choice) - 1
        if 0 <= choice_idx < len(demo_topics):
            topic = demo_topics[choice_idx]
        else:
            print_error(t("cli.demo.invalid_option"))
            return
    except ValueError:
        print_error(t("cli.demo.invalid_input"))
        return

    print_warning(t("cli.demo.cost"))

    console.print()

    # Run with default agents
    try:
        result = quick_debate(
            topic,
            max_rounds=5,
            provider_type=provider_type,
            provider_config=_provider_config(provider_type, web_research),
            language=language,
        )

        if result.get("success"):
            console.print()
            print_success(t("cli.demo.completed"))
        else:
            report_failure("cli.demo.not_completed", result)

    except Exception:
        print_error(t("cli.run_failed"))
        log_failure(logger, "Demo run failed")
        sys.exit(1)


def main():
    """Main entry point"""
    global _lang
    # Operator one-shots (design 20 section 4): before the debate parser and before .env.
    if sys.argv[1:2] in (["provision"], ["migrate"]):
        from importlib import import_module

        sys.exit(import_module(f"agents_debate.{sys.argv[1]}").main(sys.argv[2:]))
    _lang = reader_lang(sys.argv[1:])  # before the parser, so help and errors use it
    parser = build_parser()
    args = parser.parse_args()
    quick_options = ["--" + name for name in QUICK_ONLY_OPTIONS if getattr(args, name) is not None]
    if args.demo and (args.quick or args.topic or quick_options):
        parser.error(t("cli.error.demo_options"))
    if args.quick and not args.topic:
        parser.error(t("cli.error.quick_flag_needs_topic"))
    if not args.topic and quick_options:
        parser.error(t("cli.error.topic_only", options=", ".join(quick_options)))

    # Loading a repository-local .env is an entry-point concern. Importing
    # agents_debate.cli as a library must not mutate the caller's environment.
    load_dotenv()

    # The CLI is the process entry point: this is where logging gets its
    # level (INFO, or DEBUG with DEBATE_DEBUG=1).
    configure_logging()

    # Ctrl-C / SIGTERM must kill debater CLI subprocesses (review H-31).
    from agents_debate.engine import install_signal_reapers

    install_signal_reapers()

    try:
        if args.demo:
            demo_mode(args.provider, not args.no_web_search, args.language)
        elif args.topic:
            quick_mode(args)
        else:
            interactive_mode(
                provider_type=args.provider,
                web_research=not args.no_web_search,
                language=args.language,
            )
    except EOFError:
        print_warning(t("cli.input_closed"))
        sys.exit(2)


if __name__ == "__main__":
    main()
