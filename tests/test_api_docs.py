import inspect
from enum import Enum
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    MemoryConfig,
    TerminationConfig,
    WorkspaceConfig,
)
from agents_debate.engine import DebateOrchestrator, quick_debate
import agents_debate.engine.run as orchestrator_module
from agents_debate.utils.memory import MemoryClient

DOC = (Path(__file__).resolve().parents[1] / "docs" / "api.md").read_text(encoding="utf-8")


def test_removed_webhook_and_control_routes_are_documented_as_gone():
    """Row 5.6: the webhook server and its control routes are deleted; the doc says so. The
    only Feishu code left is the bridge of row 10.1, an ordinary client of the API (D2)."""
    root = Path(__file__).resolve().parents[1] / "agents_debate"
    old = [p for p in root.glob("**/feishu*.py") if p.parent != root / "bridges"]
    assert not (root / "server").exists() and not old
    gone = DOC.split("## Removed: the webhook server")[1]
    assert "/api/control/*" in gone and "debates.stop" in gone


def _signature_without_annotations(callable_, *, omit_self=False, name=None):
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
    return f"{name or callable_.__qualname__}({', '.join(formatted)})"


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
        # setup() is inherited from engine.graph.DebateGraph; users call it on the orchestrator.
        owner, _, method = callable_.__qualname__.rpartition(".")
        name = f"DebateOrchestrator.{method}" if owner == "DebateGraph" else None
        signature = _signature_without_annotations(
            callable_, omit_self=callable_ is not DebateOrchestrator, name=name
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
    assert "`state`, `conclusion`, `synthesis`, `summary`, and `memory`" in normalized_doc
    assert (
        "`status` is one of `completed`, `aborted` (a speech failed), `stopped` "
        "(a human stop), `failed` (the run crashed) or `refused`; `success` is `True` only "
        "for `completed`." in normalized_doc
    )
    assert "Calling `run_debate()` before `setup()` raises `RuntimeError`." in normalized_doc
    assert "`MemoryClient.record_finding()` returns a boolean." in DOC

    with pytest.raises(RuntimeError, match=r"Please call setup\(\) first"):
        DebateOrchestrator().run_debate()


def _configured_orchestrator():
    orchestrator = DebateOrchestrator()
    orchestrator.setup(
        DebateConfig(
            topic="API contract branch",
            agents=[AgentConfig(name="Agent", stance="neutral")],
        ),
        prebuilt_agents={"Agent": SimpleNamespace(provider=None)},
    )
    return orchestrator


def test_prestart_stop_matches_documented_failure_contract():
    orchestrator = _configured_orchestrator()
    orchestrator.stop.set()
    result = orchestrator.run_debate()

    assert result == {"success": False, "status": "stopped", "error": "Stop requested"}
    assert not orchestrator.stop.is_set()  # no stop sticks to the next run


def test_capacity_refusal_matches_documented_result_and_cleans_provider(monkeypatch):
    class Provider:
        def __init__(self):
            self.cleaned = 0

        def cleanup(self):
            self.cleaned += 1

    provider = Provider()
    orchestrator = _configured_orchestrator()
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
    }
    assert provider.cleaned == 1
    assert graph_called is False


def test_run_failure_returns_sanitized_documented_shape(monkeypatch):
    secret = "PRIVATE_PROVIDER_EXCEPTION_CANARY"
    orchestrator = DebateOrchestrator()
    orchestrator.config = DebateConfig(topic="return-shape test")

    def fail_invoke(*_args, **_kwargs):
        raise RuntimeError(secret)

    orchestrator.graph = SimpleNamespace(
        invoke=fail_invoke,
        get_state=lambda *_args, **_kwargs: SimpleNamespace(values=None),
    )
    result = orchestrator.run_debate()

    assert set(result) == {"success", "status", "state", "error"}
    assert result["state"] == {}
    assert result["success"] is False
    assert result["status"] == "failed"
    assert result["error"] == "Debate run failed; exception details omitted"
    assert secret not in str(result)


def test_documented_configuration_defaults_match_runtime_models():
    termination = TerminationConfig()
    memory = MemoryConfig()
    assert termination.model_dump() == {"max_rounds": 5, "early_stop": True}
    assert memory.enabled is None
    assert "`enabled=None` (auto-enable from `AGENTS_MEMORY_DSN`; explicit `False` opts out)" in DOC
    assert "`max_rounds=5` (1–20)" in DOC


def test_every_configuration_model_field_and_default_is_documented():
    models = (
        DebateConfig,
        AgentConfig,
        TerminationConfig,
        MemoryConfig,
        WorkspaceConfig,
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
