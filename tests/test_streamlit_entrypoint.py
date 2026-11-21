"""Headless smoke coverage for the Streamlit app entry point."""

import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


def test_home_and_configure_navigation_render_without_app_exceptions(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]
    fixture_cli = repo / "tests" / "acceptance" / "fixtures" / "fake_claude_cli.py"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "claude").symlink_to(fixture_cli)

    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "outputs"))

    app = AppTest.from_file(str(repo / "gui" / "app.py"), default_timeout=20).run()

    assert not app.exception
    assert [button.label for button in app.button] == [
        "开始配置 →",
        "查看实况 →",
        "查看结果 →",
        "查看飞书接入 →",
    ]

    app.selectbox[0].select("English").run()
    assert [button.label for button in app.button] == [
        "Configure debate →",
        "Open live debate →",
        "View results →",
        "Set up Feishu →",
    ]

    app.selectbox[0].select("中文").run()
    app.button[0].click().run()

    assert not app.exception
    assert any(button.label == "🚀 开始辩论" for button in app.button)


def test_configure_text_limits_match_model_validation(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]
    fixture_cli = repo / "tests" / "acceptance" / "fixtures" / "fake_claude_cli.py"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "claude").symlink_to(fixture_cli)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")

    app = AppTest.from_string(
        "from gui.app import initialize_session_state, page_configure\n"
        "initialize_session_state()\n"
        "page_configure()\n",
        default_timeout=20,
    ).run()
    app.radio[0].set_value("custom").run()

    expected_limits = {
        "topic_input": 2_000,
        "agent_name_0": 80,
        "agent_role_0": 3000,
    }
    widgets = [*app.text_input, *app.text_area]
    actual = {widget.key: widget.proto.max_chars for widget in widgets}
    assert {key: actual[key] for key in expected_limits} == expected_limits
    # No model API key field (golden rule 1, row 3.2).
    assert not [key for key in actual if key and key.startswith("flow_llm")]
    assert not [w for w in app.text_input if w.proto.type == w.proto.PASSWORD]
    assert not app.exception


def test_finished_debate_live_page_hides_controls_and_keeps_terminal_status(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1]
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "outputs"))

    app = AppTest.from_file(str(repo / "gui" / "app.py"), default_timeout=20).run()
    app.session_state["debate_finished"] = True
    app.session_state["message_gateway"].request_stop()

    # Home's Live shortcut must still allow opening the terminal run's page.
    app.button[1].click().run()

    assert not app.exception
    assert not any(
        label in button.label.lower()
        for button in app.button
        for label in ("pause", "resume", "stop", "暂停", "继续", "停止")
    )
    assert any(metric.value == "🏁 已完成" for metric in app.metric)


def test_live_pause_resume_stop_buttons_update_visible_state_and_stop_provider():
    script = """
import streamlit as st
from types import SimpleNamespace
from agents_debate.core.message_gateway import MessageGateway
from gui.app import initialize_session_state, page_live

class Provider:
    def __init__(self): self.stop_calls = 0
    def stop(self): self.stop_calls += 1

if not st.session_state.get("_control_test_initialized"):
    initialize_session_state()
    st.session_state.language = "English"
    st.session_state.message_gateway = MessageGateway()
    st.session_state.debate_running = True
    st.session_state.debate_paused = False
    st.session_state.debate_finished = False
    st.session_state.debate_stopping = False
    st.session_state.orchestrator = SimpleNamespace(agents={"A": SimpleNamespace(provider=Provider())})
    st.session_state._control_test_initialized = True
page_live()
"""
    app = AppTest.from_string(script, default_timeout=20).run()
    assert not app.exception
    assert any(button.label == "⏸️ Pause" for button in app.button)
    assert any(metric.value == "🟢 Running" for metric in app.metric)

    app.button[0].click().run()
    assert not app.exception
    assert app.session_state["debate_paused"] is True
    assert app.session_state["message_gateway"].get_status()["paused"] is True
    assert any(metric.value == "🟡 Paused" for metric in app.metric)
    assert any("current agent finishes this speech" in info.value for info in app.info)

    app.button[1].click().run()
    assert not app.exception
    assert app.session_state["debate_paused"] is False
    assert app.session_state["message_gateway"].get_status()["paused"] is False
    assert any(metric.value == "🟢 Running" for metric in app.metric)

    app.button[2].click().run()
    assert not app.exception
    assert app.session_state["message_gateway"].check_stop() is True
    assert app.session_state["debate_stopping"] is True
    assert app.session_state["orchestrator"].agents["A"].provider.stop_calls == 1
    assert any(metric.value == "🟠 Stopping…" for metric in app.metric)
    assert any("in-flight speech has been aborted" in warning.value for warning in app.warning)


@pytest.mark.parametrize("language", ["中文", "English"])
def test_agent_config_default_and_custom_modes_render(language):
    app = AppTest.from_string(
        f"from gui.app import render_agent_config\nrender_agent_config({language!r})\n",
        default_timeout=20,
    ).run()

    assert not app.exception
    assert app.radio[0].value == "default"
    app.radio[0].set_value("custom").run()

    assert not app.exception
    stance_selects = [select for select in app.selectbox]
    assert len(stance_selects) == 3
    assert all(
        select.options == ["👍 support", "👎 oppose", "🤔 neutral"] for select in stance_selects
    )


def test_gui_entry_point_loads_dotenv(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("AD_GUI_DOTENV_PROBE=loaded\n", encoding="utf-8")
    monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)
    monkeypatch.delenv("AD_GUI_DOTENV_PROBE", raising=False)
    script = f"""
from gui import app as gui
gui._ENV_FILE = {str(env_file)!r}
gui.main()
"""
    try:
        app = AppTest.from_string(script, default_timeout=20).run()
        assert not app.exception
        assert os.environ.get("AD_GUI_DOTENV_PROBE") == "loaded"
    finally:
        os.environ.pop("AD_GUI_DOTENV_PROBE", None)


def test_refreshed_session_with_owner_token_reattaches_to_running_debate():
    script = """
import streamlit as st
from types import SimpleNamespace
from agents_debate.core.message_gateway import MessageGateway
from gui import app as gui

runs = gui.get_runtime_store()["runs"]
runs["old-session"] = {
    "orchestrator": SimpleNamespace(message_gateway=MessageGateway()),
    "runner": SimpleNamespace(status="running"),
    "thread_cfg": {},
    "owner_session_id": "old-session",
    "owner_principal_id": None,
    "run_id": "run-1",
    "owner_token": "secret-owner-token",
    "max_rounds": 3,
    "started_at": 0,
}
gui.initialize_session_state()
runs.pop("old-session")  # the runtime store outlives this test
"""
    app = AppTest.from_string(script, default_timeout=20)
    app.query_params["debate"] = "run-1"
    app.query_params["owner"] = "secret-owner-token"
    app.run()
    assert not app.exception
    assert app.session_state["debate_running"] is True
    assert app.session_state["_runtime_key"] == "old-session"

    stranger = AppTest.from_string(script, default_timeout=20)
    stranger.query_params["debate"] = "run-1"
    stranger.query_params["owner"] = "wrong-token"
    stranger.run()
    assert not stranger.exception
    assert stranger.session_state["debate_running"] is False
    assert stranger.session_state["_runtime_unavailable"] is True
