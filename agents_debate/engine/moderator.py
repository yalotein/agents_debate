"""Moderator node: the stage and the next speaker."""

from typing import Any, Dict, List, Optional

from langgraph.types import Command

from agents_debate.core.state import (
    DebateStage,
    DebateState,
    MessageRole,
    create_message,
)
from agents_debate.engine.termination import (
    all_muted_command,
    limit_command,
    max_rounds_command,
    max_rounds_of,
    round_complete,
)
from agents_debate.i18n import state_lang, tr
from agents_debate.protocol.stages import early_stop
from agents_debate.utils.display import print_info


class ModeratorNode:
    """Moderator Node

    Responsible for controlling debate flow:
    1. Decide next speaker
    2. Skip to the closing round only on ledger facts (early stop, B16)
    3. Advance debate stage
    4. Rotate the first speaker each round (ruling A5)
    """

    @staticmethod
    def _round_order(state: DebateState) -> tuple[List[str], Optional[Dict[str, Any]]]:
        """The round's speaker order: the first speaker moves one seat each round (ruling A5).

        Returns the order and the state update that stores it (None when it is unchanged).
        """
        base = state.get("original_agent_order") or state["agent_order"]
        turn = (state["current_round"] - 1) % len(base) if base else 0
        order = base[turn:] + base[:turn]
        return order, (None if order == state["agent_order"] else {"agent_order": order})

    def __call__(self, state: DebateState) -> Command:
        """Moderator's decision logic: a time limit is tested at every turn boundary."""
        ended = limit_command(state)
        if ended is not None:
            return ended
        # Initialization stage: start opening statements
        if state["current_stage"] == DebateStage.INIT:
            return self._start_opening(state)

        # Nothing else ends a debate early here (B16).
        return max_rounds_command(state) or self._select_next_speaker(state)

    def _start_opening(self, state: DebateState) -> Command:
        """Start opening statement stage"""
        first_round_state = state.copy()
        first_round_state["current_round"] = 1
        agent_order, order_update = self._round_order(first_round_state)
        first_speaker = agent_order[0] if agent_order else None

        if not first_speaker:
            raise ValueError("No available speakers")

        print_info("Debate begins; first speaker selected")

        # Create opening announcement message
        topic = state["topic"]
        description = state.get("description", "")

        # Build announcement content
        lang = state_lang(state)
        announcement_lines = [
            tr("transcript.opening.title", lang),
            tr("transcript.opening.topic", lang, topic=topic),
        ]

        if description:
            displayed_brief = description
            if len(displayed_brief) > 2_000:
                displayed_brief = (
                    displayed_brief[:2_000] + "\n" + tr("transcript.opening.brief_shortened", lang)
                )
            announcement_lines.extend([tr("transcript.opening.brief", lang), displayed_brief])

        # Add participants list
        participants = []
        for name in agent_order:
            agent_state = state["agents"][name]
            stance_emoji = {"support": "✅", "oppose": "❌", "neutral": "⚪"}.get(
                agent_state.get("stance", "neutral"), "⚪"
            )
            participants.append(f"{stance_emoji} {name}")

        announcement_lines.append(
            tr("transcript.opening.participants", lang, names=" | ".join(participants))
        )
        announcement_lines.append(tr("transcript.opening.start", lang))

        announcement = "\n".join(announcement_lines)

        # Create moderator message
        moderator_message = create_message(
            agent_name="Moderator", content=announcement, state=state, role=MessageRole.MODERATOR
        )

        update = {
            "current_stage": DebateStage.OPENING,
            "current_round": 1,
            "current_speaker": first_speaker,
            "messages": state["messages"] + [moderator_message],
        }
        if order_update:
            update.update(order_update)

        return Command(
            update=update,
            goto=f"agent_{first_speaker}",
        )

    def _select_next_speaker(self, state: DebateState) -> Command:
        """Select next speaker"""
        current_stage = state["current_stage"]
        current_round = state["current_round"]
        current_speaker = state.get("current_speaker")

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

        # Find current speaker's position in order
        try:
            current_index = agent_order.index(current_speaker) if current_speaker else -1
        except ValueError:
            current_index = -1

        this_round_complete = round_complete(state_for_selection)
        next_speaker = None
        max_cycles = len(agent_order) * 2  # Maximum 2 cycles
        cycles = 0
        if not this_round_complete:
            # The next active participant who has not yet spoken this round,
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
            return all_muted_command(agents)  # all speakers inactive

        if this_round_complete:
            # Everyone in this round has spoken
            new_stage = self._advance_stage(current_stage, current_round, state_for_selection)
            next_order = agent_order
            order_update = None
            if new_stage["stage"] != DebateStage.CONCLUDED:
                next_round_state = state.copy()
                next_round_state["current_round"] = new_stage["round"]
                next_order, order_update = self._round_order(next_round_state)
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
            if order_update:
                update.update(order_update)
            if new_stage["early_stop"]:
                update["early_stop"] = True
            return Command(update=update, goto=f"agent_{next_speaker}")

        # Normal pass to next speaker
        update = {"current_speaker": next_speaker}
        if circuit_state_changed:
            update["agents"] = agents
        return Command(update=update, goto=f"agent_{next_speaker}")

    @staticmethod
    def stage_for_round(round_number: int, max_rounds: int) -> DebateStage:
        """Stage for a round, from the round count (design 11 section 5, ruling A3).

        Round 1 is the blind opening and the last round closes. With 4 rounds or more, round 2
        is cross-examination; every other middle round is a rebuttal.
        """
        if round_number <= 1:
            return DebateStage.OPENING
        if round_number >= max_rounds:
            return DebateStage.CLOSING
        if round_number == 2 and max_rounds >= 4:
            return DebateStage.CROSS_EXAM
        return DebateStage.REBUTTAL

    def _advance_stage(
        self, current_stage: DebateStage, current_round: int, state: DebateState
    ) -> Dict[str, Any]:
        """Advance to the next round and derive its stage; a settled ledger skips to closing."""
        max_rounds = max_rounds_of(state["config"])

        new_round = current_round + 1
        new_stage = self.stage_for_round(new_round, max_rounds)
        settled = new_stage != DebateStage.CLOSING and self._settled(state, current_round)
        if settled:
            new_stage = DebateStage.CLOSING
            print_info("The claim ledger settled early; the debate goes to its closing round")

        if new_stage == DebateStage.CLOSING and current_stage != DebateStage.CLOSING:
            print_info("Debate enters final stage: Closing statements")

        return {"stage": new_stage, "round": new_round, "early_stop": settled}

    @staticmethod
    def _settled(state: DebateState, round_number: int) -> bool:
        """B16 on the ledger: every active debater's speeches of the last two rounds."""
        if not state["config"].get("termination", {}).get("early_stop", True):
            return False
        parses: Dict[Any, Dict[int, List[Any]]] = {}
        for name in state["agent_order"]:
            if state["agents"][name]["is_active"]:
                parses[state["agents"][name].get("letter")] = {}
        for msg in state["messages"]:
            seat = state["agents"].get(msg["agent_name"])
            if msg["role"] == MessageRole.AGENT and seat and seat["is_active"]:
                by_round = parses[seat.get("letter")].setdefault(msg.get("round_number", 0), [])
                by_round.append(msg.get("metadata", {}).get("ledger_parse"))
        return early_stop(list(state.get("ledger") or []), parses, round_number)
