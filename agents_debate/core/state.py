"""Debate State Management

Define state structures and types during the debate process.

Provides two state systems:
1. Old version: Stance-based state (AgentStance + AgentState) - Backward compatible
2. New version: Persona-based state (AgentStateV2) - Recommended
"""

from typing import TypedDict, List, Dict, Literal, Optional, Any
from enum import Enum
from datetime import datetime


class DebateStage(str, Enum):
    """Debate Stage"""
    INIT = "init"                    # Initialization
    OPENING = "opening"              # Opening statements
    REBUTTAL = "rebuttal"            # Rebuttal
    COUNTER = "counter"              # Counter-rebuttal
    ADDITIONAL = "additional"        # Additional arguments
    CLOSING = "closing"              # Closing statements
    CONCLUDED = "concluded"          # Concluded


# ==================== Old version: Stance-based state ====================

class AgentStance(str, Enum):
    """Agent stance (deprecated, kept for backward compatibility)"""
    SUPPORT = "support"              # Support
    OPPOSE = "oppose"                # Oppose
    NEUTRAL = "neutral"              # Neutral


class MessageRole(str, Enum):
    """Message Role"""
    AGENT = "agent"                  # Agent speaks
    MODERATOR = "moderator"          # Moderator speaks
    SYSTEM = "system"                # System message
    MEMORY = "memory"                # Memory storage confirmation


class DebateMessage(TypedDict):
    """Single debate message"""
    id: str                          # Unique message ID
    timestamp: str                   # Timestamp (ISO format)
    role: MessageRole               # Message role
    agent_name: str                  # Agent name
    agent_stance: Optional[AgentStance]  # Agent stance (compatible with old version)
    content: str                     # Message content
    stage: DebateStage               # Current debate stage
    round_number: int                # Current round
    metadata: Dict[str, Any]         # Additional metadata


class AgentState(TypedDict):
    """Single agent state (old version, stance-based)"""
    name: str                        # Agent name
    stance: AgentStance              # Stance
    role: str                        # Role description
    is_human: bool                   # Whether human participant
    speaks_count: int                # Speaking count
    last_speak_time: Optional[str]   # Last speak time
    is_active: bool                  # Whether active (not muted)


# ==================== New version: Persona-based state ====================

class AgentStateV2(TypedDict):
    """Single participant state (new version, persona-based)"""
    name: str                        # Participant name
    persona: str                     # Persona description
    agent_type: str                  # Participant type (ai/human)
    speaks_count: int                # Speaking count
    last_speak_time: Optional[str]   # Last speak time
    is_active: bool                  # Whether active


class TerminationStatus(TypedDict):
    """Termination Status"""
    should_terminate: bool           # Whether should terminate
    reason: Optional[str]            # Termination reason
    consensus_level: float           # Consensus level (0-1)
    convergence_score: float         # Convergence score (0-1)


class DebateState(TypedDict):
    """Complete debate state"""
    # Basic information
    topic: str                       # Debate topic
    description: Optional[str]       # Detailed topic description

    # Agent information
    agents: Dict[str, AgentState]    # Agent state (name -> AgentState)
    agent_order: List[str]           # Agent speaking order

    # Debate process
    messages: List[DebateMessage]    # All message history
    current_stage: DebateStage       # Current stage
    current_round: int               # Current round (starts from 1)
    current_speaker: Optional[str]   # Current speaker (agent name)

    # Termination conditions
    termination_status: TerminationStatus  # Termination status

    # Shared memory
    memory_investigation_id: Optional[str]  # Investigation ID for agents_memory
    stored_claims: List[Dict[str, Any]]     # Stored claims

    # Metadata
    start_time: str                  # Start time
    config: Dict[str, Any]          # Configuration


def create_initial_state(topic: str, agents: List[Dict[str, Any]],
                        config: Dict[str, Any]) -> DebateState:
    """Create initial debate state (old version, stance-based)"""
    from datetime import datetime
    import uuid

    # Build agent states
    agent_states: Dict[str, AgentState] = {}
    agent_order: List[str] = []

    for i, agent_info in enumerate(agents):
        name = agent_info["name"]
        agent_states[name] = AgentState(
            name=name,
            stance=AgentStance(agent_info.get("stance", "neutral")),
            role=agent_info.get("role", "Participant"),
            is_human=agent_info.get("is_human", False),
            speaks_count=0,
            last_speak_time=None,
            is_active=True
        )
        # Sort by stance: supporters -> neutrals -> opposers
        if agent_info.get("stance") == "support":
            agent_order.insert(0, name)
        elif agent_info.get("stance") == "oppose":
            agent_order.append(name)
        else:
            agent_order.insert(len(agent_order) // 2, name)

    return DebateState(
        topic=topic,
        description=config.get("description"),
        agents=agent_states,
        agent_order=agent_order,
        messages=[],
        current_stage=DebateStage.INIT,
        current_round=0,
        current_speaker=None,
        termination_status=TerminationStatus(
            should_terminate=False,
            reason=None,
            consensus_level=0.0,
            convergence_score=0.0
        ),
        memory_investigation_id=None,
        stored_claims=[],
        start_time=datetime.utcnow().isoformat(),
        config=config
    )


def create_initial_state_v2(topic: str, participants: List[Dict[str, Any]],
                           config: Dict[str, Any]) -> DebateState:
    """Create initial debate state (new version, persona-based)

    Args:
        topic: Debate topic
        participants: Participant list (contains persona, agent_type, etc.)
        config: Configuration

    Returns:
        Initial debate state
    """
    import uuid

    # Build participant states
    agent_states: Dict[str, AgentState] = {}
    agent_order: List[str] = []

    for i, participant in enumerate(participants):
        name = participant["name"]
        persona = participant.get("persona", "Participant")

        # For compatibility with existing DebateState structure, convert to new format
        # But set stance to neutral (no longer used), actually use persona
        agent_states[name] = AgentState(
            name=name,
            stance=AgentStance.NEUTRAL,  # Placeholder, no longer used
            role=persona,  # Store persona in role field
            is_human=participant.get("agent_type") == "human",
            speaks_count=0,
            last_speak_time=None,
            is_active=True
        )

        # Simple sequential order (no longer sort by stance)
        agent_order.append(name)

    return DebateState(
        topic=topic,
        description=config.get("description"),
        agents=agent_states,
        agent_order=agent_order,
        messages=[],
        current_stage=DebateStage.INIT,
        current_round=0,
        current_speaker=None,
        termination_status=TerminationStatus(
            should_terminate=False,
            reason=None,
            consensus_level=0.0,
            convergence_score=0.0
        ),
        memory_investigation_id=None,
        stored_claims=[],
        start_time=datetime.utcnow().isoformat(),
        config=config
    )


def create_message(agent_name: str, content: str, state: DebateState,
                  role: MessageRole = MessageRole.AGENT) -> DebateMessage:
    """Create new message"""
    import uuid
    from datetime import datetime

    agent_state = state["agents"].get(agent_name, {})

    return DebateMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.utcnow().isoformat(),
        role=role,
        agent_name=agent_name,
        agent_stance=agent_state.get("stance"),
        content=content,
        stage=state["current_stage"],
        round_number=state["current_round"],
        metadata={}
    )


def get_debate_history(state: DebateState, max_messages: Optional[int] = None) -> str:
    """Get debate history summary"""
    messages = state["messages"]
    if max_messages:
        messages = messages[-max_messages:]

    if not messages:
        return "(No discussion record yet)"

    history_parts = []
    for msg in messages:
        role_emoji = {
            MessageRole.AGENT: "🗣️",
            MessageRole.MODERATOR: "🎤",
            MessageRole.SYSTEM: "⚙️",
            MessageRole.MEMORY: "💾"
        }.get(msg["role"], "💬")

        agent_info = f" [{msg['agent_name']}]"
        if msg.get("agent_stance"):
            stance_emoji = {
                AgentStance.SUPPORT: "✅",
                AgentStance.OPPOSE: "❌",
                AgentStance.NEUTRAL: "⚪"
            }.get(msg["agent_stance"], "")
            agent_info = f" {stance_emoji} [{msg['agent_name']}]"

        history_parts.append(
            f"{role_emoji}{agent_info}: {msg['content']}"
        )

    return "\n".join(history_parts)


def get_agent_stance_emoji(stance: AgentStance) -> str:
    """Get emoji for stance"""
    return {
        AgentStance.SUPPORT: "✅",
        AgentStance.OPPOSE: "❌",
        AgentStance.NEUTRAL: "⚪"
    }.get(stance, "⚪")
