"""Core data structures and configuration"""

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    TerminationConfig,
)
from agents_debate.core.state import (
    AgentStance,
    DebateMessage,
    DebateStage,
    DebateState,
    Resource,
    ResourceType,
    extract_resources_from_text,
    format_resource_citation,
    parse_resource_block,
    validate_doi,
    validate_url,
)

__all__ = [
    "AgentConfig",
    "AgentStance",
    "DebateConfig",
    "DebateMessage",
    "DebateStage",
    "DebateState",
    "Resource",
    "ResourceType",
    "TerminationConfig",
    "extract_resources_from_text",
    "format_resource_citation",
    "parse_resource_block",
    "validate_doi",
    "validate_url",
]
