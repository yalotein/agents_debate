"""The one run lifecycle the CLI and the GUI worker share."""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from agents_debate.core.config import SECRET_FIELDS, AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import begin_debate, end_debate
from agents_debate.core.state import DebateState, create_initial_state
from agents_debate.engine.graph import DebateGraph
from agents_debate.engine.judge import synthesis_of
from agents_debate.engine.slots import (
    MAX_CONCURRENT_DEBATES,
    release_debate_slot as _release_debate_slot,
    try_acquire_debate_slot as _try_acquire_debate_slot,
)
from agents_debate.engine.termination import measured_consensus
from agents_debate.i18n import Lang
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import (
    print_debate_summary,
    print_error,
    print_info,
    print_stage_header,
    print_warning,
)

logger = logging.getLogger(__name__)


class DebateOrchestrator(DebateGraph):
    """Sets up and runs one multi-agent debate."""

    def run_debate(
        self, config: Optional[DebateConfig] = None, output_dir: Optional[str] = None
    ) -> Dict[str, Any]:
        """Run debate: the one run lifecycle the CLI and GUI share.

        Args:
            config: Debate configuration, if None use already set configuration
            output_dir: Archive folder (the GUI's per-user folder); default outputs/

        Returns:
            Debate result, containing state, conclusion, etc.
        """
        if config:
            self.setup(config)

        if not self.graph:
            raise RuntimeError("Please call setup() first to set up debate")
        if self.config is None:
            raise RuntimeError("Debate configuration is missing; call setup(config) first")

        # Create initial state
        initial_state = create_initial_state(
            topic=self.config.topic,
            agents=[agent.model_dump() for agent in self.config.agents],
            config=self.config.model_dump(exclude=SECRET_FIELDS),
        )

        # Add termination configuration
        initial_state["config"]["termination"] = self.config.termination.model_dump()
        self.message_gateway.language = self.config.language or "en"

        print()
        print_stage_header("init", "Starting debate")

        # The reaper's partial export lands in the same (per-user) folder.
        self._output_dir = output_dir

        # A stop before start, or a refused slot, must not open a memory
        # investigation; both release what setup() created.
        refusal: Optional[Dict[str, Any]] = None
        if self.message_gateway.check_stop():
            print_info("Debate stop requested before start")
            refusal = {
                "success": False,
                "status": "stopped",
                "error": "Stop requested via message gateway",
            }
        elif not _try_acquire_debate_slot():
            refusal = {
                "success": False,
                "status": "refused",
                "error": f"At most {MAX_CONCURRENT_DEBATES} debates may run concurrently in this process",
                "export_path": None,
            }
        if refusal is not None:
            self.stop_all_providers()
            if self.memory_client:
                self.memory_client.close()
            end_debate(self.message_gateway)
            return refusal

        export_path: Optional[str] = None
        try:
            if self.memory_client and self.memory_client.enabled:
                investigation_id = self.memory_client.start_investigation(self.config.topic)
                if investigation_id:
                    print_info(f"Created memory investigation: {investigation_id}")

            # Each round is one moderator hop plus one hop per agent;
            # LangGraph's default limit of 25 aborts past ~8 rounds.
            self._debate_active = True
            begin_debate(self.message_gateway)
            final_state = self.graph.invoke(initial_state, config=self.thread_config())
            self._debate_active = False

            # Print summary
            print_debate_summary(final_state)

            from agents_debate.utils.export import (
                USER_STOP_REASON,
                DebateExporter,
                debate_state_is_aborted,
            )

            partial_run = debate_state_is_aborted(final_state)
            if not partial_run:
                status = "completed"
            elif final_state.get("termination_status", {}).get("reason") == USER_STOP_REASON:
                status = "stopped"
            else:
                status = "aborted"  # one or more speeches failed

            # Export to JSON
            try:
                export_path = DebateExporter.export_to_json(
                    final_state, aborted=partial_run, output_dir=output_dir
                )
                if partial_run:
                    print_info(f"Partial debate exported to: {export_path}")
                else:
                    print_info(f"Debate result exported to: {export_path}")
            except Exception:
                print_warning("Failed to export debate result; exception details omitted")
                log_failure(logger, "Debate export failed")

            result: Dict[str, Any] = {
                "success": not partial_run,
                "status": status,
                "state": final_state,
                "conclusion": self._extract_conclusion(final_state),
                "synthesis": synthesis_of(final_state),
                "summary": self._create_summary(final_state),
                "export_path": export_path,
                # ok / partial (some memory writes failed) / off
                "memory": self.memory_client.status if self.memory_client else "off",
            }
            if partial_run:
                result["error"] = f"Debate {status} before completion"
            return result

        except Exception:
            # A stop kills the in-flight CLI and can unwind the graph with an
            # exception; that is a stop, not a crash. Read before end_debate resets it.
            stopped = self.message_gateway.check_stop()
            print_error("Debate run failed; exception details omitted")
            log_failure(logger, "Debate run failed")

            # The graph crashed mid-run, but the checkpointer holds every
            # speech delivered so far. Export that partial transcript
            # instead of losing it, tagged aborted so it cannot masquerade
            # as a completed debate's archive (review 2026-10-04 M-08).
            partial_state: Optional[Dict[str, Any]] = None
            try:
                snapshot = self.graph.get_state(self.thread_config())
                partial_state = getattr(snapshot, "values", None)
                if partial_state and partial_state.get("messages"):
                    from agents_debate.utils.export import DebateExporter

                    export_path = DebateExporter.export_to_json(
                        partial_state, aborted=True, output_dir=output_dir
                    )
                    print_info(f"Partial debate exported to: {export_path}")
            except Exception:
                print_warning("Failed to export partial debate; exception details omitted")
                log_failure(logger, "Partial debate export failed")

            self._debate_active = False
            if stopped:
                return {
                    "success": False,
                    "status": "stopped",
                    "state": partial_state or {},
                    "error": "Debate stopped before completion",
                    "export_path": export_path,
                }
            return {
                "success": False,
                "status": "failed",
                "error": "Debate run failed; exception details omitted",
                "export_path": export_path,
            }

        finally:
            # Both success and crash paths must release provider subprocesses
            # and scratch dirs; nothing else owns them.
            self.stop_all_providers()
            if self.memory_client:
                self.memory_client.close()
            _release_debate_slot()
            end_debate(self.message_gateway)

    def _extract_conclusion(self, state: DebateState) -> str:
        """Extract final conclusion"""
        messages = state.get("messages", [])

        # Find last judge message
        for msg in reversed(messages):
            if msg.get("agent_name") == "Judge":
                content = msg.get("content", "")
                return content if isinstance(content, str) else str(content)

        return "(Failed to generate conclusion)"

    def _create_summary(self, state: DebateState) -> Dict[str, Any]:
        """Create debate summary"""
        messages = state.get("messages", [])

        # Statistics
        agent_stats = {}
        for name, agent_state in state["agents"].items():
            agent_stats[name] = {
                "stance": agent_state["stance"].value,
                "speaks_count": agent_state["speaks_count"],
                "is_active": agent_state["is_active"],
            }

        # Round vocabulary overlap, not agreement; 0.0 when it cannot be
        # measured (the GUI labels it as overlap).
        consensus = measured_consensus(state)

        return {
            "topic": state["topic"],
            "rounds": state["current_round"],
            "total_messages": len(messages),
            "stage": state["current_stage"].value,
            "termination_reason": state["termination_status"].get("reason"),
            "consensus_level": (
                consensus
                if consensus is not None
                else state["termination_status"].get("consensus_level", 0.0)
            ),
            "consensus_measured": consensus is not None,
            "agent_stats": agent_stats,
            "start_time": state.get("start_time"),
            "end_time": datetime.now(timezone.utc).isoformat(),
        }


def quick_debate(
    topic: str,
    agents: Optional[List[Dict[str, Any]]] = None,
    max_rounds: int = 5,
    description: Optional[str] = None,
    provider_type: str = "claude_code",
    provider_config: Optional[Dict[str, Any]] = None,
    language: Optional[Lang] = None,
) -> Dict[str, Any]:
    """Quick debate

    Args:
        topic: Debate topic
        description: Optional human decision brief shared with participants and Judge
        language: "en" or "zh"; None settles it from the topic
        agents: Agent list, format: [{"name": "...", "stance": "...", "role": "..."}]
               If None, will create default 3 agents
        max_rounds: Maximum rounds

    Returns:
        Debate result
    """
    if agents is None:
        # No role: DebateConfig gives each the debate language's default role.
        agents = [
            {"name": "Alice", "stance": "support"},
            {"name": "Bob", "stance": "oppose"},
            {"name": "Charlie", "stance": "neutral"},
        ]

    agent_configs = [AgentConfig(**a) for a in agents]
    config = DebateConfig(
        topic=topic,
        description=description,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=max_rounds),
        provider_config=provider_config or {},
        language=language,
    )

    orchestrator = DebateOrchestrator(provider_type=provider_type)
    orchestrator.setup(config)
    return orchestrator.run_debate()
