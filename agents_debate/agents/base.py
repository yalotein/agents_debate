"""Base Agent Class"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union

from agents_debate.core.state import DebateState, Resource
from agents_debate.utils.llm import LLMClient

AgentResponse = Union[str, Tuple[str, List[Resource]]]


class InterruptException(Exception):
    """Exception raised when agent's speech should be interrupted due to @mention"""


class BaseAgent(ABC):
    """Base Agent Class"""

    def __init__(
        self,
        name: str,
        stance: str,
        role: str,
        llm_client: Optional[LLMClient],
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
    ) -> AgentResponse:
        """Generate response

        Returns:
            Either response text, or a (response_text, resources_list) pair.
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
