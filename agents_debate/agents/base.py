"""Base Agent Class"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from agents_debate.core.state import DebateState, Resource
from agents_debate.utils.llm import LLMClient


class BaseAgent(ABC):
    """Base Agent Class"""

    def __init__(
        self,
        name: str,
        stance: str,
        role: str,
        llm_client: LLMClient,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
    ):
        self.name = name
        self.stance = stance
        self.role = role
        self.llm_client = llm_client
        self.temperature = temperature
        self.system_prompt = system_prompt

    @abstractmethod
    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None,
        extra_context: Optional[str] = None,
    ) -> Tuple[str, List[Resource]]:
        """Generate response

        Returns:
            Tuple of (response_text, resources_list)
        """

    def get_description(self) -> str:
        """Get agent description"""
        return f"{self.role} ({self.stance})"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "stance": self.stance,
            "role": self.role,
            "temperature": self.temperature,
        }
