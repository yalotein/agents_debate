"""Structured Debate Agent

Debate agent that uses structured output format (YAML/TOML/JSON)
with "conclusion-first" approach.
"""

from typing import Optional

from agents_debate.agents.debate_agent import DebateAgent
from agents_debate.core.state import DebateState


class StructuredDebateAgent(DebateAgent):
    """Structured Debate Agent

    Debate agent using structured output format (YAML/TOML/JSON)
    with "conclusion-first" approach.
    """

    def __init__(
        self,
        name: str,
        stance: str,
        role: str,
        llm_client,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        research_storage=None,
        enable_research: bool = True,
        structured_format: str = "yaml",  # yaml | toml | json
        parse_output: bool = True,  # Whether to parse and convert to readable text
    ):
        """Initialize structured debate agent

        Args:
            name: Agent name
            stance: Stance
            role: Role
            llm_client: LLM client
            temperature: Temperature
            system_prompt: System prompt
            research_storage: Research storage
            enable_research: Whether to enable research
            structured_format: Structured format type
            parse_output: Whether to parse output to readable text
        """
        super().__init__(
            name=name,
            stance=stance,
            role=role,
            llm_client=llm_client,
            temperature=temperature,
            system_prompt=system_prompt,
            research_storage=research_storage,
            enable_research=enable_research,
        )

        self.structured_format = structured_format
        self.parse_output = parse_output

    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None,
        extra_context: Optional[str] = None,
    ) -> str:
        """Generate structured debate response

        Args:
            state: Current debate state
            memory_context: Memory context

        Returns:
            Generated response (may be parsed readable text or raw structured text)
        """
        # Import structured prompt module
        from agents_debate.prompts.structured import (
            format_structured_output,
            get_structured_prompt,
            parse_structured_response,
        )

        topic = state["topic"]
        description = state.get("description", "")
        stage = state["current_stage"].value

        # === RESEARCH PHASE ===
        research_summary = None
        if self.enable_research and stage in ["opening", "rebuttal", "counter"]:
            research_summary = self._conduct_research(topic, state, state["current_stage"])

        # Get history and opponent statement
        from agents_debate.core.state import get_debate_history

        history = get_debate_history(state, max_messages=10)
        opponent_statement = self._get_opponent_statement(state)

        # Add context
        if research_summary:
            history += f"\n\n[My Research]\n{research_summary}"
        if memory_context:
            history += f"\n\n[Shared Memory]\n{memory_context}"

        # === STRUCTURED PROMPT ===
        # Use structured prompt
        structured_prompt = get_structured_prompt(stage, self.structured_format)

        # Build full prompt
        if stage == "opening":
            full_prompt = f"""Topic: {topic}
Description: {description}

Your stance: {self._get_stance_description()}
Your role: {self.role}

{structured_prompt}

Please provide your opening statement in the structured format above."""

        elif stage in ["rebuttal", "counter"]:
            full_prompt = f"""Topic: {topic}

Opponent's statement:
{opponent_statement}

Your stance: {self._get_stance_description()}

Recent debate history:
{history}

{structured_prompt}

Please provide your rebuttal in the structured format above."""

        elif stage == "additional":
            full_prompt = f"""Topic: {topic}

Your stance: {self._get_stance_description()}

Recent debate history:
{history}

{structured_prompt}

Please provide your additional arguments in the structured format above."""

        elif stage == "closing":
            full_prompt = f"""Topic: {topic}

Your stance: {self._get_stance_description()}

Full debate history:
{history}

{structured_prompt}

Please provide your closing statement in the structured format above."""

        else:
            full_prompt = f"Topic: {topic}\n\n{structured_prompt}\n\nPlease share your opinion in the structured format above."

        # Generate structured response
        response = self.llm_client.generate(
            prompt=full_prompt,
            system_prompt=self.system_prompt
            or "You are a debate expert. Always respond in the requested structured format.",
            temperature=self.temperature,
        )

        raw_response = response.strip()

        # === PARSE AND FORMAT ===
        if self.parse_output:
            # Try to parse structured output
            parsed = parse_structured_response(raw_response, self.structured_format)

            if parsed:
                # Convert to readable text
                formatted = format_structured_output(parsed, format_type="readable")

                # Also save raw structured data to research_storage (if available)
                if self.research_storage:
                    from agents_debate.utils.research import ResearchReport

                    report = ResearchReport(
                        topic=topic,
                        researcher=self.name,
                        stance=self.stance,
                        debate_round=state.get("current_round", 1),
                        preliminary_conclusion=parsed.get("conclusion", {}).get("statement"),
                        raw_notes=raw_response,
                    )
                    # Store structured data as findings
                    for arg in parsed.get("arguments", []):
                        report.key_findings.append(
                            {
                                "finding": arg.get("point"),
                                "confidence": parsed.get("conclusion", {}).get("confidence", 0.7),
                                "evidence": arg.get("evidence", []),
                            }
                        )
                    self.research_storage.store_report(report)

                return formatted
            else:
                # Parsing failed, return raw response
                print(f"Warning: Failed to parse structured response from {self.name}")
                return raw_response
        else:
            # Don't parse, return raw structured text directly
            return raw_response
