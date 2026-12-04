"""Debate State Management

Define state structures and types during the debate process.

Participants are stance-based (AgentStance + AgentState).
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from typing_extensions import NotRequired, Required, TypedDict

from agents_debate.utils.prompt_boundary import format_interrupt_text


class DebateStage(str, Enum):
    """Debate Stage"""

    INIT = "init"  # Initialization
    OPENING = "opening"  # Blind opening statements
    CROSS_EXAM = "cross_exam"  # Questions put to named claims (round 2 of 4 or more)
    REBUTTAL = "rebuttal"  # Rebuttal
    CLOSING = "closing"  # Closing statements
    CONCLUDED = "concluded"  # Concluded


# ==================== Old version: Stance-based state ====================


class AgentStance(str, Enum):
    """Agent stance (deprecated, kept for backward compatibility)"""

    SUPPORT = "support"  # Support
    OPPOSE = "oppose"  # Oppose
    NEUTRAL = "neutral"  # Neutral


class MessageRole(str, Enum):
    """Message Role"""

    AGENT = "agent"  # Agent speaks
    MODERATOR = "moderator"  # Moderator speaks
    SYSTEM = "system"  # System message
    MEMORY = "memory"  # Memory storage confirmation


class ResourceType(str, Enum):
    """Resource citation type"""

    PAPER = "paper"  # Academic paper
    ARTICLE = "article"  # News/article
    BOOK = "book"  # Book
    URL = "url"  # Generic URL
    DATA = "data"  # Dataset
    REPORT = "report"  # Report
    PREPRINT = "preprint"  # Preprint (e.g., arXiv, bioRxiv)
    PATENT = "patent"  # Patent
    CLINICAL_TRIAL = "clinical_trial"  # Clinical trial
    OTHER = "other"  # Other type


class Resource(TypedDict):
    """Resource citation referenced in debate message"""

    type: Required[ResourceType]  # Resource type
    title: Required[str]  # Title
    authors: NotRequired[Optional[List[str]]]  # Authors
    year: NotRequired[Optional[int]]  # Publication year
    journal: NotRequired[Optional[str]]  # Journal name (for papers)
    url: NotRequired[Optional[str]]  # URL/DOI link
    doi: NotRequired[Optional[str]]  # DOI (for papers)
    relevance: NotRequired[Optional[str]]  # How this resource is relevant
    verified: Required[Optional[bool]]  # The URL answered (fetch-level); None: not checked
    format_valid: Required[bool]  # The URL/DOI/ID matches its expected regex shape
    confidence: Required[Optional[float]]  # Source reliability (0-1)


class DebateMessage(TypedDict):
    """Single debate message"""

    id: str  # Unique message ID
    timestamp: str  # Timestamp (ISO format)
    role: MessageRole  # Message role
    agent_name: str  # Agent name
    agent_stance: Optional[AgentStance]  # Agent stance (compatible with old version)
    content: str  # Message content
    stage: DebateStage  # Current debate stage
    round_number: int  # Current round
    metadata: Dict[str, Any]  # Additional metadata
    resources: List[Resource]  # Resources cited in this message


class AgentState(TypedDict):
    """Single agent state (old version, stance-based)"""

    name: str  # Agent name
    stance: AgentStance  # Stance
    role: str  # Role description
    is_human: bool  # Whether human participant
    speaks_count: int  # Speaking count
    last_speak_time: Optional[str]  # Last speak time
    is_active: bool  # Whether active
    consecutive_failures: int  # Consecutive speech failures (circuit breaker)
    circuit_state: Literal["closed", "open", "half_open"]
    circuit_reopen_round: Optional[int]
    footer_code: NotRequired[Optional[str]]  # why its last speech footer was not read
    letter: NotRequired[Optional[str]]  # its seat letter (A to H) in the claim ledger


class TerminationStatus(TypedDict):
    """Termination Status"""

    should_terminate: bool  # Whether should terminate
    reason: Optional[str]  # Termination reason (English, for logs)
    code: NotRequired[str]  # max_rounds / all_muted / stopped: picks the transcript text
    consensus_level: float  # Consensus level (0-1)
    convergence_score: float  # Convergence score (0-1)


class DebateState(TypedDict):
    """Complete debate state"""

    # Basic information
    topic: str  # Debate topic
    description: Optional[str]  # Human decision brief shared with participants

    # Agent information
    agents: Dict[str, AgentState]  # Agent state (name -> AgentState)
    agent_order: List[str]  # Agent speaking order
    original_agent_order: List[str]  # Seat order; each round's rotation starts from it

    # Debate process
    messages: List[DebateMessage]  # All message history
    current_stage: DebateStage  # Current stage
    current_round: int  # Current round (starts from 1)
    current_speaker: Optional[str]  # Current speaker (agent name)

    # Termination conditions
    termination_status: TerminationStatus  # Termination status

    # The claim ledger (protocol/ledger.py): its entries, in order
    ledger: List[Dict[str, Any]]
    early_stop: bool  # the ledger settled early and the debate skipped to its closing round

    stored_claims: List[Dict[str, Any]]  # Stored claims

    # Workspace
    workspace: Optional[Dict[str, Any]]  # Pre-debate background information

    # Metadata
    start_time: str  # Start time
    config: Dict[str, Any]  # Configuration


def create_initial_state(
    topic: str, agents: List[Dict[str, Any]], config: Dict[str, Any]
) -> DebateState:
    """Create initial debate state (old version, stance-based)"""
    from datetime import datetime

    from agents_debate.i18n import tr  # i18n imports utils, which imports this module

    # Build agent states; speaking order is a stable partition of the
    # declared list — supporters, then neutrals, then opposers, each keeping
    # declaration order (insert(0, ...) used to reverse the supporters).
    agent_states: Dict[str, AgentState] = {}
    supporters: List[str] = []
    neutrals: List[str] = []
    opposers: List[str] = []

    for index, agent_info in enumerate(agents):
        name = agent_info["name"]
        agent_states[name] = AgentState(
            letter="ABCDEFGH"[index] if index < 8 else None,  # the ledger knows 8 seats
            name=name,
            stance=AgentStance(agent_info.get("stance", "neutral")),
            role=agent_info.get("role")
            or tr("prompt.default_role", config.get("language") or "en"),
            # A person's seat: the judge keeps a verdict that may quote one out of memory.
            is_human=agent_info.get("provider") == "human",
            speaks_count=0,
            last_speak_time=None,
            is_active=True,
            consecutive_failures=0,
            circuit_state="closed",
            circuit_reopen_round=None,
        )
        stance = agent_info.get("stance", "neutral")
        if stance == "support":
            supporters.append(name)
        elif stance == "oppose":
            opposers.append(name)
        else:
            neutrals.append(name)

    agent_order = supporters + neutrals + opposers

    return DebateState(
        topic=topic,
        description=config.get("description"),
        agents=agent_states,
        agent_order=agent_order,
        original_agent_order=agent_order.copy(),
        messages=[],
        current_stage=DebateStage.INIT,
        current_round=0,
        current_speaker=None,
        termination_status=TerminationStatus(
            should_terminate=False, reason=None, consensus_level=0.0, convergence_score=0.0
        ),
        ledger=[],
        early_stop=False,
        stored_claims=[],
        workspace=config.get("workspace"),
        start_time=datetime.now(timezone.utc).isoformat(),
        config=config,
    )


def create_message(
    agent_name: str,
    content: str,
    state: DebateState,
    role: MessageRole = MessageRole.AGENT,
    resources: Optional[List[Resource]] = None,
) -> DebateMessage:
    """Create new message"""
    import uuid

    agent_state = state["agents"].get(agent_name)

    return DebateMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
        role=role,
        agent_name=agent_name,
        agent_stance=agent_state["stance"] if agent_state else None,
        content=content,
        stage=state["current_stage"],
        round_number=state["current_round"],
        metadata={},
        resources=resources or [],
    )


def append_messages(state: DebateState, *messages: DebateMessage) -> List[DebateMessage]:
    """Return the transcript with messages appended.

    LangGraph nodes replace the ``messages`` key wholesale in their Command
    updates; every node used to spell ``state["messages"] + [...]`` by hand.
    Routing appends through this one helper keeps the copy semantics uniform
    (the incoming list is never mutated in place).
    """
    return list(state["messages"]) + list(messages)


def history_entries(messages: List[DebateMessage]) -> List[str]:
    """One entry per message of the discussion history, as ``get_debate_history`` joins them: a
    message is one entry whatever line breaks its text holds, so a cut by entry never leaves a
    speech in part (I-104)."""
    entries = []
    for msg in messages:
        role_emoji = {
            MessageRole.AGENT: "🗣️",
            MessageRole.MODERATOR: "🎤",
            MessageRole.SYSTEM: "⚙️",
            MessageRole.MEMORY: "💾",
        }.get(msg["role"], "💬")

        agent_info = f" [{msg['agent_name']}]"
        stance = msg.get("agent_stance")
        if stance is not None:
            stance_emoji = {
                AgentStance.SUPPORT: "✅",
                AgentStance.OPPOSE: "❌",
                AgentStance.NEUTRAL: "⚪",
            }.get(stance, "")
            agent_info = f" {stance_emoji} [{msg['agent_name']}]"

        content = msg["content"]
        metadata = msg.get("metadata", {})
        if metadata.get("interrupt"):
            if metadata.get("sender"):  # a room intervention names who said it, inside the fence
                content = f"{metadata['sender']} ({metadata.get('kind', 'comment')}): {content}"
            content = f"[Interrupt] {format_interrupt_text(content)}"
        entries.append(f"{role_emoji}{agent_info}: {content}")
    return entries


def get_debate_history(state: DebateState, max_messages: Optional[int] = None) -> str:
    """The transcript's entries joined by a line break, or its fixed line when there is no message.
    No prompt in the package is built through it: the judge and a debater's ``stage_view`` read
    ``history_entries`` and fence the entries as data where they build their own."""
    messages = state["messages"]
    if max_messages:
        messages = messages[-max_messages:]

    if not messages:
        return "(No discussion record yet)"
    return "\n".join(history_entries(messages))


def silent_seat_letters(
    state: DebateState, log: Optional[List[Dict[str, Any]]] = None
) -> List[str]:
    """Sorted seat letters of debater seats that have no accepted speech yet."""
    spoken_names = {
        msg["agent_name"]
        for msg in state.get("messages") or []
        if msg.get("role") == MessageRole.AGENT
        and not (msg.get("metadata") or {}).get("speech_failed")
    }
    entries = log if log is not None else (state.get("ledger") or [])
    spoken_letters = {
        str(e.get("seat") or e.get("from"))
        for e in entries
        if e.get("type") in ("claim.added", "reply.added", "question.added", "question.answered")
        and (e.get("seat") or e.get("from")) not in (None, "room")
    }
    silent = [
        str(seat["letter"])
        for name, seat in (state.get("agents") or {}).items()
        if seat.get("letter")
        and seat.get("speaks_count", 0) == 0
        and name not in spoken_names
        and seat["letter"] not in spoken_letters
    ]
    return sorted(silent)


def get_agent_stance_emoji(stance: AgentStance) -> str:
    """Get emoji for stance"""
    return {AgentStance.SUPPORT: "✅", AgentStance.OPPOSE: "❌", AgentStance.NEUTRAL: "⚪"}.get(
        stance, "⚪"
    )
