"""Display Utility Functions

For beautifying debate process output.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Optional

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from agents_debate.core.state import (
    AgentStance,
    DebateMessage,
    DebateState,
    MessageRole,
    get_agent_stance_emoji,
)

console = Console()
_SUPPRESS_DEBATE_CONTENT = ContextVar("suppress_debate_content_output", default=False)


@contextmanager
def suppress_debate_content_output():
    """Hide private transcript/conclusion text from service stdout.

    Browsers read this content through the authenticated API. Keeping it
    out of shared server logs prevents one user's topic or transcript from
    being exposed to service operators or other log readers. CLI hosts retain
    the existing console output by default.
    """
    token = _SUPPRESS_DEBATE_CONTENT.set(True)
    try:
        yield
    finally:
        _SUPPRESS_DEBATE_CONTENT.reset(token)


def print_stage_header(stage: str, title: Optional[str] = None):
    """Print stage header"""
    stage_names = {
        "init": "🎬 Initialization",
        "opening": "🎤 Opening Statements",
        "rebuttal": "⚔️ Rebuttal Stage",
        "cross_exam": "🔄 Cross-Examination",
        "closing": "📝 Closing Statements",
        "concluded": "🏁 Debate Ended",
    }

    stage_name = stage_names.get(stage, stage)
    if title:
        stage_name = f"{stage_name} - {title}"

    console.print()
    console.print(
        Panel(Text(stage_name, justify="center"), box=box.ROUNDED, border_style="bright_blue")
    )
    console.print()


def print_debate_message(message: DebateMessage, state: Optional[DebateState] = None):
    """Print single debate message"""
    if _SUPPRESS_DEBATE_CONTENT.get():
        return
    # Get agent information
    agent_name = message["agent_name"]
    stance = message.get("agent_stance")
    role = message["role"]

    # Determine style
    if role == MessageRole.MODERATOR:
        style = "bold yellow"
        prefix = "🎤 Moderator"
    elif role == MessageRole.SYSTEM:
        style = "dim"
        prefix = "⚙️ System"
    elif role == MessageRole.MEMORY:
        style = "green"
        prefix = "💾 Memory"
    else:
        if stance == AgentStance.SUPPORT:
            style = "bold green"
            prefix = f"✅ [{agent_name}]"
        elif stance == AgentStance.OPPOSE:
            style = "bold red"
            prefix = f"❌ [{agent_name}]"
        else:
            style = "bold cyan"
            prefix = f"⚪ [{agent_name}]"

    # Print speaker. The name is the host's own text, with whatever brackets it holds: a
    # Text is never read as markup (ADSEC-4).
    console.print(Text(prefix, style=style), end="")

    # Print stage and round
    stage_emoji = {
        "opening": "🎤",
        "rebuttal": "⚔️",
        "cross_exam": "🔄",
        "closing": "📝",
    }.get(message["stage"], "💬")

    console.print(f" [dim]{stage_emoji} Round {message['round_number']}[/dim]", highlight=False)

    # Print content
    console.print(
        Panel(
            Text(message["content"], justify="left"),
            border_style=style.replace("bold ", ""),
            padding=(0, 1),
        )
    )
    console.print()


def print_debate_summary(state: DebateState):
    """Print debate summary"""
    if _SUPPRESS_DEBATE_CONTENT.get():
        return

    console.print(Rule("📊 Debate Summary", style="bright_blue"))

    # Create agent statistics table
    table = Table(title="Participating Agents", box=box.ROUNDED, border_style="bright_blue")
    table.add_column("Agent", style="bold")
    table.add_column("Stance", justify="center")
    table.add_column("Speech Count", justify="right")
    table.add_column("Status", justify="center")

    for name, agent_state in state["agents"].items():
        stance_emoji = get_agent_stance_emoji(agent_state["stance"])
        speaks = agent_state["speaks_count"]
        status = "✅ Active" if agent_state["is_active"] else "❌ Muted"

        # The name is the host's own text, never markup (ADSEC-4, ADFIX-10)
        table.add_row(Text(name), stance_emoji, str(speaks), status)

    console.print(table)

    # Print statistics
    console.print(f"\n[dim]Total messages: {len(state['messages'])}[/dim]")
    console.print(f"[dim]Debate rounds: {state['current_round']}[/dim]")
    console.print(f"[dim]Current stage: {state['current_stage'].value}[/dim]")

    # Print termination status. There is no early stop (B16): a debate that
    # has not terminated has no score to show.
    term_status = state["termination_status"]
    if term_status["should_terminate"]:
        reason = term_status["reason"] or "Unknown reason"
        console.print(f"\n[yellow]⚠️ Debate terminated: {reason}[/yellow]")

    console.print()


def print_conclusion(conclusion: str, consensus_level: Optional[float] = None):
    """Print final conclusion.

    consensus_level is the measured round-vocabulary overlap; None means no
    level was measured for this debate, and the header must say so instead
    of printing a fabricated percentage (plan M5.3).
    """
    if _SUPPRESS_DEBATE_CONTENT.get():
        return
    if consensus_level is None:
        title = "⚪ Round vocabulary overlap: not measured"
    else:
        title = f"Round vocabulary overlap (not agreement): {consensus_level:.1%}"

    console.print(Rule("🏁 Debate Conclusion", style="bright_green"))

    console.print(
        Panel(
            Text(conclusion, justify="left"),
            title=title,
            box=box.ROUNDED,
            border_style="bright_green",
            padding=(1, 2),
        )
    )
    console.print()


def print_error(message: str):
    """Print error message (as text: a message may hold a seat's name and its brackets)"""
    console.print(Text(f"❌ Error: {message}"), style="red")


def print_warning(message: str):
    """Print warning message"""
    console.print(Text(f"⚠️ Warning: {message}"), style="yellow")


def print_info(message: str):
    """Print info message"""
    console.print(Text(f"ℹ️ {message}"), style="dim")


def print_success(message: str):
    """Print success message"""
    console.print(Text(f"✅ {message}"), style="green")
