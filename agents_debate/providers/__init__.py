"""Agent Providers

Provide unified call interface for different Agent systems.
"""

import inspect
from typing import Optional

from agents_debate.providers.base import AgentProvider, AgentResult
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.providers.codex_provider import CodexProvider

__all__ = [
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
}


def create_provider(provider_type: str, **kwargs) -> AgentProvider:
    """Create Provider instance

    Args:
        provider_type: Provider type ("claude_code" or "codex").
        **kwargs: Provider-specific configuration parameters

    Returns:
        Provider instance

    Raises:
        ValueError: Unsupported Provider type
    """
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


def _accepted_keys(provider_class: type[AgentProvider]) -> set[str]:
    return set(inspect.signature(provider_class.__init__).parameters) - {"self"}


def provider_config_for(
    provider_type: str, provider_config: dict, debate_kind: str, model: Optional[str] = None
) -> dict:
    """The debate's shared provider_config cut to what one seat's CLI takes.

    Seats of different kinds share one provider_config, so a key one CLI
    takes and the other does not is dropped for the other. A key no CLI
    takes is an error. The shared ``model`` names a model of the debate's
    own CLI (``debate_kind``), so seats of another kind do not get it.
    ``model`` (the seat's own) overrides the shared one.
    """
    accepted = _accepted_keys(_provider_class(provider_type))
    if provider_type != debate_kind:
        accepted.discard("model")
    known = set().union(*(_accepted_keys(cls) for cls in PROVIDERS.values()))
    unknown = set(provider_config) - known
    if unknown:
        raise ValueError(f"Unknown provider_config keys: {', '.join(sorted(unknown))}")
    config = {key: value for key, value in provider_config.items() if key in accepted}
    if model:
        config["model"] = model
    return config
