"""Judge Node - Generate final conclusion"""

from typing import Literal, Optional

from langgraph.types import Command

from agents_debate.core.state import DebateState, MessageRole, get_debate_history
from agents_debate.nodes.moderator_node import ModeratorNode
from agents_debate.prompts import CONCLUSION_PROMPT_TEMPLATE, get_system_prompt
from agents_debate.utils.display import print_conclusion, print_info
from agents_debate.utils.llm import LLMClient
from agents_debate.utils.prompt_boundary import decision_brief_block, external_input_block


def measured_consensus(state: DebateState) -> Optional[float]:
    """Round-vocabulary overlap of the last round, or None when unmeasurable.

    The overlap needs two consecutive rounds that both carry debater
    vocabulary. Round 1, an empty final round, or an aborted debate has no
    round-overlap value to report — callers must say "not measured" instead
    of printing a fabricated 0% (plan M5.3; review H-04).
    """
    round_number = state["current_round"]
    if round_number < 2:
        return None
    if not ModeratorNode.round_vocabulary(state, round_number):
        return None
    if not ModeratorNode.round_vocabulary(state, round_number - 1):
        return None
    return ModeratorNode.round_overlap(state, round_number)


_HUMAN_IN_ARCHIVE_ONLY = "(human statement kept in the local archive only)"


def _last_position_line(state: DebateState, agent_name: str) -> str:
    """One-line version of an agent's last statement."""
    for msg in reversed(state["messages"]):
        if msg.get("agent_name") == agent_name and msg.get("role") == MessageRole.AGENT:
            first_line = next(
                (line.strip() for line in msg["content"].splitlines() if line.strip()), ""
            )
            if len(first_line) > 140:
                first_line = first_line[:137] + "..."
            return first_line or "(empty statement)"
    return "(no statement recorded)"


def build_fallback_conclusion(
    state: DebateState, consensus: Optional[float], for_memory: bool = False
) -> str:
    """Derive a conclusion from the debate state when no judge LLM ran.

    Every line is computed from the transcript — per-agent stance, speech
    count, one-line last position, rounds, termination reason, measured
    overlap — never a hard-coded recommendation sentence that no analysis
    produced (plan M5.3). ``for_memory`` leaves human debaters' words out.
    """
    termination = state.get("termination_status", {})
    reason = termination.get("reason") or "unknown reason"
    stance_words = {"support": "support", "oppose": "oppose", "neutral": "neutral"}
    lines = [
        "[Heuristic summary — no judge LLM was available; derived from the debate transcript]",
        f'Topic: "{state["topic"]}" — {state["current_round"]} round(s), '
        f"{len(state['messages'])} message(s).",
        f"Termination: {reason}.",
        "Final positions:",
    ]
    if state.get("description"):
        lines.insert(
            3,
            "Decision brief supplied; no decision recommendation was synthesized because "
            "no Judge LLM was configured.",
        )
    for name, agent_state in state["agents"].items():
        stance = agent_state.get("stance")
        stance_str = stance_words.get(getattr(stance, "value", stance), str(stance))
        speaks = agent_state.get("speaks_count", 0)
        position = (
            _HUMAN_IN_ARCHIVE_ONLY
            if for_memory and agent_state.get("is_human")
            else _last_position_line(state, name)
        )
        lines.append(
            f"- {name} ({stance_str}, {speaks} speech{'es' if speaks != 1 else ''}): {position}"
        )
    if consensus is None:
        lines.append("Round vocabulary overlap: not measured (requires two complete rounds).")
    else:
        lines.append(f"Round vocabulary overlap (not agreement): {consensus:.0%}")
    return "\n".join(lines)


class JudgeNode:
    """Judge Node

    Generate final conclusion based on debate content.
    Send conclusion to Feishu if configured.
    """

    def __init__(
        self,
        llm_client: Optional[LLMClient],
        feishu_chat_id: Optional[str] = None,
        feishu_bot_manager=None,
        memory_client=None,
    ):
        self.llm_client = llm_client
        self.feishu_chat_id = feishu_chat_id
        self.feishu_bot_manager = feishu_bot_manager
        self.memory_client = memory_client
        self._current_bot_index = 0  # Round-robin through available bots

    def _close_memory_investigation(self, conclusion: Optional[str], decided: bool) -> None:
        """Persist the conclusion and close the agents_memory investigation.

        Guarded: memory is optional, and a memory outage in the judge must
        never lose the conclusion itself (plan M5.1). Not gated on ``enabled``:
        the client tries the final write once even after earlier failures.
        """
        if not self.memory_client:
            return
        try:
            self.memory_client.close_investigation(conclusion, decided=decided)
        except Exception:
            print_info("[Judge] Memory investigation close failed; exception details omitted")

    def _send_to_feishu(self, content: str) -> None:
        """Send judge message to Feishu group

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
            print_info(f"[Judge] 📤 Sent to Feishu via {bot_id}")
        except Exception:
            print_info("[Judge] Feishu send failed; exception details omitted")

    def __call__(self, state: DebateState) -> Command[Literal["__end__"]]:
        """Generate final conclusion"""
        print_info("Judge is analyzing debate content...")

        topic = state["topic"]
        history = get_debate_history(state)

        # Build stance summary
        stances_summary = []
        for name, agent_state in state["agents"].items():
            stance_desc = {"support": "Support", "oppose": "Oppose", "neutral": "Neutral"}.get(
                agent_state["stance"], agent_state["stance"]
            )
            stances_summary.append(f"- {name}: {stance_desc} ({agent_state['role']})")

        prompt = CONCLUSION_PROMPT_TEMPLATE.format(
            topic=external_input_block(topic),
            decision_brief=(
                decision_brief_block(state.get("description") or "")
                if state.get("description")
                else "(No decision brief supplied; summarize the debate topic directly.)"
            ),
            history=external_input_block(history),
            stances=external_input_block("\n".join(stances_summary)),
        )

        try:
            if self.llm_client is None:
                raise RuntimeError("No flow-control LLM configured")
            conclusion = self.llm_client.generate(
                prompt=prompt, system_prompt=get_system_prompt("judge"), temperature=0.5
            )

            conclusion = conclusion.strip()

            # Print conclusion: a level only when the transcript measures one
            consensus = measured_consensus(state)
            print_conclusion(conclusion, consensus)

            # Add to messages
            from agents_debate.core.state import create_message

            conclusion_message = create_message(
                agent_name="Judge", content=conclusion, state=state, role=MessageRole.MODERATOR
            )

            # Send to Feishu if configured
            self._send_to_feishu(conclusion)

            # A judge summary can quote human debaters, whose words stay out of memory.
            has_human = any(a.get("is_human") for a in state["agents"].values())
            self._close_memory_investigation(None if has_human else conclusion, decided=True)

            # Return end
            return Command(
                update={"messages": state["messages"] + [conclusion_message]}, goto="__end__"
            )

        except Exception:
            print_info("Failed to generate conclusion; using a state-derived fallback")

            # No judge LLM output: derive the conclusion from state instead of
            # posting a template no analysis produced
            consensus = measured_consensus(state)
            simple_conclusion = build_fallback_conclusion(state, consensus)

            print_conclusion(simple_conclusion, consensus)

            # The template is no synthesis: stored as an open claim, never as decided.
            self._close_memory_investigation(
                build_fallback_conclusion(state, consensus, for_memory=True), decided=False
            )

            # Add fallback conclusion to state so GUI/history can show it
            from agents_debate.core.state import create_message

            conclusion_message = create_message(
                agent_name="Judge",
                content=simple_conclusion,
                state=state,
                role=MessageRole.MODERATOR,
            )

            return Command(
                update={"messages": state["messages"] + [conclusion_message]}, goto="__end__"
            )
