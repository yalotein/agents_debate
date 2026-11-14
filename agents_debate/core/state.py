"""Debate State Management

Define state structures and types during the debate process.

Provides two state systems:
1. Old version: Stance-based state (AgentStance + AgentState) - Backward compatible
2. New version: Persona-based state (AgentStateV2) - Recommended
"""

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from typing_extensions import NotRequired, Required, TypedDict


class DebateStage(str, Enum):
    """Debate Stage"""

    INIT = "init"  # Initialization
    OPENING = "opening"  # Opening statements
    REBUTTAL = "rebuttal"  # Rebuttal
    COUNTER = "counter"  # Counter-rebuttal
    ADDITIONAL = "additional"  # Additional arguments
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
    verified: Required[bool]  # Existence checked (fetch-level); never implied by shape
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


# ==================== New version: Persona-based state ====================


class AgentStateV2(TypedDict):
    """Single participant state (new version, persona-based)"""

    name: str  # Participant name
    persona: str  # Persona description
    agent_type: str  # Participant type (ai/human)
    speaks_count: int  # Speaking count
    last_speak_time: Optional[str]  # Last speak time
    is_active: bool  # Whether active
    consecutive_failures: int  # Consecutive speech failures (circuit breaker)


class TerminationStatus(TypedDict):
    """Termination Status"""

    should_terminate: bool  # Whether should terminate
    reason: Optional[str]  # Termination reason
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
    original_agent_order: List[str]  # Initial agent order (for shuffle reference)
    shuffle_history: List[Dict[str, Any]]  # Track order changes per round

    # Debate process
    messages: List[DebateMessage]  # All message history
    current_stage: DebateStage  # Current stage
    current_round: int  # Current round (starts from 1)
    current_speaker: Optional[str]  # Current speaker (agent name)

    # Termination conditions
    termination_status: TerminationStatus  # Termination status

    # Shared memory
    memory_investigation_id: Optional[str]  # Investigation ID for agents_memory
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

    # Build agent states; speaking order is a stable partition of the
    # declared list — supporters, then neutrals, then opposers, each keeping
    # declaration order (insert(0, ...) used to reverse the supporters).
    agent_states: Dict[str, AgentState] = {}
    supporters: List[str] = []
    neutrals: List[str] = []
    opposers: List[str] = []

    for agent_info in agents:
        name = agent_info["name"]
        agent_states[name] = AgentState(
            name=name,
            stance=AgentStance(agent_info.get("stance", "neutral")),
            role=agent_info.get("role", "Participant"),
            is_human=agent_info.get("is_human", False),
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
        shuffle_history=[],
        messages=[],
        current_stage=DebateStage.INIT,
        current_round=0,
        current_speaker=None,
        termination_status=TerminationStatus(
            should_terminate=False, reason=None, consensus_level=0.0, convergence_score=0.0
        ),
        memory_investigation_id=None,
        stored_claims=[],
        workspace=config.get("workspace"),
        start_time=datetime.now(timezone.utc).isoformat(),
        config=config,
    )


def create_initial_state_v2(
    topic: str, participants: List[Dict[str, Any]], config: Dict[str, Any]
) -> DebateState:
    """Create initial debate state (new version, persona-based)

    Args:
        topic: Debate topic
        participants: Participant list (contains persona, agent_type, etc.)
        config: Configuration

    Returns:
        Initial debate state
    """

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
            is_active=True,
            consecutive_failures=0,
            circuit_state="closed",
            circuit_reopen_round=None,
        )

        # Simple sequential order (no longer sort by stance)
        agent_order.append(name)

    return DebateState(
        topic=topic,
        description=config.get("description"),
        agents=agent_states,
        agent_order=agent_order,
        original_agent_order=agent_order.copy(),
        shuffle_history=[],
        messages=[],
        current_stage=DebateStage.INIT,
        current_round=0,
        current_speaker=None,
        termination_status=TerminationStatus(
            should_terminate=False, reason=None, consensus_level=0.0, convergence_score=0.0
        ),
        memory_investigation_id=None,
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

        history_parts.append(f"{role_emoji}{agent_info}: {msg['content']}")

    return "\n".join(history_parts)


def get_agent_stance_emoji(stance: AgentStance) -> str:
    """Get emoji for stance"""
    return {AgentStance.SUPPORT: "✅", AgentStance.OPPOSE: "❌", AgentStance.NEUTRAL: "⚪"}.get(
        stance, "⚪"
    )


# ==================== Resource Utilities ====================


def validate_doi(doi: str) -> bool:
    """Validate DOI format"""
    if not doi:
        return False
    # DOI pattern: starts with 10. followed by publisher ID and content
    doi_pattern = r"^10\.\d{4,9}/[^\s]+$"
    return bool(re.match(doi_pattern, doi.strip()))


def validate_url(url: str) -> bool:
    """Validate URL format"""
    if not url:
        return False
    url_pattern = r"^https?://[^\s]+$"
    return bool(re.match(url_pattern, url.strip()))


def extract_resources_from_text(text: str) -> List[Resource]:
    """Extract resource citations from text content

    Looks for patterns like:
    - [Author et al., Year, Journal]
    - (DOI: 10.xxx/xxx)
    - https://arxiv.org/abs/xxx
    - PMID: xxxxxxx

    Args:
        text: Text content to parse

    Returns:
        List of Resource objects
    """
    resources = []

    # Pattern 1: DOI pattern
    doi_pattern = r"(?:DOI|doi):\s*(10\.\d{4,9}/[^\s,;\)]+)"
    for match in re.finditer(doi_pattern, text):
        doi = match.group(1)
        resources.append(
            Resource(
                type=ResourceType.PAPER,
                title="Paper with DOI",
                url=f"https://doi.org/{doi}",
                doi=doi,
                verified=False,  # extraction claims no existence; the M5.2 checker may set it later
                format_valid=validate_doi(doi),
                confidence=0.8,
            )
        )

    # Pattern 2: ArXiv preprint
    arxiv_pattern = r"(?:https?://)?arxiv\.org/abs/(\d+\.\d+)"
    for match in re.finditer(arxiv_pattern, text):
        arxiv_id = match.group(1)
        resources.append(
            Resource(
                type=ResourceType.PREPRINT,
                title=f"arXiv preprint {arxiv_id}",
                url=f"https://arxiv.org/abs/{arxiv_id}",
                verified=False,
                format_valid=True,
                confidence=0.7,
            )
        )

    # Pattern 3: PMID
    pmid_pattern = r"(?:PMID|pmid):\s*(\d+)"
    for match in re.finditer(pmid_pattern, text):
        pmid = match.group(1)
        resources.append(
            Resource(
                type=ResourceType.ARTICLE,
                title=f"PubMed article {pmid}",
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}",
                verified=False,
                format_valid=True,
                confidence=0.8,
            )
        )

    # Pattern 4: Clinical trial (NCT number)
    trial_pattern = r"(?:NCT|nct)(\d{8})"
    for match in re.finditer(trial_pattern, text):
        nct_id = f"NCT{match.group(1)}"
        resources.append(
            Resource(
                type=ResourceType.CLINICAL_TRIAL,
                title=f"Clinical Trial {nct_id}",
                url=f"https://clinicaltrials.gov/ct2/show/{nct_id}",
                verified=False,
                format_valid=True,
                confidence=0.8,
            )
        )

    # Pattern 5: HTTP/HTTPS URLs (general)
    url_pattern = r"https?://[^\s,;\)]+(?:\.[a-z]{2,})(?:/[^\s,;\)]*)?"
    for match in re.finditer(url_pattern, text):
        url = match.group(0)
        # Skip if already captured by other patterns
        if any(r.get("url") == url for r in resources):
            continue
        resources.append(
            Resource(
                type=ResourceType.URL,
                title=url,
                url=url,
                verified=False,
                format_valid=validate_url(url),
                confidence=0.6,
            )
        )

    return resources


def parse_resource_block(block: str) -> Resource:
    """Parse a structured resource block

    Expected format:
    ```
    Type: paper
    Title: IL11 inhibition reverses aging
    Authors: Cook et al.
    Year: 2024
    Journal: Nature
    DOI: 10.1038/s41586-024-12345-6
    Relevance: Core evidence
    ```

    Args:
        block: Resource block text

    Returns:
        Resource object
    """
    lines = block.strip().split("\n")
    data = {}

    for line in lines:
        if ":" in line:
            key, value = line.split(":", 1)
            data[key.strip().lower()] = value.strip()

    # Determine resource type
    type_str = data.get("type", "paper").lower()
    type_map = {
        "paper": ResourceType.PAPER,
        "article": ResourceType.ARTICLE,
        "book": ResourceType.BOOK,
        "url": ResourceType.URL,
        "data": ResourceType.DATA,
        "report": ResourceType.REPORT,
        "preprint": ResourceType.PREPRINT,
        "patent": ResourceType.PATENT,
        "clinical_trial": ResourceType.CLINICAL_TRIAL,
        "clinical trial": ResourceType.CLINICAL_TRIAL,
        "clinical": ResourceType.CLINICAL_TRIAL,
        "trial": ResourceType.CLINICAL_TRIAL,
    }
    resource_type = type_map.get(type_str, ResourceType.OTHER)

    # Parse authors if present
    authors = None
    if "authors" in data:
        authors = [a.strip() for a in data["authors"].split(",")]

    # Parse year
    year = None
    if "year" in data:
        try:
            year = int(data["year"])
        except ValueError:
            pass

    # Get DOI or URL
    doi = data.get("doi")
    url = data.get("url") or data.get("link")
    if doi and not url:
        url = f"https://doi.org/{doi}"

    # Shape-check only; existence is never claimed without a fetch. DOI is
    # the stronger identifier: when present it decides, so a malformed DOI is
    # not laundered by the fallback https://doi.org/ URL being well-formed.
    if doi:
        format_valid = validate_doi(doi)
    elif url:
        format_valid = validate_url(url)
    else:
        format_valid = False

    return Resource(
        type=resource_type,
        title=data.get("title", "Untitled"),
        authors=authors,
        year=year,
        journal=data.get("journal") or data.get("publication"),
        url=url,
        doi=doi,
        relevance=data.get("relevance") or data.get("description") or data.get("snippet"),
        verified=False,
        format_valid=format_valid,
        confidence=0.8,  # Default confidence for explicitly provided resources
    )


def format_resource_citation(resource: Resource) -> str:
    """Format resource as citation text

    Args:
        resource: Resource object

    Returns:
        Formatted citation string
    """
    parts = []

    # Authors
    authors = resource.get("authors")
    if authors:
        authors_str = ", ".join(authors[:3])  # Limit to 3 authors
        if len(authors) > 3:
            authors_str += " et al."
        parts.append(authors_str)

    # Year
    if resource.get("year"):
        parts.append(f"({resource['year']})")

    # Title
    if resource.get("title"):
        parts.append(f'"{resource["title"]}"')

    # Journal for papers
    journal = resource.get("journal")
    if journal and resource.get("type") == ResourceType.PAPER:
        parts.append(journal)

    # URL or DOI
    if resource.get("doi"):
        parts.append(f"DOI: {resource['doi']}")
    elif resource.get("url"):
        parts.append(f"URL: {resource['url']}")

    return ". ".join(parts) if parts else "Unknown resource"
