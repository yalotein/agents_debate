"""Structured Debate Agent

Debate agent that uses structured output format (YAML/TOML/JSON)
with "conclusion-first" approach.
"""

import logging
from typing import Optional

from agents_debate.agents.debate_agent import DebateAgent
from agents_debate.core.state import DebateState
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.prompt_boundary import (
    decision_brief_block,
    external_input_block,
    mention_context_block,
    persona_context_block,
)

logger = logging.getLogger(__name__)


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
        description = state.get("description") or ""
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
            full_prompt = f"""Topic: {external_input_block(topic)}

Your stance: {self._get_stance_description()}
Your role context:
{persona_context_block(self.role)}

{structured_prompt}

Please provide your opening statement in the structured format above."""

        elif stage in ["rebuttal", "counter"]:
            full_prompt = f"""Topic: {external_input_block(topic)}

Opponent's statement:
{external_input_block(opponent_statement)}

Your stance: {self._get_stance_description()}

Recent debate history:
{external_input_block(history)}

{structured_prompt}

Please provide your rebuttal in the structured format above."""

        elif stage == "additional":
            full_prompt = f"""Topic: {external_input_block(topic)}

Your stance: {self._get_stance_description()}

Recent debate history:
{external_input_block(history)}

{structured_prompt}

Please provide your additional arguments in the structured format above."""

        elif stage == "closing":
            full_prompt = f"""Topic: {external_input_block(topic)}

Your stance: {self._get_stance_description()}

Full debate history:
{external_input_block(history)}

{structured_prompt}

Please provide your closing statement in the structured format above."""

        else:
            full_prompt = f"Topic: {external_input_block(topic)}\n\n{structured_prompt}\n\nPlease share your opinion in the structured format above."

        full_prompt += (
            "\n\n## Human decision brief\n"
            + (decision_brief_block(description) if description else "(No decision brief supplied)")
            + "\nWhen supplied, use its decision goal, constraints, priorities, and requested output to focus "
            "your analysis. Verify factual claims in the brief instead of assuming they are true."
        )

        if extra_context:
            full_prompt += "\n\n" + mention_context_block(extra_context)

        # Generate structured response
        if self.llm_client is None:
            raise RuntimeError(
                "StructuredDebateAgent requires an LLM client to generate a response"
            )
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
                    from agents_debate.utils.research import (
                        Evidence,
                        EvidenceType,
                        ResearchFinding,
                        ResearchReport,
                    )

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
                            ResearchFinding(
                                finding=str(arg.get("point", "")),
                                confidence=float(
                                    parsed.get("conclusion", {}).get("confidence", 0.7)
                                ),
                                evidence=[
                                    Evidence(
                                        type=EvidenceType.FACTUAL,
                                        content=str(evidence),
                                        source="structured debate response",
                                    )
                                    for evidence in arg.get("evidence", [])
                                ],
                            )
                        )
                    self.research_storage.store_report(report)

                return formatted
            else:
                # Parsing failed, return raw response
                print("Warning: Failed to parse structured response; details omitted")
                log_failure(logger, "Structured response parse failed", "no structure found")
                return raw_response
        else:
            # Don't parse, return raw structured text directly
            return raw_response
