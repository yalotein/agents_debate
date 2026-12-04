"""Agent Providers

Provide unified call interface for different Agent systems.
"""

import inspect
from typing import Optional

from agents_debate.providers.a2a import A2AProvider
from agents_debate.providers.base import AgentProvider, AgentResult
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.providers.codex_provider import CodexProvider

__all__ = [
    "A2AProvider",
    "AgentProvider",
    "AgentResult",
    "ClaudeCodeProvider",
    "CodexProvider",
    "PROVIDERS",
    "provider_config_for",
    "provider_kind",
]

PROVIDERS: dict[str, type[AgentProvider]] = {
    "claude_code": ClaudeCodeProvider,
    "codex": CodexProvider,
    "a2a": A2AProvider,  # bound to its registered agent by the runner
}


def create_provider(provider_type: str, **kwargs) -> AgentProvider:
    """Create Provider instance

    Args:
        provider_type: Provider type ("claude_code", "codex" or "a2a").
        **kwargs: Provider-specific configuration parameters

    Returns:
        Provider instance

    Raises:
        ValueError: Unsupported Provider type, or a key outside DEBATE_CONFIG_KEYS: tools,
            permissions and binary paths never come from a caller's config (F11, NEW-142)
    """
    _refuse_unknown(kwargs)
    return _provider_class(provider_type)(**kwargs)


def _provider_class(provider_type: str) -> type[AgentProvider]:
    provider_class = PROVIDERS.get(provider_type)
    if provider_class is None:
        raise ValueError(
            f"Unsupported Provider type: {provider_type}. "
            f"Available: {', '.join(PROVIDERS.keys())}"
        )
    return provider_class


def provider_kind(provider: object) -> Optional[str]:
    """The PROVIDERS key of a provider instance, or None for anything else."""
    return next((kind for kind, cls in PROVIDERS.items() if isinstance(provider, cls)), None)


#: What a per-debate or per-seat config may set (reviewer F11). Binary paths,
#: tools and permissions come only from the operator's process, never from a debate.
DEBATE_CONFIG_KEYS = frozenset({"model", "web_search", "timeout"})


def _refuse_unknown(provider_config: dict) -> None:
    unknown = set(provider_config) - DEBATE_CONFIG_KEYS
    if unknown:
        raise ValueError(
            f"Unknown provider_config keys: {', '.join(sorted(unknown))} "
            f"(a debate may set only {', '.join(sorted(DEBATE_CONFIG_KEYS))})"
        )


def _accepted_keys(provider_class: type[AgentProvider]) -> set[str]:
    return set(inspect.signature(provider_class.__init__).parameters) & DEBATE_CONFIG_KEYS


def provider_config_for(
    provider_type: str, provider_config: dict, debate_kind: str, model: Optional[str] = None
) -> dict:
    """The debate's shared provider_config cut to what one seat's CLI takes.

    Seats of different kinds share one provider_config, so a key one CLI
    takes and the other does not is dropped for the other. A key outside
    DEBATE_CONFIG_KEYS is an error. The shared ``model`` names a model of the debate's
    own CLI (``debate_kind``), so seats of another kind do not get it.
    ``model`` (the seat's own) overrides the shared one.
    """
    accepted = _accepted_keys(_provider_class(provider_type))
    if provider_type != debate_kind:
        accepted.discard("model")
    _refuse_unknown(provider_config)
    config = {key: value for key, value in provider_config.items() if key in accepted}
    if model:
        config["model"] = model
    return config
