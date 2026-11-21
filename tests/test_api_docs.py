import inspect
from enum import Enum
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    FlowControlConfig,
    MemoryConfig,
    TerminationConfig,
    WorkspaceConfig,
)
from agents_debate.orchestrator import DebateOrchestrator, quick_debate
from agents_debate.core.message_gateway import MessageGateway
import agents_debate.orchestrator as orchestrator_module
from agents_debate.server.webhook_server import create_app
from agents_debate.utils.memory import MemoryClient

DOC = (Path(__file__).resolve().parents[1] / "docs" / "api.md").read_text(encoding="utf-8")


def test_documented_http_routes_match_runtime_route_surface():
    app = create_app(bot_manager=object(), verification_tokens={"bot_0": "secret"})
    runtime_routes = {
        f"{method} {route.path}"
        for route in app.routes
        for method in (getattr(route, "methods", None) or set())
        if method not in {"HEAD", "OPTIONS"}
    }

    expected = {
        "GET /",
        "GET /health",
        "POST /webhook/feishu/{bot_id}",
        "POST /api/control/pause",
        "POST /api/control/resume",
        "POST /api/control/stop",
        "GET /api/status",
    }
    assert runtime_routes == expected
    assert all(route in DOC for route in runtime_routes)


def test_resume_route_documents_atomic_message_delivery_before_waking_graph():
    resume_contract = next(line for line in DOC.splitlines() if "POST /api/control/resume" in line)

    assert "atomically registered" in resume_contract
    assert "capped interrupt" in resume_contract
    assert "before the paused graph is released" in resume_contract
    assert "next agent cannot pass its interrupt check first" in resume_contract


def _signature_without_annotations(callable_, *, omit_self=False):
    signature = inspect.signature(callable_)
    params = list(signature.parameters.values())
    if omit_self and params and params[0].name == "self":
        params = params[1:]

    formatted = []
    for param in params:
        if param.default is inspect.Parameter.empty:
            formatted.append(param.name)
        else:
            formatted.append(f"{param.name}={param.default!r}")
    return f"{callable_.__qualname__}({', '.join(formatted)})"


def test_api_documented_signatures_and_defaults_match_runtime():
    public_calls = (
        DebateOrchestrator,
        DebateOrchestrator.setup,
        DebateOrchestrator.run_debate,
        quick_debate,
        MemoryClient,
        MemoryClient.record_finding,
        MemoryClient.recall_investigation,
    )

    for callable_ in public_calls:
        signature = _signature_without_annotations(
            callable_, omit_self=callable_ is not DebateOrchestrator
        )
        assert signature in DOC


def test_api_docs_use_actual_result_and_recall_shapes():
    assert 'result["state"]["termination_status"]' in DOC
    assert 'result["termination_status"]' not in DOC
    assert "what_matters_now / decided / findings / why" in DOC
    assert "what_matters_now / decided / still_open / why" not in DOC


def test_api_docs_place_provider_config_on_debate_config():
    assert 'provider_config={"model": "sonnet"' in DOC
    assert "`provider_config` belongs to `DebateConfig`" in DOC


def test_documented_result_and_precondition_error_shapes_match_runtime():
    normalized_doc = " ".join(DOC.splitlines())
    assert "`state`, `conclusion`, `summary`, and `export_path`" in normalized_doc
    assert (
        "`status` is one of `completed`, `aborted` (a speech failed), `stopped` "
        "(a human stop), `failed` (the run crashed) or `refused`; `success` is `True` only "
        "for `completed`." in normalized_doc
    )
    assert "exits 0 for `completed`, 3 for `aborted` or `stopped`, and 1" in normalized_doc
    assert "Calling `run_debate()` before `setup()` raises `RuntimeError`." in normalized_doc
    assert "`MemoryClient.record_finding()` returns a boolean." in DOC

    with pytest.raises(RuntimeError, match=r"Please call setup\(\) first"):
        DebateOrchestrator().run_debate()


def _configured_orchestrator(gateway):
    orchestrator = DebateOrchestrator(use_provider_agent=True, message_gateway=gateway)
    orchestrator.setup(
        DebateConfig(
            topic="API contract branch",
            agents=[AgentConfig(name="Agent", stance="neutral")],
            enable_research=False,
        ),
        prebuilt_agents={"Agent": SimpleNamespace(provider=None)},
    )
    return orchestrator


def test_prestart_stop_matches_documented_failure_contract():
    gateway = MessageGateway()
    gateway.request_stop()
    result = _configured_orchestrator(gateway).run_debate()

    assert result == {
        "success": False,
        "status": "stopped",
        "error": "Stop requested via message gateway",
    }


def test_capacity_refusal_matches_documented_result_and_cleans_provider(monkeypatch):
    class Provider:
        def __init__(self):
            self.cleaned = 0

        def cleanup(self):
            self.cleaned += 1

    provider = Provider()
    gateway = MessageGateway()
    orchestrator = _configured_orchestrator(gateway)
    orchestrator.agents["Agent"].provider = provider
    graph_called = False

    def forbidden_invoke(*_args, **_kwargs):
        nonlocal graph_called
        graph_called = True
        raise AssertionError("capacity refusal must not invoke the graph")

    orchestrator.graph = SimpleNamespace(invoke=forbidden_invoke)
    monkeypatch.setattr(orchestrator_module, "_try_acquire_debate_slot", lambda: False)
    result = orchestrator.run_debate()

    assert result == {
        "success": False,
        "status": "refused",
        "error": "At most 2 debates may run concurrently in this process",
        "export_path": None,
    }
    assert provider.cleaned == 1
    assert graph_called is False


def test_run_failure_returns_sanitized_documented_shape(monkeypatch):
    secret = "PRIVATE_PROVIDER_EXCEPTION_CANARY"
    orchestrator = DebateOrchestrator()
    orchestrator.config = DebateConfig(topic="return-shape test")
    orchestrator.message_gateway = SimpleNamespace(check_stop=lambda: False)

    def fail_invoke(*_args, **_kwargs):
        raise RuntimeError(secret)

    orchestrator.graph = SimpleNamespace(
        invoke=fail_invoke,
        get_state=lambda *_args, **_kwargs: SimpleNamespace(values=None),
    )
    result = orchestrator.run_debate()

    assert set(result) == {"success", "status", "error", "export_path"}
    assert result["success"] is False
    assert result["status"] == "failed"
    assert result["error"] == "Debate run failed; exception details omitted"
    assert secret not in str(result)


def test_documented_configuration_defaults_match_runtime_models():
    termination = TerminationConfig()
    flow = FlowControlConfig()
    memory = MemoryConfig()
    assert termination.model_dump() == {
        "max_rounds": 5,
        "consensus_threshold": 0.95,
        "convergence_threshold": 0.85,
        "idle_rounds": 2,
        "enable_early_termination": True,
    }
    assert flow.provider == "openrouter"
    assert memory.enabled is None
    assert "`enabled=None` (auto-enable from `AGENTS_MEMORY_DSN`; explicit `False` opts out)" in DOC
    assert "`max_rounds=5` (1–20)" in DOC
    assert "`consensus_threshold=0.95`" in DOC
    assert "`convergence_threshold=0.85`" in DOC
    assert "`idle_rounds=2`" in DOC
    assert "`enable_early_termination=True`" in DOC
    assert "`provider='openrouter'`" in DOC


def test_every_configuration_model_field_and_default_is_documented():
    models = (
        DebateConfig,
        AgentConfig,
        TerminationConfig,
        MemoryConfig,
        WorkspaceConfig,
        FlowControlConfig,
    )
    rows = {
        model.__name__: next(
            line for line in DOC.splitlines() if line.startswith(f"| `{model.__name__}` |")
        )
        for model in models
    }
    factory_defaults = {
        (DebateConfig, "agents"): "[]",
        (DebateConfig, "termination"): "TerminationConfig()",
        (DebateConfig, "memory"): "MemoryConfig()",
        (WorkspaceConfig, "background_docs"): "[]",
        (WorkspaceConfig, "reference_links"): "[]",
        (WorkspaceConfig, "initial_facts"): "[]",
    }

    for model in models:
        row = rows[model.__name__]
        for name, field in model.model_fields.items():
            assert f"`{name}" in row, f"{model.__name__}.{name} is missing from docs/api.md"
            if field.is_required():
                expected = f"`{name}` (required"
            elif field.default_factory is not None:
                expected = f"`{name}={factory_defaults[(model, name)]}`"
            else:
                default = field.default
                if isinstance(default, Enum):
                    default = default.value
                expected = f"`{name}={default!r}`"
            assert expected in row, f"{model.__name__}.{name} default is stale: expected {expected}"
