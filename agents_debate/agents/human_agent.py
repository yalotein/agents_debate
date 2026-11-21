"""Human Participant Agent

Allows humans to participate in debates through interactive input.
Supports both the new persona-based system and the old stance-based system.
"""

from typing import List, Optional, Tuple

from agents_debate.core.state import DebateState, Resource, get_debate_history
from agents_debate.i18n import tr
from agents_debate.utils.display import print_info, print_warning


class HumanAgent:
    """Human Participant Agent

    Humans participate in debates through command-line input instead of using LLM to generate responses.
    """

    def __init__(
        self,
        name: str,
        persona: Optional[str] = None,
        stance: Optional[str] = None,
        role: Optional[str] = None,
        system_prompt: Optional[str] = None,
        language: Optional[str] = None,
    ):
        """Initialize human participant

        Args:
            name: Participant name
            persona: Persona description (new version, recommended)
            stance: Stance (old version, deprecated)
            role: Role/stance description
            system_prompt: Custom prompt
            language: Debate language for the fallback role (``en``/``zh``)
        """
        self.name = name
        self.persona: Optional[str]
        self.stance: Optional[str]
        self.role: str

        # New version: use persona
        if persona:
            self.persona = persona
            self.role = persona
            self.stance = None
        # Old version: use stance
        elif stance:
            self.stance = stance
            self.role = role or tr("prompt.default_role", language or "en")
            self.persona = None
        else:
            # Default
            self.persona = tr("prompt.default_role", language or "en")
            self.role = self.persona
            self.stance = None

        self.system_prompt = system_prompt

    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None,
        extra_context: Optional[str] = None,
    ) -> Tuple[str, List[Resource]]:
        """Get human input

        Display current debate state and prompt, wait for human input response.

        Returns:
            Tuple of (response_text, resources_list)
        """
        topic = state["topic"]
        current_round = state["current_round"]
        history = get_debate_history(state, max_messages=5)

        # Print prompt information
        print()
        print_info("🗣️ It's your turn to speak!")
        print(f"  Topic: {topic}")
        if state.get("description"):
            print("  Human decision brief:")
            print(f"  {state['description']}")

        if self.persona:
            print(f"  Persona: {self.persona}")
        elif self.stance:
            stance_desc = {"support": "Support", "oppose": "Oppose", "neutral": "Neutral"}.get(
                self.stance, self.stance
            )
            print(f"  Stance: {stance_desc}")

        print(f"  Current round: {current_round}")
        print()

        # Display system prompt (if any)
        if self.system_prompt:
            print_info("A custom system prompt is configured (content omitted)")
            print()

        # Display recent debate history
        if history:
            print("Recent discussion:")
            for line in history.split("\n")[-6:]:
                print(f"  {line}")
            print()

        # Get human input
        try:
            user_input = input(
                f"[{self.name}] Please enter your statement (enter 'skip' to skip): "
            ).strip()

            # Allow skipping
            if user_input.lower() in ["skip", "", ""]:
                return "(Chose to skip this turn)", []

            # Human input doesn't have structured resources, return empty list
            return user_input, []

        except (EOFError, KeyboardInterrupt):
            print_warning("\nInterrupt detected, will skip this turn")
            return "(Skipped this turn due to interrupt)", []

    def get_description(self) -> str:
        """Get participant description"""
        human_marker = "👤 "
        if self.persona:
            return f"{human_marker}{self.name} ({self.persona})"
        return f"{human_marker}{self.role}"

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "persona": self.persona,
            "stance": self.stance,
            "role": self.role,
            "is_human": True,
        }
