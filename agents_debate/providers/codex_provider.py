"""Codex Provider (Reserved Interface)

Interface definition for OpenAI Codex Agent Provider.
Implementation to be added.
"""

from typing import Optional, List
from agents_debate.providers.base import AgentProvider, AgentResult


class CodexProvider(AgentProvider):
    """Codex Agent Provider (Reserved)

    TODO: Implement actual Codex call logic.
    """

    def get_name(self) -> str:
        return "Codex"

    def is_available(self) -> bool:
        """Check if Codex is available (reserved)"""
        # TODO: Implement Codex availability check
        return False

    def call_agent(
        self,
        instruction: str,
        system_prompt: Optional[str] = None,
        work_dir: Optional[str] = None
    ) -> AgentResult:
        """Call Codex Agent (reserved)

        TODO: Implement actual Codex call logic.
        """
        return AgentResult(
            success=False,
            result="",
            trajectory=[],
            metadata={},
            error="Codex Provider not yet implemented"
        )

    def get_available_tools(self) -> List[str]:
        """Get available tools for Codex (reserved)"""
        # TODO: Return Codex tool list
        return []
