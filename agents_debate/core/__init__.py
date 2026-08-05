"""Core data structures and configuration"""

from agents_debate.core.state import (
    DebateState, DebateMessage, DebateStage, AgentStance,
    ResourceType, Resource,
    parse_resource_block, extract_resources_from_text,
    format_resource_citation, validate_doi, validate_url
)
from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig

__all__ = [
    "DebateState",
    "DebateMessage",
    "DebateStage",
    "AgentStance",
    "DebateConfig",
    "AgentConfig",
    "TerminationConfig",
    "ResourceType",
    "Resource",
    "parse_resource_block",
    "extract_resources_from_text",
    "format_resource_citation",
    "validate_doi",
    "validate_url",
]
