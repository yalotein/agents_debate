"""Debate Orchestrator - Main Execution Engine"""

import atexit
import logging
import os
import signal
import threading
import uuid
import weakref
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union, cast

from pydantic import SecretStr

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph
from langchain_core.runnables import RunnableLambda

from agents_debate.agents.debate_agent import DebateAgent
from agents_debate.agents.base import BaseAgent
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.agents.provider_agent import create_provider_agent
from agents_debate.core.config import (
    MAX_INTERVENTIONS_PER_DEBATE,
    SECRET_FIELDS,
    AgentConfig,
    DebateConfig,
    TerminationConfig,
)
from agents_debate.core.message_gateway import MessageGateway, begin_debate, end_debate
from agents_debate.core.state import (
    DebateState,
    create_initial_state,
)
from agents_debate.debate_slots import (
    MAX_CONCURRENT_DEBATES,
    release_debate_slot as _release_debate_slot,
    try_acquire_debate_slot as _try_acquire_debate_slot,
)
from agents_debate.nodes.agent_node import create_agent_node
from agents_debate.nodes.judge_node import JudgeNode, measured_consensus, synthesis_of
from agents_debate.nodes.moderator_node import ModeratorNode
from agents_debate.providers import AgentProvider, create_provider
from agents_debate.utils import citation_check
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import (
    print_debate_summary,
    print_error,
    print_info,
    print_stage_header,
    print_success,
    print_warning,
)
from agents_debate.utils.llm import AIProvider as UtilsAIProvider
from agents_debate.utils.llm import create_llm_client
from agents_debate.utils.memory import create_memory_client
from agents_debate.utils.llm import LLMClient
from agents_debate.utils.memory import MemoryClient

logger = logging.getLogger(__name__)


def graph_recursion_limit(agent_count: int, max_rounds: int) -> int:
    """LangGraph step budget for one debate.

    One round costs a moderator hop plus one hop per agent; @mention detours
    and the judge add a few more. Doubling plus a constant keeps headroom.
    Human interruptions get their own budget: each costs about two steps
    (four kept), and the gateway refuses any past MAX_INTERVENTIONS_PER_DEBATE.
    """
    speeches = 2 * max(1, agent_count) * max(1, max_rounds) + 10
    return speeches + 4 * MAX_INTERVENTIONS_PER_DEBATE


#: Live orchestrators, weakly held. The signal/atexit reaper stops their
#: provider subprocesses when the host process dies (review H-31/M-05).
_LIVE_ORCHESTRATORS: "weakref.WeakSet[Any]" = weakref.WeakSet()
_REAPERS_INSTALLED = False
_SHUTDOWN_CLEANUP_TIMEOUT_SECONDS = 2.0


def _cleanup_all_providers() -> None:
    """Stop provider subprocesses of every live orchestrator."""
    for orchestrator in list(_LIVE_ORCHESTRATORS):
        try:
            orchestrator.stop_all_providers()
        except Exception:
            pass


def _export_all_live_checkpoints() -> None:
    """Best-effort save of committed debate messages before process exit."""
    for orchestrator in list(_LIVE_ORCHESTRATORS):
        try:
            orchestrator.export_partial_checkpoint()
        except Exception:
            # A shutdown path must remain fail-safe and never mask the signal.
            pass


def _reap_providers(signum, frame) -> None:
    """Save committed debate state, stop providers, then die by the signal."""
    _bounded_shutdown_cleanup()
    # Restore the default disposition and re-raise so exit codes and
    # downstream supervisors (docker restart policies, systemd) still see
    # the real signal, not a clean exit.
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)


def install_signal_reapers() -> None:
    """Kill debater CLI subprocesses on SIGINT/SIGTERM/interpreter exit.

    Entry points (cli.main, the GUI, the webhook server) call this once.
    Signal registration is skipped off the main thread (Streamlit scripts
    run in worker threads) and in interpreters without full signal
    support; the atexit hook still covers normal interpreter shutdown.
    """
    global _REAPERS_INSTALLED
    if not _REAPERS_INSTALLED:
        atexit.register(_reap_all_on_exit)
        _REAPERS_INSTALLED = True
    # Do not use the atexit flag as proof that signal handlers are still
    # installed: tests, embedders, and hosting frameworks may restore or
    # replace process handlers after an earlier call. Reconcile actual state
    # on every main-thread invocation; off-main calls safely fall through.
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            if signal.getsignal(sig) is not _reap_providers:
                signal.signal(sig, _reap_providers)
        except (ValueError, OSError):
            # Not the main thread / unsupported platform: atexit still runs.
            pass


def _reap_all_on_exit() -> None:
    _bounded_shutdown_cleanup()


def _bounded_shutdown_cleanup() -> None:
    """Best-effort export and cleanup without letting either block shutdown.

    Filesystem operations and provider implementations can stall indefinitely.
    Run them on a daemon thread and wait for a short shared deadline. The
    interpreter can then exit even if the worker is still blocked; the OS
    reclaims the process memory and remaining handles on process termination.
    """
    finished = threading.Event()

    def cleanup() -> None:
        try:
            _export_all_live_checkpoints()
            _cleanup_all_providers()
        finally:
            finished.set()

    try:
        worker = threading.Thread(
            target=cleanup,
            name="agents-debate-shutdown-cleanup",
            daemon=True,
        )
        worker.start()
        finished.wait(_SHUTDOWN_CLEANUP_TIMEOUT_SECONDS)
    except Exception:
        # Shutdown must preserve the original signal/exit status even if the
        # runtime cannot create a worker thread.
        pass


class DebateOrchestrator:
    """Debate Orchestrator

    Responsible for setting up and running multi-agent debates.
    """

    def __init__(
        self,
        config: Optional[DebateConfig] = None,
        use_provider_agent: bool = True,
        provider_type: str = "claude_code",
        message_gateway: Optional[MessageGateway] = None,
        feishu_chat_id: Optional[str] = None,
        feishu_bot_manager=None,
        bot_name_mapping: Optional[Dict[str, str]] = None,
        post_speech_delay: float = 3.0,
    ):
        """Initialize orchestrator

        Args:
            config: Debate configuration, if None use default configuration
            use_provider_agent: Drive debaters through an agent CLI (default).
                Set False only for the legacy DebateAgent path, which needs an
                LLM API key and is not the architecture of record.
            provider_type: Provider type ("claude_code" or "codex")
            message_gateway: Optional message gateway for human-in-the-loop
            feishu_chat_id: Optional Feishu group chat ID for sending messages
            feishu_bot_manager: Optional MultiFeishuBotManager for Feishu integration
            bot_name_mapping: Optional dict mapping bot names to display names (e.g., {"Bot_1": "支持者"})
            post_speech_delay: Delay in seconds after each bot speech (default 3.0)
        """
        self.config = config
        self.llm_client: Optional[LLMClient] = None
        self.agents: Dict[str, Union[BaseAgent, HumanAgent]] = {}
        self.graph: Any = None
        self.checkpointer = MemorySaver()
        self.memory_client: Optional[MemoryClient] = None
        self.judge_provider: Optional[AgentProvider] = None
        self.use_provider_agent = use_provider_agent
        self.provider_type = provider_type
        # One gateway per debate; run_debate makes it the process's current one.
        self.message_gateway = message_gateway or MessageGateway()
        self.feishu_chat_id = feishu_chat_id
        self.feishu_bot_manager = feishu_bot_manager
        self.bot_name_mapping = bot_name_mapping or {}
        self.post_speech_delay = post_speech_delay
        # Replaced with a fresh id by setup(); see thread_config().
        self.thread_id = f"debate-{uuid.uuid4()}"
        self._debate_active = False
        # Weak registry so signal/atexit reapers can find live debates.
        _LIVE_ORCHESTRATORS.add(self)

    def thread_config(self) -> Dict[str, Any]:
        """LangGraph config for this debate.

        The GUI reads live messages from the checkpoint, so it must use the
        same thread id and recursion limit the run uses.
        """
        agent_count = len(self.agents) or len(getattr(self.config, "agents", []) or [])
        max_rounds = self.config.termination.max_rounds if self.config else 5
        return {
            "configurable": {"thread_id": self.thread_id},
            "recursion_limit": graph_recursion_limit(agent_count, max_rounds),
        }

    def export_partial_checkpoint(self) -> Optional[str]:
        """Export the latest committed graph state during process shutdown.

        This is intentionally best-effort: signal and interpreter-exit paths
        must preserve the original exit behavior even if checkpoint reading or
        archive writing fails.
        """
        if not self._debate_active or self.graph is None:
            return None
        try:
            snapshot = self.graph.get_state(self.thread_config())
            state = getattr(snapshot, "values", None)
            if not isinstance(state, dict) or not state.get("messages"):
                return None
            from agents_debate.utils.export import DebateExporter

            export_path = DebateExporter.export_to_json(cast(DebateState, state), aborted=True)
            return export_path if isinstance(export_path, str) else None
        except Exception:
            return None

    def get_display_name(self, bot_name: str) -> str:
        """Get display name for bot (with Chinese alias mapping)

        Args:
            bot_name: Internal bot name (e.g., "Bot_1")

        Returns:
            Display name (e.g., "支持者")
        """
        return self.bot_name_mapping.get(bot_name, bot_name)

    def get_internal_name(self, display_name: str) -> str:
        """Get internal name from display name (reverse mapping)

        Args:
            display_name: Display name (e.g., "支持者")

        Returns:
            Internal bot name (e.g., "Bot_1")
        """
        reverse_mapping = {v: k for k, v in self.bot_name_mapping.items()}
        return reverse_mapping.get(display_name, display_name)

    def setup(self, config: DebateConfig, prebuilt_agents: Optional[Dict[str, Any]] = None) -> None:
        """Setup debate

        Args:
            config: Debate configuration
            prebuilt_agents: Optional pre-built agents to use instead of creating from config
        """
        self.config = config
        self.llm_client = None
        self.agents = {}
        self.graph = None
        # One checkpoint thread per debate. A constant id meant two debates in
        # the same process shared a thread and read each other's state.
        self.thread_id = f"debate-{uuid.uuid4()}"

        # The judge is a seat on the debate's own CLI, web search off, default
        # sandbox (B19). Its readiness probe stands for every debater: a logged-out
        # CLI would fail every speech. Prebuilt agents are test/injection
        # boundaries that bypass the external CLI (the judge is then absent).
        self.judge_provider = None
        needs_provider = any(not getattr(agent, "is_human", False) for agent in config.agents)
        if self.use_provider_agent and prebuilt_agents is None and needs_provider:
            judge_config = {**(config.provider_config or {}), "web_search": False}
            judge_config.pop("allowed_tools", None)
            judge_config.pop("disallowed_tools", None)
            self.judge_provider = create_provider(self.provider_type, **judge_config)
            ready, reason = self.judge_provider.readiness()
            if not ready:
                cli_name = "Codex CLI" if self.provider_type == "codex" else "Claude Code CLI"
                login_check = (
                    "codex login status" if self.provider_type == "codex" else "claude auth status"
                )
                raise RuntimeError(
                    f"provider_type={self.provider_type!r} is not ready. "
                    f"Install and log in to {cli_name}, then check with "
                    f"`{login_check}`. Details: {reason}."
                )

        # Create LLM client for flow control (Moderator early-stop judgment
        # only; the judge is a CLI seat). Two sources, in priority order:
        #   1. config.flow_control  (explicit per-debate settings, e.g. from GUI)
        #   2. MODERATOR_LLM_* environment variables (.env)
        # Without either, the client stays None and the Moderator falls back
        # to its built-in heuristic.
        provider_map = {
            "openrouter": UtilsAIProvider.OPENROUTER,
            "anthropic": UtilsAIProvider.ANTHROPIC,
            "openai": UtilsAIProvider.OPENAI,
            "minimax": UtilsAIProvider.MINIMAX,
        }

        flow = config.flow_control
        env_provider = os.getenv("MODERATOR_LLM_PROVIDER", "").strip().lower()

        if flow is None and env_provider:
            from agents_debate.core.config import FlowControlConfig

            flow = FlowControlConfig(
                provider=env_provider,
                model=os.getenv("MODERATOR_LLM_MODEL"),
                api_key=SecretStr(key) if (key := os.getenv("MODERATOR_LLM_API_KEY")) else None,
            )

        try:
            if flow is not None:
                fc_provider = flow.provider.strip().lower()
                if fc_provider not in provider_map:
                    raise ValueError(
                        f"Unknown flow-control provider '{flow.provider}' "
                        f"(expected one of {', '.join(provider_map)})"
                    )
                fc_key = (flow.api_key.get_secret_value() if flow.api_key else None) or os.getenv(
                    f"{fc_provider.upper()}_API_KEY"
                )
                self.llm_client = create_llm_client(
                    provider=provider_map[fc_provider],
                    api_key=fc_key,
                    model=flow.model or config.model,
                )
                print_info(
                    f"Flow-control LLM ready ({flow.provider}: {flow.model or config.model})"
                )
            else:
                # Legacy path: fall back to the debate-wide provider settings.
                # Kept deliberately: user-facing entry points (examples/
                # quick_start.py, run_provider_debate.py, the feishu demos)
                # still configure the Moderator LLM through these
                # DebateConfig fields.
                api_key = (
                    config.api_key.get_secret_value() if config.api_key else None
                ) or os.getenv(f"{config.ai_provider.value.upper()}_API_KEY")
                self.llm_client = create_llm_client(
                    provider=provider_map[config.ai_provider.value],
                    api_key=api_key,
                    model=config.model,
                )
                if self.use_provider_agent:
                    print_info(f"Initialized LLM client (for flow control, model: {config.model})")
                else:
                    print_info(
                        f"Initialized {config.ai_provider.value} client (model: {config.model})"
                    )

        except Exception:
            log_failure(logger, "Flow-control LLM init failed")
            # If using ProviderAgent and LLM init fails, give warning but continue
            if self.use_provider_agent:
                print_warning(
                    "Flow-control LLM disabled (exception details omitted); "
                    "using heuristic termination"
                )
            else:
                print_error("Failed to initialize LLM client; exception details omitted")
                raise

        # Create memory client (before agents, so agents can use it)
        self.memory_client = create_memory_client(config.model_dump())

        if self.memory_client and self.memory_client.enabled:
            print_info("Shared memory enabled (agents_memory)")
        else:
            print_info("Shared memory not enabled")

        # Create research storage (before agents, so agents can use it)
        from agents_debate.utils.research import create_research_storage

        self.research_storage = create_research_storage(self.memory_client)

        # The research toggle only changes behavior for legacy LLM agents
        # (the DebateAgent branch below); on the provider path the CLI's own
        # tool list decides what gets searched, so announcing it there would
        # be false (review 2026-10-04 L-16).
        if not self.use_provider_agent:
            if config.enable_research:
                print_info("Research reports enabled - agents will research before speaking")
            else:
                print_info("Research reports disabled")

        # Create agents
        # Use prebuilt agents if provided, otherwise create from config
        if prebuilt_agents:
            self.agents = prebuilt_agents.copy()
            print_info(f"Using {len(self.agents)} prebuilt agents")
        else:
            for agent_config in config.agents:
                # Create different agent types based on configuration
                is_human = getattr(agent_config, "is_human", False)

                agent: Union[BaseAgent, HumanAgent]
                if is_human:
                    # Create human agent (no LLM client needed)
                    agent = HumanAgent(
                        name=agent_config.name,
                        stance=agent_config.stance,
                        role=agent_config.role,
                        system_prompt=agent_config.system_prompt,
                    )
                elif self.use_provider_agent:
                    # Create ProviderAgent (using Claude Code CLI, etc.)
                    agent = create_provider_agent(
                        name=agent_config.name,
                        persona=agent_config.role,  # role as persona
                        stance=agent_config.stance,
                        provider_type=self.provider_type,
                        provider_config=config.provider_config or {},
                        system_rules=agent_config.system_rules,
                    )
                    # ProviderAgent checks whether a failed CLI call was
                    # interrupted or stopped; bind that check to this run.
                    agent.message_gateway = self.message_gateway
                else:
                    # Create AI agent (using LLM API)
                    agent = DebateAgent(
                        name=agent_config.name,
                        stance=agent_config.stance,
                        role=agent_config.role,
                        llm_client=self.llm_client,
                        temperature=agent_config.temperature,
                        system_prompt=agent_config.system_prompt,
                        research_storage=self.research_storage,
                        enable_research=config.enable_research,
                    )

                self.agents[agent_config.name] = agent

            # Count agent types
        human_count = sum(1 for a in config.agents if getattr(a, "is_human", False))
        ai_count = len(config.agents) - human_count

        print_info(f"Created {len(self.agents)} agents (AI: {ai_count}, Human: {human_count})")

        # Build workflow graph
        self._build_workflow()

        print_success("Debate setup complete")

    def _build_workflow(self) -> None:
        """Build LangGraph workflow"""
        workflow = StateGraph(DebateState)

        # Add moderator node
        moderator = ModeratorNode(
            self.llm_client,
            feishu_chat_id=self.feishu_chat_id,
            feishu_bot_manager=self.feishu_bot_manager,
            message_gateway=self.message_gateway,
        )
        workflow.add_node("moderator", moderator)

        # Add judge node
        judge = JudgeNode(
            self.judge_provider,
            feishu_chat_id=self.feishu_chat_id,
            feishu_bot_manager=self.feishu_bot_manager,
            memory_client=self.memory_client,
            message_gateway=self.message_gateway,
        )
        workflow.add_node("judge_node", judge)

        # One shared citation checker per debate: its request budget and URL
        # cache bound the whole debate, not each agent (plan M5.2).
        if not citation_check.REQUESTS_AVAILABLE:
            print_warning(
                "requests not installed — citation existence checks off; resources stay format_valid-only"
            )
            citation_checker = None
        elif citation_check.citation_checking_enabled():
            citation_checker = citation_check.CitationChecker()
            print_info(
                "Citation existence checks on "
                f"(max {citation_check.DEFAULT_MAX_CHECKS} HEAD probes per debate)"
            )
        else:
            citation_checker = None
            print_info(
                f"Citation existence checks off ({citation_check.DISABLE_ENV_VAR} disabled); "
                "resources stay format_valid-only"
            )

        # Add agent nodes
        for agent_name, agent in self.agents.items():
            node_func = create_agent_node(
                agent, self.memory_client, self.message_gateway, citation_checker
            )
            node_name = f"agent_{agent_name}"
            destinations = tuple(
                ["moderator", "judge_node"] + [f"agent_{name}" for name in self.agents]
            )
            workflow.add_node(
                node_name,
                RunnableLambda(node_func),
                destinations=destinations,
            )
            print_info(f"Added node: {node_name}")

        # Set entry point
        workflow.set_entry_point("moderator")

        # Compile graph
        try:
            self.graph = workflow.compile(checkpointer=self.checkpointer)
            print_info("Workflow graph built")
        except ValueError:
            log_failure(logger, "Graph validation failed")
            # Print all nodes in graph to help debug
            print_warning("Graph validation failed; exception details omitted")
            print_info("Nodes in graph:")
            # Try to get node list
            try:
                nodes = list(workflow.nodes.keys())
                for node in nodes:
                    print_info(f"  - {node}")
            except AttributeError:
                print_warning("Unable to get node list")
            raise

    def stop_all_providers(self) -> None:
        """Stop in-flight provider calls and release provider resources.

        Safe to call at any time (idempotent, skips agents without a
        provider). Signal handlers and run_debate's finally block call
        this so debater CLI subprocesses and scratch dirs do not outlive
        the host process (review 2026-10-04 H-31/M-05).
        """
        providers = [getattr(agent, "provider", None) for agent in self.agents.values()]
        for provider in providers + [self.judge_provider]:
            if provider is not None and hasattr(provider, "cleanup"):
                try:
                    provider.cleanup()
                except Exception:
                    print_warning("Failed to clean up provider; exception details omitted")
                    log_failure(logger, "Provider cleanup failed")

    def run_debate(self, config: Optional[DebateConfig] = None) -> Dict[str, Any]:
        """Run debate

        Args:
            config: Debate configuration, if None use already set configuration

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

        print()
        print_stage_header("init", "Starting debate")

        # A stop before start must not open a memory investigation first.
        if self.message_gateway.check_stop():
            print_info("Debate stop requested before start")
            end_debate(self.message_gateway)
            return {
                "success": False,
                "status": "stopped",
                "error": "Stop requested via message gateway",
            }

        # Start memory investigation
        if self.memory_client and self.memory_client.enabled:
            investigation_id = self.memory_client.start_investigation(self.config.topic)
            if investigation_id:
                print_info(f"Created memory investigation: {investigation_id}")

        # Run workflow
        if not _try_acquire_debate_slot():
            self.stop_all_providers()
            end_debate(self.message_gateway)
            return {
                "success": False,
                "status": "refused",
                "error": f"At most {MAX_CONCURRENT_DEBATES} debates may run concurrently in this process",
                "export_path": None,
            }
        export_path: Optional[str] = None
        try:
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
                export_path = DebateExporter.export_to_json(final_state, aborted=partial_run)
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
            print_error("Debate run failed; exception details omitted")
            log_failure(logger, "Debate run failed")

            # The graph crashed mid-run, but the checkpointer holds every
            # speech delivered so far. Export that partial transcript
            # instead of losing it, tagged aborted so it cannot masquerade
            # as a completed debate's archive (review 2026-10-04 M-08).
            try:
                snapshot = self.graph.get_state(self.thread_config())
                partial_state = getattr(snapshot, "values", None)
                if partial_state and partial_state.get("messages"):
                    from agents_debate.utils.export import DebateExporter

                    export_path = DebateExporter.export_to_json(partial_state, aborted=True)
                    print_info(f"Partial debate exported to: {export_path}")
            except Exception:
                print_warning("Failed to export partial debate; exception details omitted")
                log_failure(logger, "Partial debate export failed")

            self._debate_active = False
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

        # Keep transcript-derived round overlap separate from the flow-control
        # score; the GUI labels the former as overlap, not agreement.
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
) -> Dict[str, Any]:
    """Quick debate

    Args:
        topic: Debate topic
        description: Optional human decision brief shared with participants and Judge
        agents: Agent list, format: [{"name": "...", "stance": "...", "role": "..."}]
               If None, will create default 3 agents
        max_rounds: Maximum rounds

    Returns:
        Debate result
    """
    # Create default agents (if not provided)
    if agents is None:
        agents = [
            {"name": "Alice", "stance": "support", "role": "Supporting Expert"},
            {"name": "Bob", "stance": "oppose", "role": "Opposing Expert"},
            {"name": "Charlie", "stance": "neutral", "role": "Neutral Advisor"},
        ]

    # Create configuration
    agent_configs = [AgentConfig(**a) for a in agents]
    config = DebateConfig(
        topic=topic,
        description=description,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=max_rounds),
        provider_config=provider_config or {},
    )

    # Run debate
    orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type=provider_type)
    orchestrator.setup(config)
    return orchestrator.run_debate()
