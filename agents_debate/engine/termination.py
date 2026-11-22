"""When a debate ends: the closing round done (the last round, or earlier when the claim ledger
settled, B16), a time limit, every seat muted, or a stop."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from langgraph.types import Command

from agents_debate.core.state import DebateStage, DebateState, MessageRole
from agents_debate.utils.text_tokens import text_tokens


def max_rounds_of(config: Dict[str, Any]) -> int:
    """The debate's round limit as the state's config carries it."""
    return int(config.get("termination", {}).get("max_rounds", config.get("max_rounds", 5)))


def round_complete(state: DebateState) -> bool:
    """Has every active debater spoken in the current round?

    Counting distinct senders among the last N messages instead straddled
    the previous round's tail, so the round advanced after every single
    speech and a 3-agent 5-round debate delivered 8 speeches.
    """
    agents = state["agents"]
    current_round = state["current_round"]
    active = [name for name in state["agent_order"] if agents[name]["is_active"]]
    if not active:
        return False

    spoke = {
        msg["agent_name"]
        for msg in state["messages"]
        if msg["role"] == MessageRole.AGENT
        and msg.get("round_number") == current_round
        and msg["agent_name"] in agents  # excludes Human interrupts and System
    }
    return all(name in spoke for name in active)


def round_vocabulary(state: DebateState, round_number: int) -> set:
    """Word set spoken by debaters in one round."""
    words = set()
    for msg in state["messages"]:
        if (
            msg["role"] == MessageRole.AGENT
            and msg.get("round_number") == round_number
            and msg["agent_name"] in state["agents"]
        ):
            words.update(text_tokens(msg["content"]))
    return words


def round_overlap(state: DebateState, round_number: int) -> float:
    """Jaccard overlap between this round and the one before it.

    A high value means the room is repeating itself. It is shown, never
    acted on (B16), and it does not measure agreement. Returns 0.0 before
    round 2. Chinese counts by character pairs (``text_tokens``).
    """
    if round_number < 2:
        return 0.0
    current = round_vocabulary(state, round_number)
    previous = round_vocabulary(state, round_number - 1)
    if not current or not previous:
        return 0.0
    return len(current & previous) / len(current | previous)


def measured_consensus(state: DebateState) -> Optional[float]:
    """Round-vocabulary overlap of the last round, or None when unmeasurable.

    The overlap needs two consecutive rounds that both carry debater
    vocabulary. Round 1, an empty final round, or an aborted debate has no
    round-overlap value to report — callers must say "not measured" instead
    of printing a fabricated 0% (plan M5.3; review H-04).
    """
    round_number = state["current_round"]
    if round_number < 2:
        return None
    if not round_vocabulary(state, round_number):
        return None
    if not round_vocabulary(state, round_number - 1):
        return None
    return round_overlap(state, round_number)


def _to_judge(termination_status: Dict[str, Any], **update: Any) -> Command:
    return Command(
        update={
            **update,
            "termination_status": termination_status,
            "current_stage": DebateStage.CONCLUDED,
        },
        goto="judge_node",
    )


def max_rounds_command(state: DebateState) -> Optional[Command]:
    """End at the judge once the closing (or final) round has FINISHED; None until then.

    Testing ``current_round >= max_rounds`` on entry cut the last round short. A closing
    round before the last one follows an early stop (``early_stop``). The round overlap is
    only reported.
    """
    max_rounds = max_rounds_of(state["config"])
    last = state["current_round"] >= max_rounds or state["current_stage"] == DebateStage.CLOSING
    if not last or not round_complete(state):
        return None
    overlap = round_overlap(state, state["current_round"])
    if state.get("early_stop"):
        return _to_judge(
            {
                "should_terminate": True,
                "reason": "The claim ledger settled early",
                "code": "early_stop",
                "consensus_level": overlap,
                "convergence_score": overlap,
            }
        )
    return _to_judge(
        {
            "should_terminate": True,
            "reason": f"Reached maximum rounds ({max_rounds})",
            "code": "max_rounds",
            "consensus_level": overlap,
            "convergence_score": overlap,
        }
    )


#: The two wall-clock ends (design 10 section 6), by the reason the runner names.
LIMIT_ENDS = {
    "time_limit": {
        "should_terminate": True,
        "reason": "The debate reached its time limit",
        "code": "time_limit",
        "consensus_level": 0.0,
        "convergence_score": 0.0,
    },
    "pause_limit": {
        "should_terminate": True,
        "reason": "The debate stayed paused longer than its limit",
        "code": "pause_limit",
        "consensus_level": 0.0,
        "convergence_score": 0.0,
    },
}


def limit_command(state: DebateState) -> Optional[Command]:
    """End at the judge once the run's wall-clock deadline has passed.

    The runner puts ``deadline_at`` (ISO 8601) and the reason to name, ``time_limit`` or
    ``pause_limit``, into the termination config. A limit never looks like a crash (DTR-07).
    """
    termination = state["config"].get("termination", {})
    deadline = termination.get("deadline_at")
    if not deadline or datetime.now(timezone.utc) < datetime.fromisoformat(deadline):
        return None
    return _to_judge(dict(LIMIT_ENDS[termination.get("deadline_reason") or "time_limit"]))


def all_muted_command(agents: Dict[str, Any]) -> Command:
    """End at the judge because no seat may speak any more."""
    return _to_judge(
        {
            "should_terminate": True,
            "reason": "All speakers have been muted",
            "code": "all_muted",
            "consensus_level": 0.0,
            "convergence_score": 0.0,
        },
        agents=agents,
    )


def stop_termination_command() -> Command:
    """The one terminate Command every stop path returns.

    Pause-abort, pre-speech stop, ghost-mode stop and post-speech stop all
    end the debate at the judge with the same state; building it here keeps
    the four call sites from drifting apart again.
    """
    return _to_judge(
        {
            "should_terminate": True,
            "reason": "Human requested stop via message gateway",
            "code": "stopped",
            "consensus_level": 0.0,
            "convergence_score": 0.0,
        }
    )
