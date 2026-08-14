"""Debate Agent Implementation

⚠️  DEPRECATION NOTICE FOR DEBATE PARTICIPANTS:
===============================================
This agent uses direct LLM API calls and is NOT suitable for use as a debate participant.

For debate participants, you MUST use:
- FeishuProviderAgent (with provider_type="claude_code" or "codex")
- ProviderAgent (for non-Feishu scenarios)

See docs/architecture/agent_selection.md for details.

This agent may still be used for:
- Testing and development
- Non-participant roles
- Legacy code migration
"""

import warnings

from typing import Optional, Tuple, List
from agents_debate.agents.base import BaseAgent
from agents_debate.core.state import (
    DebateState, get_debate_history, Resource,
    parse_resource_block, extract_resources_from_text
)
from agents_debate.prompts import get_system_prompt, get_prompt_template


class DebateAgent(BaseAgent):
    """Standard Debate Agent with Research Capability

    ⚠️  DEPRECATED for debate participants:
    This agent uses direct LLM API calls without proper tool access.
    Use FeishuProviderAgent or ProviderAgent instead.
    See docs/architecture/agent_selection.md
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Issue deprecation warning
        warnings.warn(
            "DebateAgent uses direct LLM API calls. For debate participants, "
            "use FeishuProviderAgent or ProviderAgent instead. "
            "See docs/architecture/agent_selection.md",
            DeprecationWarning,
            stacklevel=2
        )

    def __init__(
        self,
        name: str,
        stance: str,
        role: str,
        llm_client,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        research_storage=None,
        enable_research: bool = True
    ):
        super().__init__(name, stance, role, llm_client, temperature, system_prompt)

        # Research capability
        self.research_storage = research_storage
        self.enable_research = enable_research

        # Use default system prompt (if not provided)
        if not self.system_prompt:
            self.system_prompt = get_system_prompt(stance)

    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None
    ) -> Tuple[str, List[Resource]]:
        """Generate response

        Args:
            state: Current debate state
            memory_context: Optional memory context from shared memory

        Returns:
            Tuple of (response_text, resources_list)
        """
        topic = state["topic"]
        description = state.get("description", "")
        stage = state["current_stage"]
        history = get_debate_history(state, max_messages=10)

        # === RESEARCH PHASE ===
        # Generate research report before making argument (if enabled)
        research_summary = None
        if self.enable_research and stage.value in ["opening", "rebuttal", "counter"]:
            research_summary = self._conduct_research(topic, state, stage)

        # Get opponent's last statement
        opponent_statement = self._get_opponent_statement(state)

        # Append research and memory context to history if available
        if research_summary:
            history += f"\n\n[My Research]\n{research_summary}"

        if memory_context:
            history += f"\n\n[Shared Memory]\n{memory_context}"

        # Build prompt
        if stage.value == "opening":
            prompt = get_prompt_template("opening").format(
                topic=topic,
                description=description,
                stance=self._get_stance_description(),
                role=self.role
            )
        elif stage.value in ["rebuttal", "counter"]:
            prompt = get_prompt_template("rebuttal").format(
                topic=topic,
                opponent_statement=opponent_statement,
                stance=self._get_stance_description(),
                history=history
            )
        elif stage.value == "additional":
            prompt = get_prompt_template("additional").format(
                topic=topic,
                stance=self._get_stance_description(),
                history=history
            )
        elif stage.value == "closing":
            prompt = get_prompt_template("closing").format(
                topic=topic,
                stance=self._get_stance_description(),
                history=history
            )
        else:
            prompt = f"Please share your opinion on the topic '{topic}'."

        # Generate response
        response = self.llm_client.generate(
            prompt=prompt,
            system_prompt=self.system_prompt,
            temperature=self.temperature
        )

        # Extract resources from response
        resources = self._extract_resources(response)

        return response.strip(), resources

    def _get_stance_description(self) -> str:
        """Get stance description"""
        descriptions = {
            "support": "Support",
            "oppose": "Oppose",
            "neutral": "Neutral"
        }
        return descriptions.get(self.stance, self.stance)

    def _get_opponent_statement(self, state: DebateState) -> str:
        """Get opponent's last statement"""
        messages = state.get("messages", [])

        # Find the most recent message not from self
        for msg in reversed(messages):
            if msg.get("agent_name") != self.name:
                return msg.get("content", "")

        return "(No opponent statement yet)"

    def _conduct_research(self, topic: str, state: DebateState, stage) -> Optional[str]:
        """Conduct research before making argument

        Args:
            topic: Debate topic
            state: Current debate state
            stage: Current debate stage

        Returns:
            Research summary text
        """
        if not self.research_storage:
            return None

        try:
            from agents_debate.utils.research import (
                ResearchReport, ResearchFinding, Evidence,
                ResearchStage, EvidenceType
            )

            # Generate research prompt
            research_prompt = f"""You are {self.name}, a {self.role} with a {self.stance} stance.

Topic: {topic}

Current Stage: {stage.value}

Please conduct a quick research analysis. Provide:
1. Key findings (2-3 points)
2. Evidence for each finding (with sources)
3. Preliminary conclusion

Format your response as:
**Finding 1:** [content]
*Evidence:* [evidence with source]
*Confidence:* [0-100]

**Finding 2:** [content]
...

**Conclusion:** [Your preliminary stance on this topic]"""

            # Call LLM for research
            research_response = self.llm_client.generate(
                prompt=research_prompt,
                system_prompt="You are a research analyst. Provide structured research findings.",
                temperature=0.5
            )

            # Parse response and create ResearchReport
            report = ResearchReport(
                topic=topic,
                researcher=self.name,
                stance=self.stance,
                debate_round=state.get("current_round", 1),
                raw_notes=research_response
            )

            # Simple parsing of research response
            # In production, use structured output
            findings = self._parse_research_response(research_response)
            report.key_findings = findings

            # Calculate overall confidence
            if findings:
                report.confidence_level = sum(f.confidence for f in findings) / len(findings)

            # Extract conclusion
            if "**Conclusion:**" in research_response:
                report.preliminary_conclusion = research_response.split("**Conclusion:**")[-1].strip()

            # Store report
            self.research_storage.store_report(report)

            return report.to_summary()

        except Exception as e:
            print(f"Warning: Research generation failed for {self.name}: {e}")
            return None

    def _parse_research_response(self, response: str) -> list:
        """Parse LLM research response into findings

        Args:
            response: LLM response text

        Returns:
            List of ResearchFinding
        """
        from agents_debate.utils.research import ResearchFinding, Evidence, EvidenceType

        findings = []

        try:
            # Simple parsing - look for "Finding X:" pattern
            lines = response.split('\n')
            current_finding = None

            for line in lines:
                line = line.strip()

                if line.startswith("**Finding") and ":" in line:
                    # Save previous finding
                    if current_finding:
                        findings.append(current_finding)

                    # Start new finding
                    content = line.split(":", 1)[1].replace("**", "").strip()
                    current_finding = ResearchFinding(finding=content)

                elif line.startswith("*Evidence:*") and current_finding:
                    evidence_content = line.replace("*Evidence:*", "").strip()
                    current_finding.evidence.append(Evidence(
                        type=EvidenceType.FACTUAL,
                        content=evidence_content,
                        source="Research Analysis",
                        reliability=0.7
                    ))

                elif line.startswith("*Confidence:*") and current_finding:
                    conf_str = line.replace("*Confidence:*", "").strip().rstrip("%")
                    try:
                        current_finding.confidence = float(conf_str) / 100
                    except:
                        current_finding.confidence = 0.7

            # Add last finding
            if current_finding:
                findings.append(current_finding)

        except Exception as e:
            print(f"Warning: Failed to parse research response: {e}")

        return findings

    def _extract_resources(self, response: str) -> List[Resource]:
        """Extract resource citations from agent response

        Args:
            response: Agent's response text

        Returns:
            List of Resource objects
        """
        resources = []

        try:
            # Method 1: Look for structured resource blocks
            # Pattern: **References:** followed by structured entries
            if "**References**" in response:
                ref_marker = "**References**"
                parts = response.split(ref_marker)
                if len(parts) > 1:
                    resource_section = parts[1].split("**Conclusion**")[0] if "**Conclusion**" in parts[1] else parts[1]

                    # Try to parse numbered or bulleted resource entries
                    import re
                    # Pattern for numbered entries or bullet points
                    entries = re.split(r'\n\s*(?:\d+\.|[-*])\s*', resource_section)

                    for entry in entries[1:]:  # Skip first empty entry
                        if len(entry.strip()) > 10:  # Minimum meaningful content
                            try:
                                resource = parse_resource_block(entry)
                                resources.append(resource)
                            except Exception as e:
                                # If structured parsing fails, try regex extraction
                                resources.extend(extract_resources_from_text(entry))

            # Method 2: If no structured block found, use regex extraction
            if not resources:
                resources = extract_resources_from_text(response)

            # Method 3: Look for common citation patterns not caught above
            # Pattern: [Author, Year, Journal]
            import re
            bracket_pattern = r'\[([^\]]+,\s*\d{4}[^\]]*)\]'
            for match in re.finditer(bracket_pattern, response):
                citation = match.group(1)
                # This is a citation but without full details - create a minimal resource
                # More sophisticated parsing could be added here
                pass  # Silently skip incomplete citations

        except Exception as e:
            print(f"Warning: Resource extraction failed for {self.name}: {e}")
            # Fallback to simple regex extraction
            resources = extract_resources_from_text(response)

        return resources

    def generate_response_legacy(self, state: DebateState, memory_context: Optional[str] = None) -> str:
        """Generate response (legacy method for backward compatibility)

        Args:
            state: Current debate state
            memory_context: Optional memory context from shared memory

        Returns:
            Generated response text only
        """
        response, _ = self.generate_response(state, memory_context)
        return response
