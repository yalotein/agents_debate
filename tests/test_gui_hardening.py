"""GUI hardening (plan M4.6).

Three behaviors from the 2026-10-04 review (M-15 and the outputs/ scatter):

- outputs/ anchoring: exports default to a repo-root-anchored directory
  (derived from the package, never the process cwd), with
  AGENTS_DEBATE_OUTPUTS_DIR as the override; the GUI archive scanner reads
  the same directory.
- owner-session guard: only the browser session that started a debate
  controls it; other sessions spectate read-only.
- finished-on-stop: a stop-requested kill in the GUI worker thread is a
  normal finish, not an error.

gui/app.py renders at import time (bare-mode streamlit calls), so only its
pure decision helpers are exercised here, against fakes.
"""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents_debate.core.state import create_initial_state, create_message
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.utils import export as export_module
from agents_debate.utils.export import DebateExporter, get_outputs_dir


def make_state(topic: str = "anchoring"):
    state = create_initial_state(
        topic=topic, agents=[{"name": "A", "stance": "neutral"}], config={}
    )
    state["messages"] = [create_message(agent_name="A", content="hello", state=state)]
    return state


@pytest.fixture(scope="module")
def gui():
    """Import gui/app.py without running streamlit (bare mode tolerates it)."""
    app_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    spec = importlib.util.spec_from_file_location("agents_debate_gui_app_test", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestOutputsAnchoring:
    def test_env_override_wins_for_debate_export(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        path = DebateExporter.export_to_json(make_state())
        assert Path(path).parent == tmp_path
        assert json.loads(Path(path).read_text())["metadata"]["topic"] == "anchoring"

    def test_env_override_wins_for_messages_export(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        path = DebateExporter.export_messages_only(make_state())
        assert Path(path).parent == tmp_path

    def test_default_is_repo_root_anchored_not_cwd(self, tmp_path, monkeypatch):
        monkeypatch.delenv("AGENTS_DEBATE_OUTPUTS_DIR", raising=False)
        monkeypatch.chdir(tmp_path)
        default = get_outputs_dir()
        expected = Path(export_module.__file__).resolve().parents[2] / "outputs"
        assert default == expected
        assert default.is_absolute()
        assert tmp_path not in default.parents

    def test_default_export_does_not_litter_cwd(self, tmp_path, monkeypatch):
        monkeypatch.delenv("AGENTS_DEBATE_OUTPUTS_DIR", raising=False)
        monkeypatch.chdir(tmp_path)
        path = DebateExporter.export_to_json(make_state())
        assert not (tmp_path / "outputs").exists()
        assert Path(path).exists()
        Path(path).unlink()  # default target is the real repo outputs/ — clean up

    def test_gui_archive_scanner_reads_anchored_dir(self, gui, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        DebateExporter.export_to_json(make_state(topic="archived topic"))
        archives = gui._list_archived_debates()
        assert [a["topic"] for a in archives] == ["archived topic"]


class TestOwnerSessionGuard:
    def test_second_session_is_spectator(self, gui):
        assert (
            gui.resolve_session_role("owner-session", "other-session", debate_running=True)
            == "spectator"
        )

    def test_owner_session_refresh_keeps_control(self, gui):
        assert gui.resolve_session_role("owner-session", "owner-session", True) == "owner"

    def test_unowned_debate_grants_control(self, gui):
        assert gui.resolve_session_role(None, "other-session", True) == "owner"

    def test_unreadable_session_id_fails_open(self, gui):
        # Same-tab refresh reattachment must keep working even when the
        # session id cannot be read: fail open, not into spectator mode.
        assert gui.resolve_session_role("owner-session", None, True) == "owner"

    def test_no_running_debate_grants_control(self, gui):
        assert gui.resolve_session_role("owner-session", "other-session", False) == "owner"


class FakeGateway:
    def __init__(self, stop_requested):
        self.stop_requested = stop_requested

    def check_stop(self):
        return self.stop_requested


class FakeCheckpointGraph:
    def __init__(self, values=None, raise_on_get=False):
        self.values = values if values is not None else {}
        self.raise_on_get = raise_on_get

    def get_state(self, config):
        if self.raise_on_get:
            raise RuntimeError("checkpoint gone")
        return SimpleNamespace(values=self.values)


class FakeOrchestrator:
    def __init__(self, graph, stop_requested, summary_raises_on_empty=False):
        self.graph = graph
        self.message_gateway = FakeGateway(stop_requested)
        self.summary_raises_on_empty = summary_raises_on_empty

    def _extract_conclusion(self, state):
        return "synthetic conclusion"

    def _create_summary(self, state):
        # The real _create_summary does state["agents"]/state["topic"] and
        # raises on an empty (unreadable-checkpoint) state.
        if self.summary_raises_on_empty and not state:
            raise KeyError("agents")
        return {"rounds": state.get("current_round", 0)}


class TestFinishedOnStop:
    def test_graph_stop_path_completes_normally(self, monkeypatch, tmp_path):
        """Stop clicked mid-debate must unwind through judge_node, not crash.

        This is the path the GUI worker mirrors: graph.invoke returning
        normally is what makes runner.status "finished" and the UI show the
        finished banner. The agent requests stop mid-generation, like the
        GUI's stop button killing the in-flight speech.
        """
        import contextlib
        import io

        from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
        from agents_debate.core.message_gateway import get_message_gateway, reset_message_gateway

        class StopMidDebateAgent:
            def __init__(self, name, seed=0):
                self.name = name
                self.stance = "neutral"
                self.role = "participant"
                self.provider = None

            def generate_response(self, state, memory_context=None):
                get_message_gateway().request_stop()
                return (f"{self.name} managed one speech", [])

        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        reset_message_gateway()
        config = DebateConfig(
            topic="stop path",
            agents=[AgentConfig(name=n, role="participant") for n in ("A0", "A1")],
            termination=TerminationConfig(max_rounds=5),
        )
        orchestrator = DebateOrchestrator(use_provider_agent=True)
        with contextlib.redirect_stdout(io.StringIO()):
            orchestrator.setup(
                config,
                prebuilt_agents={n: StopMidDebateAgent(n) for n in ("A0", "A1")},
            )
            result = orchestrator.run_debate()

        assert result["success"], result.get("error")
        status = result["state"]["termination_status"]
        assert "stop" in (status.get("reason") or "").lower()
        speeches = [m for m in result["state"]["messages"] if m["agent_name"] in ("A0", "A1")]
        assert len(speeches) < 2 * 5, "stop did not end the debate early"
        assert any(m["agent_name"] == "Judge" for m in result["state"]["messages"])

    def test_stop_requested_exception_becomes_finished(self, gui):
        state = {"messages": ["m1"], "current_round": 2}
        orch = FakeOrchestrator(FakeCheckpointGraph(state), stop_requested=True)
        status, result, error = gui.finalize_worker_after_exception(orch, {}, "killpg broke")
        assert status == "finished"
        assert error is None
        assert result["success"] is True
        assert result["state"] == state
        assert result["conclusion"] == "synthetic conclusion"

    def test_real_crash_stays_error(self, gui):
        orch = FakeOrchestrator(FakeCheckpointGraph(), stop_requested=False)
        status, result, error = gui.finalize_worker_after_exception(orch, {}, "boom")
        assert status == "error"
        assert result is None
        assert error == "boom"

    def test_unreadable_checkpoint_still_finished(self, gui):
        orch = FakeOrchestrator(
            FakeCheckpointGraph(raise_on_get=True),
            stop_requested=True,
            summary_raises_on_empty=True,
        )
        status, result, error = gui.finalize_worker_after_exception(orch, {}, "x")
        assert status == "finished"
        assert error is None
        assert result["state"] == {}
        assert result["summary"] == {}
