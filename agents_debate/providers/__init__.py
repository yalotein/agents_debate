"""Agent Providers

Provide unified call interface for different Agent systems.
"""

from agents_debate.providers.base import AgentProvider, AgentResult
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.providers.codex_provider import CodexProvider

__all__ = [
    "AgentProvider",
    "AgentResult",
    "ClaudeCodeProvider",
    "CodexProvider",
]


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
    providers: dict[str, type[AgentProvider]] = {
        "claude_code": ClaudeCodeProvider,
        "codex": CodexProvider,
    }

    provider_class = providers.get(provider_type)
    if provider_class is None:
        raise ValueError(
            f"Unsupported Provider type: {provider_type}. "
            f"Available: {', '.join(providers.keys())}"
        )

    return provider_class(**kwargs)
