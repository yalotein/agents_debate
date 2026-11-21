"""Moderator Node - Control Debate Flow"""

import logging
import math
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langgraph.types import Command

from agents_debate.core.state import (
    DebateStage,
    DebateState,
    AgentState,
    MessageRole,
    create_message,
)
from agents_debate.prompts import (
    TERMINATION_CHECK_PROMPT as TERMINATION_CHECK_PROMPT_TEMPLATE,
)
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import print_info
from agents_debate.utils.llm import LLMClient
from agents_debate.utils.prompt_boundary import decision_brief_block, external_input_block

logger = logging.getLogger(__name__)


class ModeratorNode:
    """Moderator Node

    Responsible for controlling debate flow:
    1. Decide next speaker
    2. Check termination conditions
    3. Advance debate stage
    4. Shuffle speaker order (if enabled)
    5. Send moderator messages to Feishu (if configured)
    """

    def __init__(
        self,
        llm_client: Optional[LLMClient],
        feishu_chat_id: Optional[str] = None,
        feishu_bot_manager=None,
        message_gateway=None,
    ):
        self.llm_client = llm_client
        self.feishu_chat_id = feishu_chat_id
        self.feishu_bot_manager = feishu_bot_manager
        self._current_bot_index = 0  # Round-robin through available bots

        # Import message_gateway for checking pending messages
        from agents_debate.core.message_gateway import get_message_gateway

        self.message_gateway = message_gateway or get_message_gateway()

    def _send_to_feishu(self, content: str) -> None:
        """Send moderator message to Feishu group

        Args:
            content: Message content to send
        """
        if not self.feishu_chat_id or not self.feishu_bot_manager:
            return

        try:
            # Get available bots
            bots = self.feishu_bot_manager.get_all_bots()
            bot_ids = list(bots.keys())

            if not bot_ids:
                return

            # Round-robin through bots to distribute load
            bot_id = bot_ids[self._current_bot_index % len(bot_ids)]
            bot = bots[bot_id]
            self._current_bot_index += 1

            # Send message
            bot.send_message(chat_id=self.feishu_chat_id, content=content, msg_type="text")
            print_info(f"[Moderator] 📤 Sent to Feishu via {bot_id}")
        except Exception:
            print_info("[Moderator] Feishu send failed; exception details omitted")
            log_failure(logger, "Moderator Feishu send failed")

    def _maybe_shuffle_order(
        self, state: DebateState
    ) -> tuple[List[str], Optional[Dict[str, Any]]]:
        """Shuffle agent order if config enabled and new round started

        Args:
            state: Current debate state

        Returns:
            Tuple of (agent_order, shuffle_update)
            - agent_order: Speaker order (shuffled if enabled, original otherwise)
            - shuffle_update: Dict with shuffle_history update if shuffled, None otherwise
        """
        config = state["config"]
        current_round = state["current_round"]

        if not config.get("shuffle_speakers", False):
            return state["agent_order"], None

        # Check if we're at round boundary (first speaker of new round)
        # Count messages in current round
        round_messages = state["messages"]
        speakers_this_round = set(
            msg["agent_name"] for msg in round_messages if msg.get("round_number") == current_round
        )

        # If anyone has spoken this round, don't shuffle
        if len(speakers_this_round) > 0:
            return state["agent_order"], None

        # New round - shuffle!
        import random
        import time

        # Use timestamp for better randomness when shuffle_seed is not set
        # If shuffle_seed is provided, use seed + round number for reproducibility
        seed = config.get("shuffle_seed")
        if seed is not None:
            # Reproducible mode: use seed + round number
            shuffle_rng = random.Random(seed + current_round)
        else:
            # True random mode: use current timestamp (nanoseconds if available)
            shuffle_seed = time.time_ns() if hasattr(time, "time_ns") else time.time()
            shuffle_rng = random.Random(shuffle_seed)

        agent_order = state["agent_order"].copy()
        shuffle_rng.shuffle(agent_order)

        # Record shuffle
        shuffle_record = {
            "round": current_round,
            "order": agent_order.copy(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print_info(f"Round {current_round}: speaker order shuffled")

        # Return both the shuffled order and the shuffle history update
        new_shuffle_history = state.get("shuffle_history", []) + [shuffle_record]
        return agent_order, {"agent_order": agent_order, "shuffle_history": new_shuffle_history}

    def __call__(self, state: DebateState) -> Command:
        """Moderator's decision logic"""
        current_stage = state["current_stage"]
        current_round = state["current_round"]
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
                    "current_stage": DebateStage.CONCLUDED,
                },
                goto="judge_node",
            )

        # Check round limit. The final round has to FINISH first: testing
        # `current_round >= max_rounds` on entry cut the last round short, so a
        # 3-agent 5-round debate delivered 13 speeches instead of 15.
        # max_rounds lives under termination config (e.g. config["termination"]["max_rounds"])
        max_rounds = config.get("termination", {}).get("max_rounds", config.get("max_rounds", 5))
        if current_round >= max_rounds and self._round_complete(state):
            return Command(
                update={
                    "termination_status": {
                        "should_terminate": True,
                        "reason": f"Reached maximum rounds ({max_rounds})",
                        "consensus_level": termination_check.get("consensus_level", 0.0),
                        "convergence_score": termination_check.get("convergence_score", 0.0),
                    },
                    "current_stage": DebateStage.CONCLUDED,
                },
                goto="judge_node",
            )

        # Decide next speaker and stage
        return self._select_next_speaker(state)

    def _start_opening(self, state: DebateState) -> Command:
        """Start opening statement stage"""
        first_round_state = state.copy()
        first_round_state["current_round"] = 1
        agent_order, shuffle_update = self._maybe_shuffle_order(first_round_state)
        first_speaker = agent_order[0] if agent_order else None

        if not first_speaker:
            raise ValueError("No available speakers")

        print_info("Debate begins; first speaker selected")

        # Create opening announcement message
        topic = state["topic"]
        description = state.get("description", "")

        # Build announcement content
        announcement_lines = [
            "💬 === Discussion Started ===",
            f"📌 Topic: {topic}",
        ]

        if description:
            displayed_brief = description
            if len(displayed_brief) > 2_000:
                displayed_brief = (
                    displayed_brief[:2_000]
                    + "\n… (opening notice shortened; the full brief is still provided to agents)"
                )
            announcement_lines.extend(["🎯 Human decision brief:", displayed_brief])

        # Add participants list
        participants = []
        for name in agent_order:
            agent_state = state["agents"][name]
            stance_emoji = {"support": "✅", "oppose": "❌", "neutral": "⚪"}.get(
                agent_state.get("stance", "neutral"), "⚪"
            )
            participants.append(f"{stance_emoji} {name}")

        announcement_lines.append(f"👥 Participants: {' | '.join(participants)}")
        announcement_lines.append("💬 Let's start - please share your first thoughts.")

        announcement = "\n".join(announcement_lines)

        # Create moderator message
        moderator_message = create_message(
            agent_name="Moderator", content=announcement, state=state, role=MessageRole.MODERATOR
        )

        # Send to Feishu if configured
        self._send_to_feishu(announcement)

        update = {
            "current_stage": DebateStage.OPENING,
            "current_round": 1,
            "current_speaker": first_speaker,
            "messages": state["messages"] + [moderator_message],
        }
        if shuffle_update:
            update.update(shuffle_update)

        return Command(
            update=update,
            goto=f"agent_{first_speaker}",
        )

    def _select_next_speaker(self, state: DebateState) -> Command:
        """Select next speaker"""
        current_stage = state["current_stage"]
        current_round = state["current_round"]
        current_speaker = state.get("current_speaker")

        # Round order is changed only when the completed round advances. The
        # first speaker for that next round must come from the shuffled order.
        agent_order = state["agent_order"]
        agents = {name: agent_state.copy() for name, agent_state in state["agents"].items()}
        circuit_state_changed = False
        for agent_state in agents.values():
            reopen_round = agent_state.get("circuit_reopen_round")
            if (
                agent_state.get("circuit_state", "closed") == "open"
                and reopen_round is not None
                and current_round >= reopen_round
            ):
                agent_state["circuit_state"] = "half_open"
                agent_state["circuit_reopen_round"] = None
                agent_state["is_active"] = True
                circuit_state_changed = True
                print_info("Circuit breaker entered half-open recovery probe")

        state_for_selection: DebateState = state.copy()
        state_for_selection["agents"] = agents

        # PRIORITY: Check if any agent has pending @mention messages
        priority_speaker = self._get_priority_speaker(agent_order, agents)
        if priority_speaker:
            print_info("Priority speaker selected due to pending mention")
            update: Dict[str, Any] = {"current_speaker": priority_speaker}
            if circuit_state_changed:
                update["agents"] = agents
            return Command(update=update, goto=f"agent_{priority_speaker}")

        # Find current speaker's position in order
        try:
            current_index = agent_order.index(current_speaker) if current_speaker else -1
        except ValueError:
            current_index = -1

        round_complete = self._round_complete(state_for_selection)
        next_speaker = None
        max_cycles = len(agent_order) * 2  # Maximum 2 cycles
        cycles = 0
        if not round_complete:
            # A priority mention may jump ahead in the rotation. Continue to
            # the next active participant who has not yet spoken this round,
            # rather than wrapping to someone who already took their slot.
            spoken_this_round = {
                msg["agent_name"]
                for msg in state["messages"]
                if msg["role"] == MessageRole.AGENT
                and msg.get("round_number") == current_round
                and msg["agent_name"] in agents
            }
            for offset in range(1, len(agent_order) + 1):
                candidate = agent_order[(current_index + offset) % len(agent_order)]
                if agents[candidate]["is_active"] and candidate not in spoken_this_round:
                    next_speaker = candidate
                    break

        if next_speaker is None:
            # Either the round is complete or every participant has already
            # spoken; preserve the ordinary rotation for stage advancement.
            next_index = (current_index + 1) % len(agent_order)
            next_speaker = agent_order[next_index]
            while not agents[next_speaker]["is_active"] and cycles < max_cycles:
                next_index = (next_index + 1) % len(agent_order)
                next_speaker = agent_order[next_index]
                cycles += 1

        if cycles >= max_cycles:
            # All speakers inactive
            update = {
                "agents": agents,
                "termination_status": {
                    "should_terminate": True,
                    "reason": "All speakers have been muted",
                    "consensus_level": 0.0,
                    "convergence_score": 0.0,
                },
                "current_stage": DebateStage.CONCLUDED,
            }
            return Command(update=update, goto="judge_node")

        if round_complete:
            # Everyone in this round has spoken
            new_stage = self._advance_stage(current_stage, current_round, state)
            next_order = agent_order
            shuffle_update = None
            if new_stage["stage"] != DebateStage.CONCLUDED:
                next_round_state = state.copy()
                next_round_state["current_round"] = new_stage["round"]
                next_order, shuffle_update = self._maybe_shuffle_order(next_round_state)
            next_speaker = next(
                (name for name in next_order if agents[name]["is_active"]),
                next_order[0],
            )
            update = {
                "agents": agents,
                "current_stage": new_stage["stage"],
                "current_round": new_stage["round"],
                "current_speaker": next_speaker,
            }
            if shuffle_update:
                update.update(shuffle_update)
            return Command(update=update, goto=f"agent_{next_speaker}")

        # Normal pass to next speaker
        update = {"current_speaker": next_speaker}
        if circuit_state_changed:
            update["agents"] = agents
        return Command(update=update, goto=f"agent_{next_speaker}")

    @staticmethod
    def _round_complete(state: DebateState) -> bool:
        """Has every active debater spoken in the current round?

        Counting distinct senders among the last N messages instead straddled
        the previous round's tail, so the round advanced after every single
        speech and a 3-agent 5-round debate delivered 8 speeches.
        """
        agents = state["agents"]
        current_round = state["current_round"]
        active = [name for name in state["agent_order"] if agents[name]["is_active"]]
        if not active:
            return False

        spoke = {
            msg["agent_name"]
            for msg in state["messages"]
            if msg["role"] == MessageRole.AGENT
            and msg.get("round_number") == current_round
            and msg["agent_name"] in agents  # excludes Human interrupts and System
        }
        return all(name in spoke for name in active)

    def _get_priority_speaker(
        self, agent_order: List[str], agents: Dict[str, AgentState]
    ) -> Optional[str]:
        """Get speaker with pending @mention messages (priority)

        Args:
            agent_order: List of agent names in order
            agents: Dict of agent states

        Returns:
            Name of agent with pending messages, or None
        """
        if not self.message_gateway:
            return None

        # Check each agent in order for pending messages
        for agent_name in agent_order:
            # Skip inactive agents
            if not agents[agent_name]["is_active"]:
                continue

            # Check if this agent has pending messages (without clearing)
            if self.message_gateway.has_pending_messages(agent_name):
                print_info("Found pending messages for an agent")
                return agent_name

        return None

    @staticmethod
    def stage_for_round(round_number: int, max_rounds: int) -> DebateStage:
        """Stage for a round, derived rather than walked.

        A fixed five-stage ladder ended the debate on round 5 no matter what
        ``max_rounds`` said. Round 1 opens, the last round closes, and the
        middle rounds cycle rebuttal -> counter -> additional.
        """
        if round_number <= 1:
            return DebateStage.OPENING
        if round_number >= max_rounds:
            return DebateStage.CLOSING
        middle = (DebateStage.REBUTTAL, DebateStage.COUNTER, DebateStage.ADDITIONAL)
        return middle[(round_number - 2) % len(middle)]

    def _advance_stage(
        self, current_stage: DebateStage, current_round: int, state: DebateState
    ) -> Dict[str, Any]:
        """Advance to the next round and derive its stage."""
        termination_config = state["config"].get("termination", {})
        max_rounds = termination_config.get("max_rounds", state["config"].get("max_rounds", 5))

        new_round = current_round + 1
        new_stage = self.stage_for_round(new_round, max_rounds)

        if new_stage == DebateStage.CLOSING and current_stage != DebateStage.CLOSING:
            print_info("Debate enters final stage: Closing statements")

        return {"stage": new_stage, "round": new_round}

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
                "convergence_score": 0.0,
                "reason": "Early termination is disabled",
            }

        # Simple heuristic check
        current_round = state["current_round"]

        # Need at least 3 rounds before checking termination
        if current_round < 3:
            return {
                "should_terminate": False,
                "consensus_level": 0.0,
                "convergence_score": 0.0,
                "reason": "Need at least three rounds before early termination checks",
            }

        # A convergence judgment applies to a complete round, not whichever
        # agent happened to speak immediately before the moderator ran.
        if not self._round_complete(state):
            return {
                "should_terminate": False,
                "consensus_level": 0.0,
                "convergence_score": 0.0,
                "reason": "Current round is incomplete; continue to remaining speakers",
            }

        # Use LLM for termination judgment when a flow-control client exists;
        # without one, go straight to heuristics (no failed-call noise).
        if self.llm_client is None:
            return self._heuristic_termination_check(state)
        try:
            result = self._llm_termination_check(state)
            consensus_threshold = termination_config.get("consensus_threshold", 0.95)
            if not result["should_terminate"] and result["consensus_level"] >= consensus_threshold:
                result = {
                    **result,
                    "should_terminate": True,
                    "reason": f"Reached consensus threshold ({consensus_threshold:.0%})",
                }
            return result
        except Exception:
            print_info("LLM termination check failed; using heuristic judgment")

            # Fallback to heuristic judgment
            return self._heuristic_termination_check(state)

    def _llm_termination_check(self, state: DebateState) -> Dict[str, Any]:
        """Use LLM to check termination conditions"""
        if self.llm_client is None:
            raise RuntimeError("No flow-control LLM client is configured")
        topic = state["topic"]
        current_round = state["current_round"]
        current_stage = state["current_stage"]
        agents = list(state["agents"].keys())
        history = state.get("messages", [])[-10:]

        history_text = "\n".join(f"{msg['agent_name']}: {msg['content']}" for msg in history[-5:])

        prompt = TERMINATION_CHECK_PROMPT_TEMPLATE.format(
            topic=external_input_block(topic),
            decision_brief=(
                decision_brief_block(state.get("description") or "")
                if state.get("description")
                else "(No decision brief supplied)"
            ),
            round=current_round,
            stage=current_stage.value,
            agents=external_input_block(", ".join(agents)),
            history=external_input_block(history_text),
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
                        "reason": {"type": "string"},
                    },
                    "required": [
                        "should_terminate",
                        "consensus_level",
                        "convergence_score",
                        "reason",
                    ],
                },
                system_prompt="You are a debate moderator responsible for judging whether the debate should end.",
            )

            return self._validate_termination_result(result)
        except (TypeError, ValueError):
            # Malformed structured content may be retried once as plain text.
            # Transport/provider errors (timeouts, 429s, 5xx) should instead
            # propagate to _check_termination's local heuristic fallback; a
            # second request cannot repair an outage and burns more quota.
            response = self.llm_client.generate(
                prompt=prompt,
                system_prompt="You are a debate moderator. Please output analysis in JSON format.",
                temperature=0.3,
            )

            # Simple JSON extraction
            import json
            import re

            json_match = re.search(r'\{[^}]*"should_terminate"[^}]*\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return self._validate_termination_result(result)

            raise ValueError("flow-control response did not contain valid termination JSON")

    @staticmethod
    def _validate_termination_result(result: Any) -> Dict[str, Any]:
        """Reject malformed structured output before it can change graph routing."""
        if not isinstance(result, dict):
            raise ValueError("flow-control result must be a JSON object")

        should_terminate = result.get("should_terminate")
        reason = result.get("reason")
        if not isinstance(should_terminate, bool):
            raise ValueError("flow-control should_terminate must be a boolean")
        if not isinstance(reason, str):
            raise ValueError("flow-control reason must be text")

        scores: Dict[str, float] = {}
        for field in ("consensus_level", "convergence_score"):
            value = result.get(field)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0.0 <= value <= 1.0
            ):
                raise ValueError(f"flow-control {field} must be a finite number from 0 to 1")
            scores[field] = float(value)

        return {
            "should_terminate": should_terminate,
            **scores,
            "reason": reason,
        }

    @staticmethod
    def round_vocabulary(state: DebateState, round_number: int) -> set:
        """Word set spoken by debaters in one round."""
        words = set()
        for msg in state["messages"]:
            if (
                msg["role"] == MessageRole.AGENT
                and msg.get("round_number") == round_number
                and msg["agent_name"] in state["agents"]
            ):
                words.update(re.findall(r"\w+", msg["content"].lower()))
        return words

    @classmethod
    def round_overlap(cls, state: DebateState, round_number: int) -> float:
        """Jaccard overlap between this round and the one before it.

        A high value means the room is repeating itself, which is the signal
        behind ``convergence_threshold``. Returns 0.0 before round 2. The
        judge reuses this as a round-overlap indicator; it does not measure
        agreement or whether the agents' positions are aligned.
        """
        if round_number < 2:
            return 0.0
        current = cls.round_vocabulary(state, round_number)
        previous = cls.round_vocabulary(state, round_number - 1)
        if not current or not previous:
            return 0.0
        return len(current & previous) / len(current | previous)

    def _heuristic_termination_check(self, state: DebateState) -> Dict[str, Any]:
        """Heuristic termination check.

        Reads ``max_rounds``, ``convergence_threshold`` and ``idle_rounds``
        from the termination config instead of returning constants; the
        reported ``consensus_level`` is a measured overlap, not 0.5.
        """
        current_round = state["current_round"]
        config = state["config"]
        termination_config = config.get("termination", {})

        overlap = self.round_overlap(state, current_round)

        # Max rounds: only once the final round has actually finished, so the
        # last speakers are not cut off.
        max_rounds = termination_config.get("max_rounds", 5)
        if current_round >= max_rounds and self._round_complete(state):
            return {
                "should_terminate": True,
                "consensus_level": overlap,
                "convergence_score": overlap,
                "reason": f"Reached maximum rounds {max_rounds}",
            }

        # Need some history before convergence means anything.
        if len(state["messages"]) < len(state["agents"]) * 2:
            return {
                "should_terminate": False,
                "consensus_level": 0.0,
                "convergence_score": 0.0,
                "reason": "Not enough debate history to assess convergence",
            }

        # Converged when the last `idle_rounds` rounds each repeated the round
        # before them beyond `convergence_threshold`.
        threshold = termination_config.get("convergence_threshold", 0.85)
        idle_rounds = termination_config.get("idle_rounds", 2)
        recent = [
            self.round_overlap(state, r)
            for r in range(current_round, current_round - idle_rounds, -1)
            if r >= 2
        ]
        if len(recent) == idle_rounds and all(value >= threshold for value in recent):
            return {
                "should_terminate": True,
                "consensus_level": overlap,
                "convergence_score": overlap,
                "reason": (
                    f"Viewpoints converged: {idle_rounds} consecutive rounds "
                    f"above {threshold:.0%} overlap"
                ),
            }

        consensus_threshold = termination_config.get("consensus_threshold", 0.95)
        if overlap >= consensus_threshold:
            return {
                "should_terminate": True,
                "consensus_level": overlap,
                "convergence_score": overlap,
                "reason": f"Reached consensus threshold ({consensus_threshold:.0%})",
            }

        return {
            "should_terminate": False,
            "consensus_level": overlap,
            "convergence_score": overlap,
            "reason": "Continue discussion to reach clearer conclusion",
        }
