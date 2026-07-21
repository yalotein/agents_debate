"""Moderator Node - Control Debate Flow"""

from typing import Literal, Dict, Any
from langgraph.types import Command
from langgraph.graph import END, StateGraph

from agents_debate.core.state import DebateState, DebateStage, MessageRole, create_message
from agents_debate.utils.llm import LLMClient
from agents_debate.prompts import TERMINATION_CHECK_PROMPT as TERMINATION_CHECK_PROMPT_TEMPLATE
from agents_debate.utils.display import print_info


class ModeratorNode:
    """Moderator Node

    Responsible for controlling debate flow:
    1. Decide next speaker
    2. Check termination conditions
    3. Advance debate stage
    """

    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    def __call__(self, state: DebateState) -> Command:
        """Moderator's decision logic"""
        current_stage = state["current_stage"]
        current_round = state["current_round"]
        current_speaker = state.get("current_speaker")
        agent_order = state["agent_order"]
        config = state["config"]

        # Initialization stage: start opening statements
        if current_stage == DebateStage.INIT:
            return self._start_opening(state)

        # Check if should terminate
        termination_check = self._check_termination(state)
        if termination_check["should_terminate"]:
            return Command(
                update={
                    "termination_status": termination_check,
                    "current_stage": DebateStage.CONCLUDED
                },
                goto="judge_node"
            )

        # Check round limit
        max_rounds = config.get("max_rounds", 5)
        if current_round >= max_rounds:
            return Command(
                update={
                    "termination_status": {
                        "should_terminate": True,
                        "reason": f"Reached maximum rounds ({max_rounds})",
                        "consensus_level": termination_check.get("consensus_level", 0.0),
                        "convergence_score": termination_check.get("convergence_score", 0.0)
                    },
                    "current_stage": DebateStage.CONCLUDED
                },
                goto="judge_node"
            )

        # Decide next speaker and stage
        return self._select_next_speaker(state)

    def _start_opening(self, state: DebateState) -> Command:
        """Start opening statement stage"""
        agent_order = state["agent_order"]
        first_speaker = agent_order[0] if agent_order else None

        if not first_speaker:
            raise ValueError("No available speakers")

        print_info(f"Debate begins, first speaker: {first_speaker}")

        return Command(
            update={
                "current_stage": DebateStage.OPENING,
                "current_round": 1,
                "current_speaker": first_speaker
            },
            goto=f"agent_{first_speaker}"
        )

    def _select_next_speaker(self, state: DebateState) -> Command:
        """Select next speaker"""
        current_stage = state["current_stage"]
        current_round = state["current_round"]
        current_speaker = state.get("current_speaker")
        agent_order = state["agent_order"]
        agents = state["agents"]
        messages = state["messages"]

        # Find current speaker's position in order
        try:
            current_index = agent_order.index(current_speaker) if current_speaker else -1
        except ValueError:
            current_index = -1

        # Find next active speaker
        next_index = (current_index + 1) % len(agent_order)
        next_speaker = agent_order[next_index]

        # Check if speaker is active
        max_cycles = len(agent_order) * 2  # Maximum 2 cycles
        cycles = 0

        while not agents[next_speaker]["is_active"] and cycles < max_cycles:
            next_index = (next_index + 1) % len(agent_order)
            next_speaker = agent_order[next_index]
            cycles += 1

        if cycles >= max_cycles:
            # All speakers inactive
            return Command(
                update={
                    "termination_status": {
                        "should_terminate": True,
                        "reason": "All speakers have been muted",
                        "consensus_level": 0.0,
                        "convergence_score": 0.0
                    },
                    "current_stage": DebateStage.CONCLUDED
                },
                goto="judge_node"
            )

        # Check if everyone has spoken (advance to next round or stage)
        speakers_this_round = set(
            msg["agent_name"] for msg in messages[-len(agent_order):]
            if msg["role"] == MessageRole.AGENT
        )

        if len(speakers_this_round) >= len(agent_order):
            # Everyone in this round has spoken
            new_stage = self._advance_stage(current_stage, current_round, state)
            return Command(
                update={
                    "current_stage": new_stage["stage"],
                    "current_round": new_stage["round"],
                    "current_speaker": next_speaker
                },
                goto=f"agent_{next_speaker}"
            )

        # Normal pass to next speaker
        return Command(
            update={
                "current_speaker": next_speaker
            },
            goto=f"agent_{next_speaker}"
        )

    def _advance_stage(self, current_stage: DebateStage, current_round: int,
                       state: Dict[str, Any]) -> Dict[str, Any]:
        """Advance to next stage"""
        stage_transitions = {
            DebateStage.OPENING: DebateStage.REBUTTAL,
            DebateStage.REBUTTAL: DebateStage.COUNTER,
            DebateStage.COUNTER: DebateStage.ADDITIONAL,
            DebateStage.ADDITIONAL: DebateStage.CLOSING,
            DebateStage.CLOSING: DebateStage.CONCLUDED
        }

        new_stage = stage_transitions.get(current_stage, DebateStage.CONCLUDED)
        new_round = current_round + 1 if new_stage != DebateStage.CLOSING else current_round

        if new_stage == DebateStage.CONCLUDED:
            print_info(f"Debate enters final stage: Closing statements")

        return {
            "stage": new_stage,
            "round": new_round
        }

    def _check_termination(self, state: DebateState) -> Dict[str, Any]:
        """Check if debate should terminate

        Returns:
            {
                "should_terminate": bool,
                "consensus_level": float,
                "convergence_score": float,
                "reason": str
            }
        """
        config = state["config"]
        termination_config = config.get("termination", {})

        # If early termination disabled, continue
        if not termination_config.get("enable_early_termination", True):
            return {
                "should_terminate": False,
                "consensus_level": 0.0,
                "convergence_score": 0.0
            }

        # Simple heuristic check
        messages = state["messages"]
        current_round = state["current_round"]

        # Need at least 3 rounds before checking termination
        if current_round < 3:
            return {
                "should_terminate": False,
                "consensus_level": 0.0,
                "convergence_score": 0.0
            }

        # Use LLM for termination judgment
        try:
            result = self._llm_termination_check(state)
            return result
        except Exception as e:
            print_info(f"LLM termination check failed: {e}, using heuristic judgment")

            # Fallback to heuristic judgment
            return self._heuristic_termination_check(state)

    def _llm_termination_check(self, state: DebateState) -> Dict[str, Any]:
        """Use LLM to check termination conditions"""
        topic = state["topic"]
        current_round = state["current_round"]
        current_stage = state["current_stage"]
        agents = list(state["agents"].keys())
        history = state.get("messages", [])[-10:]

        history_text = "\n".join(
            f"{msg['agent_name']}: {msg['content']}"
            for msg in history[-5:]
        )

        prompt = TERMINATION_CHECK_PROMPT_TEMPLATE.format(
            topic=topic,
            round=current_round,
            stage=current_stage.value,
            agents=", ".join(agents),
            history=history_text
        )

        try:
            result = self.llm_client.generate_structured(
                prompt=prompt,
                schema={
                    "type": "object",
                    "properties": {
                        "should_terminate": {"type": "boolean"},
                        "consensus_level": {"type": "number"},
                        "convergence_score": {"type": "number"},
                        "reason": {"type": "string"}
                    },
                    "required": ["should_terminate", "consensus_level", "convergence_score", "reason"]
                },
                system_prompt="You are a debate moderator responsible for judging whether the debate should end."
            )

            return {
                "should_terminate": result.get("should_terminate", False),
                "consensus_level": result.get("consensus_level", 0.0),
                "convergence_score": result.get("convergence_score", 0.0),
                "reason": result.get("reason", "")
            }
        except Exception:
            # Structured output failed, fallback to text parsing
            response = self.llm_client.generate(
                prompt=prompt,
                system_prompt="You are a debate moderator. Please output analysis in JSON format.",
                temperature=0.3
            )

            # Simple JSON extraction
            import json
            import re

            json_match = re.search(r'\{[^}]*"should_terminate"[^}]*\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return {
                    "should_terminate": result.get("should_terminate", False),
                    "consensus_level": result.get("consensus_level", 0.0),
                    "convergence_score": result.get("convergence_score", 0.0),
                    "reason": result.get("reason", "")
                }

            # Default continue
            return {
                "should_terminate": False,
                "consensus_level": 0.0,
                "convergence_score": 0.0
            }

    def _heuristic_termination_check(self, state: DebateState) -> Dict[str, Any]:
        """Heuristic termination check"""
        messages = state["messages"]
        current_round = state["current_round"]
        config = state["config"]
        termination_config = config.get("termination", {})

        # Check rounds
        max_rounds = termination_config.get("max_rounds", 5)
        if current_round >= max_rounds:
            return {
                "should_terminate": True,
                "consensus_level": 0.5,
                "convergence_score": 0.7,
                "reason": f"Reached maximum rounds {max_rounds}"
            }

        # Check message count
        if len(messages) < len(state["agents"]) * 2:
            return {
                "should_terminate": False,
                "consensus_level": 0.0,
                "convergence_score": 0.0
            }

        # Simple convergence check (last N messages' length variation)
        recent_messages = messages[-5:] if len(messages) >= 5 else messages
        avg_length = sum(len(msg.get("content", "")) for msg in recent_messages) / max(len(recent_messages), 1)

        convergence_threshold = termination_config.get("convergence_threshold", 0.85)

        return {
            "should_terminate": False,
            "consensus_level": 0.3,
            "convergence_score": 0.5,
            "reason": "Continue discussion to reach clearer conclusion"
        }
