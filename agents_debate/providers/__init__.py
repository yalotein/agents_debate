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
        provider_type: Provider type. Only "claude_code" is implemented.
        **kwargs: Provider-specific configuration parameters

    Returns:
        Provider instance

    Raises:
        ValueError: Unsupported Provider type
    """
    # "codex" was registered here while CodexProvider was a stub whose
    # call_agent always failed, so provider_type="codex" built a debate that
    # could not speak. It is refused until the provider is implemented; the
    # class stays importable for whoever writes it.
    providers = {
        "claude_code": ClaudeCodeProvider,
    }

    provider_class = providers.get(provider_type)
    if provider_class is None:
        if provider_type == "codex":
            raise ValueError(
                "Codex provider is not implemented: CodexProvider.call_agent is a stub. "
                "Use provider_type='claude_code'."
            )
        raise ValueError(
            f"Unsupported Provider type: {provider_type}. "
            f"Available: {', '.join(providers.keys())}"
        )

    return provider_class(**kwargs)
