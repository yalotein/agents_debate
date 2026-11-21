"""Secret config fields are SecretStr and never enter the debate state (RC-28, DSEC-10)."""

import json
from types import SimpleNamespace
from unittest import mock

from agents_debate.core.config import DebateConfig
from agents_debate.core.message_gateway import reset_message_gateway
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.utils.memory import MemoryClient, create_memory_client


class CaptureGraph:
    """Records the initial state, then stops the run."""

    def __init__(self):
        self.state = None

    def invoke(self, state, config=None):
        self.state = state
        raise RuntimeError("stop after capture")

    def get_state(self, config):
        return SimpleNamespace(values=self.state)


def test_secrets_stay_out_of_state_and_reach_their_clients(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
    reset_message_gateway()
    config = DebateConfig(
        topic="secrets",
        api_key="LEGACY_KEY_CANARY",
        memory={"enabled": False, "dsn": "postgresql://u:DSN_CANARY@h/db", "api_key": "MEM_CANARY"},
        flow_control={"provider": "openrouter", "api_key": "FLOW_KEY_CANARY"},
    )
    assert "CANARY" not in repr(config)

    orchestrator = DebateOrchestrator()
    orchestrator.setup(config)
    assert orchestrator.llm_client.client.api_key == "FLOW_KEY_CANARY"
    graph = CaptureGraph()
    orchestrator.graph = graph
    orchestrator.run_debate()

    assert graph.state is not None
    state_config = graph.state["config"]
    assert "CANARY" not in json.dumps(state_config, default=str)
    assert "api_key" not in state_config
    assert not {"dsn", "api_key"} & set(state_config["memory"])
    assert "api_key" not in state_config["flow_control"]


def test_memory_client_gets_plain_dsn_from_config_dump():
    config = DebateConfig(
        topic="m", memory={"enabled": True, "dsn": "postgresql://cfg", "api_key": "k"}
    )
    with mock.patch.object(MemoryClient, "__init__", return_value=None) as init:
        create_memory_client(config.model_dump())
    assert init.call_args.kwargs["dsn"] == "postgresql://cfg"
    assert init.call_args.kwargs["api_key"] == "k"


def test_gui_worker_initial_state_also_drops_secret_fields():
    """Review F3: the GUI builds its own initial state; its config dump must
    exclude SECRET_FIELDS too, or a typed key lands in every checkpoint."""
    import ast
    from pathlib import Path

    tree = ast.parse((Path(__file__).resolve().parents[1] / "gui" / "app.py").read_text())
    dumps = [
        ast.unparse(keyword.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "create_initial_state"
        for keyword in node.keywords
        if keyword.arg == "config"
    ]
    assert dumps == ["config.model_dump(exclude=SECRET_FIELDS)"]
