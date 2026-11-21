"""GUI hardening (plan M4.6).

Three behaviors from the 2026-10-04 review (M-15 and the outputs/ scatter):

- outputs/ anchoring: exports default to a repo-root-anchored directory
  (derived from the package, never the process cwd), with
  AGENTS_DEBATE_OUTPUTS_DIR as the override; the GUI archive scanner reads
  the same directory.
- owner-session guard: only the browser session that started a debate
  controls it; other sessions spectate read-only.
- authenticated GUI archives are stored under the trusted principal scope and
  cannot be loaded across users.
- finished-on-stop: a stop-requested kill in the GUI worker thread is a
  normal finish, not an error.

gui/app.py renders at import time (bare-mode streamlit calls), so only its
pure decision helpers are exercised here, against fakes.
"""

import importlib.util
import io
import json
import threading
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from rich.console import Console

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    FlowControlConfig,
    MemoryConfig,
    TerminationConfig,
    WorkspaceConfig,
)
from agents_debate.core.state import AgentStance, create_initial_state, create_message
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

    def test_explicit_output_directory_override_is_honored(self, tmp_path):
        scoped = tmp_path / "users" / "principal-a"
        path = DebateExporter.export_to_json(make_state(), output_dir=scoped)

        assert Path(path).parent == scoped
        assert json.loads(Path(path).read_text())["metadata"]["topic"] == "anchoring"

    def test_authenticated_gui_archive_isolation(self, gui, tmp_path, monkeypatch):
        from types import SimpleNamespace

        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        monkeypatch.setenv("AGENTS_DEBATE_TRUSTED_USER_HEADER", "X-Authenticated-Subject")
        monkeypatch.setenv("AGENTS_DEBATE_USER_ID_SECRET", "x" * 32)
        fake_st = SimpleNamespace(session_state={"authenticated_principal_id": "alice"})
        monkeypatch.setattr(gui, "st", fake_st)

        alice_dir = gui._gui_archive_dir()
        alice_path = DebateExporter.export_to_json(
            make_state("Alice private archive"), output_dir=alice_dir
        )
        assert Path(alice_path).parent == alice_dir

        fake_st.session_state["authenticated_principal_id"] = "bob"
        bob_dir = gui._gui_archive_dir()
        assert bob_dir != alice_dir
        assert gui._scan_archived_debates() == ([], 0)
        assert gui._load_archived_result(alice_path) is None

    def test_env_override_wins_for_messages_export(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        path = DebateExporter.export_messages_only(make_state())
        assert Path(path).parent == tmp_path

    def test_messages_export_is_private_and_omits_config_secrets(self, tmp_path):
        state = make_state()
        state["config"].update(
            {
                "api_key": "PRIVATE_API_KEY_CANARY",
                "internal_prompt": "PRIVATE_PROMPT_CANARY",
                "memory": {"dsn": "postgres://user:PRIVATE_DSN_CANARY@example.test/db"},
            }
        )
        path = Path(
            DebateExporter.export_messages_only(state, output_path=str(tmp_path / "messages.json"))
        )

        assert path.stat().st_mode & 0o777 == 0o600
        assert json.loads(path.read_text(encoding="utf-8")) == [
            {
                "agent": "A",
                "content": "hello",
                "timestamp": state["messages"][0]["timestamp"],
                "round": state["messages"][0].get("round_number"),
                "stage": (
                    state["messages"][0]["stage"].value
                    if hasattr(state["messages"][0]["stage"], "value")
                    else str(state["messages"][0]["stage"])
                ),
                "stance": state["messages"][0].get("agent_stance"),
            }
        ]
        serialized = path.read_text(encoding="utf-8")
        for canary in ("PRIVATE_API_KEY_CANARY", "PRIVATE_PROMPT_CANARY", "PRIVATE_DSN_CANARY"):
            assert canary not in serialized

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

    def test_finished_debate_exposes_archive_write_failure(self, gui, monkeypatch):
        result = {"success": True, "state": make_state(), "summary": {}}
        runner = SimpleNamespace(status="finished", final_synced=False, result=result)
        session_state = SimpleNamespace(
            debate_runner=runner,
            debate_thread_cfg=None,
            orchestrator=None,
            debate_running=True,
            debate_paused=False,
            debate_finished=False,
            debate_stopping=False,
            debate_result=None,
            debate_messages=[],
            current_round=0,
            current_stage="initialization",
            archive_save_error=False,
        )
        monkeypatch.setattr(gui, "st", SimpleNamespace(session_state=session_state))
        monkeypatch.setattr(
            DebateExporter,
            "export_to_json",
            lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("disk full")),
        )

        assert gui.sync_debate_messages() is True
        assert session_state.debate_result["success"] is True
        assert session_state.archive_save_error is True

    def test_results_page_renders_archive_write_warning(self, gui, monkeypatch):
        class FakeStreamlit:
            def __init__(self):
                self.session_state = SimpleNamespace(
                    language="English",
                    debate_finished=True,
                    archive_save_error=True,
                    debate_result={
                        "success": True,
                        "summary": {"topic": "storage fixture", "rounds": 1},
                        "conclusion": "fixture conclusion",
                        "messages": [],
                    },
                )
                self.warnings = []

            def __getattr__(self, name):
                if name == "columns":
                    return lambda count: [nullcontext() for _ in range(count)]
                if name == "expander":
                    return lambda *_args, **_kwargs: nullcontext()
                if name == "warning":
                    return self.warnings.append
                if name == "button":
                    return lambda *_args, **_kwargs: False
                return lambda *_args, **_kwargs: None

        fake = FakeStreamlit()
        monkeypatch.setattr(gui, "st", fake)
        monkeypatch.setattr(gui, "_scan_archived_debates", lambda: ([], 0))

        gui.page_result()

        assert any("archive could not be saved" in warning for warning in fake.warnings)

    @pytest.mark.parametrize("language", ["English", "中文"])
    def test_results_page_retries_failed_archive_export_and_clears_warning(
        self, gui, monkeypatch, language, tmp_path
    ):
        state = make_state(topic="retry archive")

        class FakeStreamlit:
            def __init__(self):
                self.session_state = SimpleNamespace(
                    language=language,
                    debate_finished=True,
                    archive_save_error=True,
                    debate_result={
                        "success": True,
                        "state": state,
                        "summary": {"topic": "retry archive", "rounds": 1},
                        "conclusion": "fixture conclusion",
                        "messages": [],
                    },
                )
                self.warnings = []
                self.successes = []

            def __getattr__(self, name):
                if name == "columns":
                    return lambda count: [nullcontext() for _ in range(count)]
                if name == "expander":
                    return lambda *_args, **_kwargs: nullcontext()
                if name == "warning":
                    return self.warnings.append
                if name == "success":
                    return self.successes.append
                if name == "button":
                    expected_label = gui.get_text(language, "export_button")
                    return lambda label: label == expected_label
                return lambda *_args, **_kwargs: None

        fake = FakeStreamlit()
        monkeypatch.setattr(gui, "st", fake)
        monkeypatch.setattr(gui, "_scan_archived_debates", lambda: ([], 0))
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))

        gui.page_result()

        archives = list(tmp_path.glob("*.json"))
        assert len(archives) == 1
        assert json.loads(archives[0].read_text())["metadata"]["topic"] == "retry archive"
        assert gui.get_text(language, "archive_save_failed") in fake.warnings
        assert fake.session_state.archive_save_error is False
        expected_success = gui.get_text(language, "export_ok").format(path=str(archives[0]))
        assert expected_success in fake.successes

    @pytest.mark.parametrize("language", ["English", "中文"])
    def test_empty_current_result_with_archives_prompts_archive_selection(
        self, gui, monkeypatch, language
    ):
        class FakeStreamlit:
            def __init__(self):
                self.session_state = SimpleNamespace(
                    language=language, debate_finished=False, debate_result=None
                )
                self.infos = []

            def __getattr__(self, name):
                if name == "expander":
                    return lambda *_args, **_kwargs: nullcontext()
                if name == "selectbox":
                    return lambda _label, options, **_kwargs: options[0]
                if name == "info":
                    return self.infos.append
                if name == "button":
                    return lambda *_args, **_kwargs: False
                return lambda *_args, **_kwargs: None

        fake = FakeStreamlit()
        monkeypatch.setattr(gui, "st", fake)
        monkeypatch.setattr(
            gui,
            "_scan_archived_debates",
            lambda: (
                [
                    {
                        "path": "/tmp/debate_fixture.json",
                        "topic": "saved topic",
                        "time": "",
                        "rounds": 1,
                        "messages": 1,
                        "status": "completed",
                    }
                ],
                0,
            ),
        )

        gui.page_result()

        assert fake.infos == [gui.get_text(language, "archive_select_hint")]

    def test_private_archive_is_written_with_owner_only_permissions(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        path = DebateExporter.export_to_json(make_state(topic="private archive"))
        archive = Path(path)
        try:
            assert archive.stat().st_mode & 0o777 == 0o600
        finally:
            archive.unlink(missing_ok=True)

    def test_archive_config_contract_covers_every_supported_config_field(self):
        # Each model field must have an explicit archive disposition. A newly
        # added field cannot silently disappear or enter the archive.
        dispositions = {
            DebateConfig: (
                {
                    "agents",
                    "termination",
                    "ai_provider",
                    "model",
                    "flow_control",
                    "shuffle_speakers",
                    "enable_research",
                    "timeout",
                    "verbose",
                },
                {"topic", "description"},
                {"api_key", "provider_config", "memory", "workspace", "shuffle_seed"},
            ),
            AgentConfig: (
                {"name", "stance", "role", "is_human", "temperature", "model"},
                set(),
                {"system_prompt", "system_rules"},
            ),
            TerminationConfig: (
                {
                    "max_rounds",
                    "consensus_threshold",
                    "convergence_threshold",
                    "idle_rounds",
                    "enable_early_termination",
                },
                set(),
                set(),
            ),
            FlowControlConfig: ({"provider", "model"}, set(), {"api_key"}),
            MemoryConfig: (
                set(),
                set(),
                {
                    "enabled",
                    "dsn",
                    "api_key",
                    "tenant",
                    "user",
                    "semantic_index_enabled",
                    "auto_store",
                },
            ),
            WorkspaceConfig: (
                set(),
                set(),
                {"background_docs", "reference_links", "initial_facts"},
            ),
        }
        for model, (config_fields, metadata_fields, omitted_fields) in dispositions.items():
            assert config_fields | metadata_fields | omitted_fields == set(model.model_fields)
            assert not config_fields & metadata_fields
            assert not config_fields & omitted_fields
            assert not metadata_fields & omitted_fields

        config = DebateConfig(
            topic="ARCHIVE_TOPIC_CANARY",
            description="ARCHIVE_DESCRIPTION_CANARY",
            agents=[AgentConfig(name="Reviewer", system_prompt="PRIVATE_PROMPT_CANARY")],
            termination=TerminationConfig(max_rounds=3),
            api_key="PRIVATE_API_KEY_CANARY",
            provider_config={"token": "PRIVATE_PROVIDER_CANARY"},
            memory=MemoryConfig(
                enabled=True,
                dsn="postgres://private:PRIVATE_DSN_CANARY@example.test/db",
                api_key="PRIVATE_MEMORY_KEY_CANARY",
                tenant="PRIVATE_TENANT_CANARY",
                user="PRIVATE_USER_CANARY",
            ),
            flow_control=FlowControlConfig(
                provider="minimax", model="safe-model", api_key="PRIVATE_FLOW_KEY_CANARY"
            ),
            workspace=WorkspaceConfig(background_docs=["PRIVATE_WORKSPACE_CANARY"]),
            shuffle_speakers=True,
            shuffle_seed=37,
            enable_research=False,
            timeout=90,
            verbose=False,
        )
        archive_config = export_module._safe_config_for_export(config.model_dump())

        assert set(archive_config) == {
            "ai_provider",
            "model",
            "agents",
            "termination",
            "shuffle_speakers",
            "enable_research",
            "timeout",
            "verbose",
            "flow_control",
        }
        assert archive_config["ai_provider"] == config.ai_provider.value
        assert archive_config["agents"][0] == {
            "name": "Reviewer",
            "stance": "neutral",
            "role": "辩论参与者",
            "is_human": False,
            "temperature": 0.7,
            "model": None,
        }
        assert set(archive_config["termination"]) == dispositions[TerminationConfig][0]
        assert archive_config["flow_control"] == {"provider": "minimax", "model": "safe-model"}
        serialized = json.dumps(archive_config, ensure_ascii=False)
        for canary in (
            "ARCHIVE_TOPIC_CANARY",
            "ARCHIVE_DESCRIPTION_CANARY",
            "PRIVATE_PROMPT_CANARY",
            "PRIVATE_API_KEY_CANARY",
            "PRIVATE_PROVIDER_CANARY",
            "PRIVATE_DSN_CANARY",
            "PRIVATE_MEMORY_KEY_CANARY",
            "PRIVATE_TENANT_CANARY",
            "PRIVATE_USER_CANARY",
            "PRIVATE_FLOW_KEY_CANARY",
            "PRIVATE_WORKSPACE_CANARY",
        ):
            assert canary not in serialized

    def test_archive_includes_safe_config_but_omits_secrets_and_workspace_payloads(self, tmp_path):
        state = make_state()
        state["config"]["api_key"] = "PRIVATE_CONFIG_CANARY"
        state["config"]["claude_auth"] = "PRIVATE_CLAUDE_AUTH_CANARY"
        state["config"]["internal_prompt"] = "PRIVATE_INTERNAL_PROMPT_CANARY"
        state["config"]["flow_control"] = {
            "provider": "openrouter",
            "model": "fixture-model",
            "api_key": "PRIVATE_FLOW_KEY_CANARY",
        }
        state["config"]["memory"] = {
            "enabled": True,
            "dsn": "postgres://private:PRIVATE_DSN_CANARY@example.test/db",
            "api_key": "PRIVATE_MEMORY_KEY_CANARY",
        }
        state["config"]["agents"] = [
            {
                "name": "A",
                "stance": "neutral",
                "role": "participant",
                "system_prompt": "PRIVATE_PROMPT_CANARY",
                "temperature": 0.3,
                "model": "fixture-agent-model",
            }
        ]
        state["config"]["provider_config"] = {"auth": "PRIVATE_PROVIDER_CONFIG_CANARY"}
        state["workspace"] = {"background_docs": ["PRIVATE_WORKSPACE_CANARY"]}

        path = DebateExporter.export_to_json(state, output_path=str(tmp_path / "archive.json"))
        exported = json.loads(Path(path).read_text())

        assert exported["config"]["model"] == state["config"].get("model")
        assert exported["config"]["agents"] == [
            {
                "name": "A",
                "stance": "neutral",
                "role": "participant",
                "temperature": 0.3,
                "model": "fixture-agent-model",
            }
        ]
        assert "workspace" not in exported
        serialized = json.dumps(exported)
        for canary in (
            "PRIVATE_CONFIG_CANARY",
            "PRIVATE_FLOW_KEY_CANARY",
            "PRIVATE_DSN_CANARY",
            "PRIVATE_MEMORY_KEY_CANARY",
            "PRIVATE_PROMPT_CANARY",
            "PRIVATE_PROVIDER_CONFIG_CANARY",
            "PRIVATE_CLAUDE_AUTH_CANARY",
            "PRIVATE_INTERNAL_PROMPT_CANARY",
            "PRIVATE_WORKSPACE_CANARY",
        ):
            assert canary not in serialized

    def test_archive_loader_rejects_path_traversal_and_external_symlink(
        self, gui, tmp_path, monkeypatch
    ):
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()
        outside = tmp_path / "private.json"
        outside.write_text(json.dumps({"metadata": {"topic": "must not load"}}))
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(output_dir))

        assert gui._load_archived_result(str(outside)) is None
        link = output_dir / "debate_link.json"
        link.symlink_to(outside)
        assert gui._load_archived_result(str(link)) is None

    def test_gui_config_builder_passes_shuffle_and_termination_options(self, gui):
        from agents_debate.core.config import AgentConfig

        config = gui.build_debate_config(
            topic="configuration contract",
            agents=[
                AgentConfig(name="Alice", stance="support", role="proponent"),
                AgentConfig(name="Bob", stance="oppose", role="critic"),
            ],
            max_rounds=7,
            shuffle_speakers=True,
            enable_early_termination=False,
        )

        assert config.termination.max_rounds == 7
        assert config.termination.enable_early_termination is False
        assert config.shuffle_speakers is True
        assert [agent.name for agent in config.agents] == ["Alice", "Bob"]

    def test_gui_early_termination_setting_controls_compiled_debate(
        self, gui, tmp_path, monkeypatch
    ):
        from agents_debate.core.config import AgentConfig
        from agents_debate.core.message_gateway import reset_message_gateway

        class RepetitiveParticipant:
            def __init__(self, name):
                self.name = name
                self.stance = "neutral"
                self.role = "participant"
                self.provider = None

            def generate_response(self, _state, memory_context=None):
                return "the same evidence supports this conclusion", []

        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        participant_names = ["Alice", "Bob"]
        observed = {}
        for enabled in (True, False):
            reset_message_gateway()
            config = gui.build_debate_config(
                topic=f"GUI termination {enabled}",
                agents=[AgentConfig(name=name, role="participant") for name in participant_names],
                max_rounds=4,
                shuffle_speakers=False,
                enable_early_termination=enabled,
            )
            orchestrator = DebateOrchestrator(use_provider_agent=True)
            orchestrator.setup(
                config,
                prebuilt_agents={name: RepetitiveParticipant(name) for name in participant_names},
            )
            result = orchestrator.run_debate()
            assert result["success"], result.get("error")
            observed[enabled] = [
                message
                for message in result["state"]["messages"]
                if message["agent_name"] in participant_names
            ]

        assert len(observed[True]) < 2 * config.termination.max_rounds
        assert len(observed[False]) == 2 * config.termination.max_rounds

    def test_gui_setup_validation_catches_empty_long_and_duplicate_inputs(self, gui):
        from agents_debate.core.config import MAX_TOPIC_CHARS, AgentConfig

        agents = [
            AgentConfig(name="Alice", stance="support"),
            AgentConfig(name="Bob", stance="oppose"),
        ]
        assert gui.validate_debate_setup("  ", agents) == "topic_help"
        assert gui.validate_debate_setup("x" * (MAX_TOPIC_CHARS + 1), agents) == "topic_too_long"
        duplicated = [agents[0], AgentConfig(name="alice", stance="neutral")]
        assert gui.validate_debate_setup("valid topic", duplicated) == "duplicate_agent_names"
        assert gui.validate_debate_setup("valid topic", agents) is None
        blank_names = [
            AgentConfig(name=" ", stance="support"),
            AgentConfig(name="", stance="oppose"),
        ]
        assert gui.validate_debate_setup("valid topic", blank_names) is None
        collides_with_fallback = [
            AgentConfig(name="", stance="support"),
            AgentConfig(name="Agent_1", stance="oppose"),
        ]
        assert (
            gui.validate_debate_setup("valid topic", collides_with_fallback)
            == "duplicate_agent_names"
        )

    def test_archive_scan_isolates_corrupt_and_unknown_schema_files(
        self, gui, tmp_path, monkeypatch
    ):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        DebateExporter.export_to_json(
            make_state(topic="readable debate"), output_path=str(tmp_path / "debate_valid.json")
        )
        (tmp_path / "debate_corrupt.json").write_text("{truncated", encoding="utf-8")
        (tmp_path / "debate_unknown.json").write_text(
            json.dumps(
                {
                    "schema_version": 999,
                    "metadata": {"topic": "unsupported version"},
                    "messages": [],
                    "termination": {},
                    "conclusion": None,
                }
            ),
            encoding="utf-8",
        )

        archives, skipped = gui._scan_archived_debates()

        assert skipped == 2
        assert [archive["topic"] for archive in archives] == ["readable debate"]

    def test_archive_loader_reports_generic_error_for_unsupported_schema(
        self, gui, tmp_path, monkeypatch
    ):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        path = tmp_path / "debate_unknown.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": 999,
                    "metadata": {"topic": "unsupported version"},
                    "messages": [],
                    "termination": {},
                    "conclusion": None,
                }
            ),
            encoding="utf-8",
        )

        with pytest.raises(ValueError, match="Archive format is unsupported"):
            gui._load_archived_result(str(path))

    @pytest.mark.parametrize("version", [True, -1, "1", 1.0])
    def test_archive_loader_rejects_malformed_schema_version(
        self, gui, tmp_path, monkeypatch, version
    ):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        path = tmp_path / "debate_malformed_version.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": version,
                    "metadata": {"topic": "malformed version"},
                    "messages": [],
                    "termination": {},
                    "conclusion": None,
                }
            ),
            encoding="utf-8",
        )

        with pytest.raises(ValueError, match="Archive format is unsupported"):
            gui._load_archived_result(str(path))

    @pytest.mark.parametrize(
        ("archive_status", "expected_status", "expected_success"),
        [
            ("completed", "completed", True),
            ("aborted", "aborted", False),
            ("error", "error", False),
            ("future-state", "unknown", False),
            (None, "completed", True),
        ],
    )
    def test_archive_loader_preserves_terminal_status(
        self, gui, tmp_path, monkeypatch, archive_status, expected_status, expected_success
    ):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        metadata = {"topic": "status fixture", "total_rounds": 1, "total_messages": 1}
        if archive_status is not None:
            metadata["status"] = archive_status
        path = tmp_path / "debate_status_fixture.json"
        path.write_text(
            json.dumps(
                {
                    "metadata": metadata,
                    "messages": [{"agent": "Agent_1", "content": "partial"}],
                    # Legacy archives can contain a flow-control score but
                    # lack the newer transcript-overlap measurement fields.
                    "termination": {"consensus_level": 0.99},
                    "conclusion": {"content": "fixture"},
                }
            ),
            encoding="utf-8",
        )

        result = gui._load_archived_result(str(path))

        assert result["status"] == expected_status
        assert result["success"] is expected_success
        assert result["archived"] is True
        assert result["summary"]["consensus_measured"] is False
        assert result["summary"]["consensus_level"] is None


class TestHtmlInjectionBoundaries:
    def test_untrusted_speaker_name_is_not_rendered_as_raw_html(self, gui, monkeypatch):
        payload = '<img src=x onerror="alert(1)">'
        calls = []

        class Session(dict):
            __getattr__ = dict.__getitem__

        state = Session(
            message_gateway=SimpleNamespace(get_status=lambda: {}),
            current_speaker=payload,
            debate_running=True,
            orchestrator=None,
        )
        fake_streamlit = SimpleNamespace(
            session_state=state,
            markdown=lambda *args, **kwargs: calls.append((args, kwargs)),
        )
        monkeypatch.setattr(gui, "st", fake_streamlit)

        gui.render_speaker_indicator(lambda _key: "is speaking")

        assert len(calls) == 1
        assert calls[0][1].get("unsafe_allow_html", False) is False

    def test_message_author_and_content_use_escaped_markdown(self, gui, monkeypatch):
        payload = '<svg onload="alert(1)">'
        calls = []
        fake_streamlit = SimpleNamespace(
            chat_message=lambda *_args, **_kwargs: nullcontext(),
            markdown=lambda *args, **kwargs: calls.append((args, kwargs)),
        )
        monkeypatch.setattr(gui, "st", fake_streamlit)

        gui.render_message(
            {"agent_name": payload, "content": payload, "role": "assistant", "timestamp": ""}
        )

        assert len(calls) == 2
        assert all(call[1].get("unsafe_allow_html", False) is False for call in calls)

    def test_message_images_render_as_links(self, gui, monkeypatch):
        calls = []
        fake_streamlit = SimpleNamespace(
            chat_message=lambda *_args, **_kwargs: nullcontext(),
            markdown=lambda *args, **kwargs: calls.append(args[0]),
        )
        monkeypatch.setattr(gui, "st", fake_streamlit)

        gui.render_message(
            {"agent_name": "A", "content": "see ![x](https://evil.test/p.png)", "role": "assistant"}
        )

        assert calls[-1] == "see !\\[x](https://evil.test/p.png)"

    def test_message_dollars_render_as_text_and_stance_as_label(self, gui, monkeypatch):
        calls = []
        fake_streamlit = SimpleNamespace(
            session_state={"language": "English"},
            chat_message=lambda *_args, **_kwargs: nullcontext(),
            markdown=lambda *args, **kwargs: calls.append(args[0]),
            caption=lambda *_args, **_kwargs: None,
        )
        monkeypatch.setattr(gui, "st", fake_streamlit)

        gui.render_message(
            {
                "agent_name": "A",
                "content": "prices of $3 per million input and $15 per million output",
                "role": "assistant",
                "agent_stance": AgentStance.SUPPORT,
            }
        )

        assert "AgentStance" not in calls[0] and "`Support`" in calls[0]
        assert calls[-1] == "prices of \\$3 per million input and \\$15 per million output"

    def test_judge_body_renders_inside_bubble_without_stage(self, gui, monkeypatch):
        calls = []
        fake_streamlit = SimpleNamespace(
            chat_message=lambda *_args, **_kwargs: nullcontext(),
            markdown=lambda *args, **kwargs: calls.append(args[0]),
        )
        monkeypatch.setattr(gui, "st", fake_streamlit)

        gui.render_message(
            {"agent_name": "Judge", "content": "Verdict", "role": "moderator", "timestamp": ""}
        )

        assert calls[-1] == "Verdict"

    def test_message_shows_localized_stage_and_round(self, gui, monkeypatch):
        captions = []
        fake_streamlit = SimpleNamespace(
            session_state={"language": "English"},
            chat_message=lambda *_args, **_kwargs: nullcontext(),
            markdown=lambda *_args, **_kwargs: None,
            caption=captions.append,
        )
        monkeypatch.setattr(gui, "st", fake_streamlit)

        gui.render_message(
            {
                "agent_name": "Agent 1",
                "content": "Claim",
                "role": "assistant",
                "timestamp": "",
                "stage": "rebuttal",
                "round_number": 2,
            }
        )

        assert "Rebuttal · Round 2" in captions

    def test_json_export_preserves_payload_as_data_not_html(self, tmp_path, monkeypatch):
        payload = '<svg onload="alert(1)">topic</svg>'
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        state = make_state(topic=payload)
        state["messages"][0]["content"] = payload

        path = DebateExporter.export_to_json(state)

        exported = json.loads(Path(path).read_text())
        assert exported["metadata"]["topic"] == payload
        assert exported["messages"][0]["content"] == payload

    def test_result_conclusion_transcript_and_resource_metadata_use_safe_renderers(
        self, gui, monkeypatch
    ):
        payload = '<img src=x onerror="window.__xss=1">'
        markdown_calls = []
        caption_calls = []

        class FakeStreamlit:
            session_state = SimpleNamespace(
                language="English",
                debate_finished=True,
                archive_save_error=False,
                debate_result={
                    "success": True,
                    "state": make_state(),
                    "summary": {"topic": "render fixture", "rounds": 1, "total_messages": 1},
                    "conclusion": payload,
                    "messages": [
                        {
                            "agent": payload,
                            "content": payload,
                            "round": 1,
                            "stage": "opening",
                        }
                    ],
                    "resources": [
                        {
                            "title": payload,
                            "url": "javascript:window.__xss=2",
                            "format_valid": True,
                            "verified": False,
                        }
                    ],
                },
            )

            def __getattr__(self, name):
                if name == "columns":
                    return lambda count: [nullcontext() for _ in range(count)]
                if name == "expander":
                    return lambda *_args, **_kwargs: nullcontext()
                if name == "markdown":
                    return lambda *args, **kwargs: markdown_calls.append((args, kwargs))
                if name == "caption":
                    return caption_calls.append
                return lambda *_args, **_kwargs: None

        monkeypatch.setattr(gui, "st", FakeStreamlit())
        monkeypatch.setattr(gui, "_scan_archived_debates", lambda: ([], 0))

        gui.page_result()

        assert len(markdown_calls) >= 2
        assert all(call[1].get("unsafe_allow_html", False) is False for call in markdown_calls)
        assert all(payload in str(call[0]) for call in markdown_calls)
        assert any(payload in str(caption) for caption in caption_calls)

    def test_concurrent_exports_get_distinct_paths(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        state = make_state(topic="concurrent export")

        first = DebateExporter.export_to_json(state)
        second = DebateExporter.export_to_json(state)

        assert first != second
        assert Path(first).is_file()
        assert Path(second).is_file()


class TestRuntimeSessionBoundary:
    def test_refresh_reattachment_restores_live_round_limit(self, gui):
        assert gui.restored_max_rounds({"max_rounds": 2}, fallback=5) == 2

    def test_completed_runtime_refresh_restores_transcript_round_and_stage(self, gui):
        message = {"agent": "Agent_1", "content": "final speech", "round": 1}
        runtime = {
            "runner": SimpleNamespace(
                status="finished",
                result={
                    "success": True,
                    "state": {
                        "messages": [message],
                        "current_round": 1,
                        "current_stage": "concluded",
                    },
                },
            ),
            "max_rounds": 1,
        }
        session = SimpleNamespace(
            debate_running=True,
            debate_paused=False,
            debate_finished=False,
            debate_result=None,
            debate_messages=[],
            max_rounds=5,
            current_round=0,
            current_stage="init",
        )

        assert gui.restore_completed_runtime_session(session, runtime) is True
        assert session.debate_running is False
        assert session.debate_finished is True
        assert session.debate_result is runtime["runner"].result
        assert session.debate_messages == [message]
        assert session.max_rounds == 1
        assert session.current_round == 1
        assert session.current_stage == "concluded"

    def test_completed_runtime_refresh_saves_archive_once(self, gui, tmp_path, monkeypatch):
        monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path))
        state = make_state(topic="finished before refresh")
        runtime = {
            "runner": SimpleNamespace(
                status="finished",
                result={"success": True, "state": state},
            ),
            "max_rounds": 1,
        }

        def session():
            return SimpleNamespace(
                debate_running=True,
                debate_paused=False,
                debate_finished=False,
                debate_result=None,
                debate_messages=[],
                max_rounds=1,
                current_round=0,
                current_stage="init",
                archive_save_error=False,
            )

        first = session()
        assert gui.restore_completed_runtime_session(first, runtime) is True
        second = session()
        assert gui.restore_completed_runtime_session(second, runtime) is True

        archives = list(tmp_path.glob("*.json"))
        assert len(archives) == 1
        assert first.last_export_path == second.last_export_path == str(archives[0])
        assert first.archive_save_error is second.archive_save_error is False

    def test_runtime_selection_keeps_owner_and_rejects_other_sessions(self, gui):
        owner_run = {
            "runner": SimpleNamespace(status="running"),
            "started_at": 1,
            "owner_session_id": "owner",
        }
        second_run = {
            "runner": SimpleNamespace(status="running"),
            "started_at": 2,
            "owner_session_id": "second",
        }
        owner_run["run_id"] = "run-owner"
        second_run["run_id"] = "run-second"
        runs = {"owner": owner_run, "second": second_run}

        assert gui.select_runtime_for_session(runs, "owner", "owner") == ("owner", owner_run)
        assert gui.select_runtime_for_session(runs, "foreign-session") == (None, None)
        assert gui.select_runtime_for_session(runs, "refreshed", run_id="run-owner") == (None, None)
        # A refresh gets a new session id; the run's owner token keeps control.
        owner_run["owner_token"] = "t" * 43
        assert gui.select_runtime_for_session(
            runs, "refreshed", run_id="run-owner", owner_token="t" * 43
        ) == ("owner", owner_run)
        assert gui.select_runtime_for_session(
            runs, "refreshed", run_id="run-owner", owner_token="x" * 43
        ) == (None, None)
        assert gui.select_runtime_for_session(runs, "owner", run_id="run-owner") == (
            "owner",
            owner_run,
        )
        assert gui.select_runtime_for_session(runs, "owner", run_id="run-second") == (
            "owner",
            owner_run,
        )

    def test_runtime_selection_uses_completed_session_run_before_other_active_run(self, gui):
        completed = {
            "runner": SimpleNamespace(status="finished"),
            "started_at": 1,
            "owner_session_id": "owner",
        }
        active = {"runner": SimpleNamespace(status="running"), "started_at": 2}
        assert gui.select_runtime_for_session({"owner": completed, "other": active}, "owner") == (
            "owner",
            completed,
        )
        assert gui.restored_max_rounds({}, fallback=5) == 5
        assert gui.restored_max_rounds({"max_rounds": 0}, fallback=5) == 5

    def test_foreign_session_cannot_fall_back_to_newest_active_run(self, gui):
        runs = {
            "owner": {
                "runner": SimpleNamespace(status="running"),
                "owner_session_id": "owner",
                "started_at": 1,
            }
        }
        assert gui.select_runtime_for_session(runs, "new-browser") == (None, None)

    def test_missing_session_identity_fails_closed(self, gui):
        runs = {
            "owner": {
                "runner": SimpleNamespace(status="running"),
                "owner_session_id": "owner",
                "run_id": "private-run",
                "started_at": 1,
            }
        }
        assert gui.select_runtime_for_session(runs, None, run_id="private-run") == (None, None)

    def test_trusted_user_can_refresh_own_run_but_other_user_cannot(self, gui):
        owned = {
            "runner": SimpleNamespace(status="running"),
            "owner_session_id": "old-browser-session",
            "owner_principal_id": "principal-alice",
            "run_id": "alice-run",
            "started_at": 1,
        }
        runs = {"old-browser-session": owned}

        assert gui.select_runtime_for_session(
            runs,
            "new-browser-session",
            run_id="alice-run",
            authenticated_principal_id="principal-alice",
        ) == ("old-browser-session", owned)
        assert gui.select_runtime_for_session(
            runs,
            "other-browser-session",
            run_id="alice-run",
            authenticated_principal_id="principal-bob",
        ) == (None, None)
        assert gui.select_runtime_for_session(
            runs, "other-browser-session", run_id="alice-run"
        ) == (None, None)
        owned["owner_token"] = "t" * 43
        assert gui.select_runtime_for_session(
            runs,
            "other-browser-session",
            run_id="alice-run",
            authenticated_principal_id="principal-bob",
            owner_token="t" * 43,
        ) == (None, None)

    def test_missing_runtime_owner_metadata_fails_closed(self, gui):
        runs = {"legacy": {"runner": SimpleNamespace(status="running"), "started_at": 1}}
        assert gui.select_runtime_for_session(runs, "legacy") == (None, None)

    def test_foreign_run_id_does_not_override_current_owners_runtime(self, gui):
        owned = {
            "runner": SimpleNamespace(status="running"),
            "owner_session_id": "current",
            "run_id": "current-run",
            "started_at": 1,
        }
        foreign = {
            "runner": SimpleNamespace(status="running"),
            "owner_session_id": "other",
            "run_id": "other-run",
            "started_at": 2,
        }
        assert gui.select_runtime_for_session(
            {"current": owned, "other": foreign},
            "current",
            run_id="other-run",
        ) == ("current", owned)

    def test_empty_runtime_registry_does_not_select_a_run(self, gui):
        assert gui.select_runtime_for_session({}, "new-browser", run_id="unknown") == (None, None)

    def test_runtime_registry_prunes_old_completed_but_keeps_active_runs(self, gui):
        runs = {
            f"done-{index}": {
                "runner": SimpleNamespace(status="finished"),
                "started_at": index,
            }
            for index in range(3)
        }
        runs["active"] = {"runner": SimpleNamespace(status="running"), "started_at": 4}

        gui.prune_completed_runtimes(runs, keep=1)

        assert set(runs) == {"done-2", "active"}


class TestResultPresentationData:
    def test_gui_content_output_context_suppresses_private_transcript_and_conclusion(
        self, gui, monkeypatch
    ):
        from agents_debate.utils import display

        captured = io.StringIO()
        monkeypatch.setattr(display, "console", Console(file=captured, force_terminal=False))
        state = make_state(topic="PRIVATE_TOPIC_CANARY")
        state["messages"][0]["content"] = "PRIVATE_TRANSCRIPT_CANARY"

        with display.suppress_debate_content_output():
            display.print_debate_message(state["messages"][0], state)
            display.print_conclusion("PRIVATE_CONCLUSION_CANARY")
            display.print_debate_summary(state)

        assert captured.getvalue() == ""

    def test_live_graph_result_exposes_transcript_and_unique_sources(self, gui):
        first = {"title": "Example source", "url": "https://example.test/a", "verified": True}
        duplicate = dict(first)
        result = {
            "state": {
                "messages": [
                    {"agent_name": "Agent_1", "content": "claim", "resources": [first]},
                    {"agent_name": "Agent_2", "content": "reply", "resources": [duplicate]},
                ]
            }
        }

        assert len(gui.result_messages(result)) == 2
        assert gui.result_resources(result) == [first]

    def test_archived_resource_bundle_uses_all_resources(self, gui):
        source = {"title": "Archived source", "doi": "10.1/example"}
        result = {"resources": {"all_resources": [source]}}

        assert gui.result_resources(result) == [source]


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
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                orchestrator.setup(
                    config,
                    prebuilt_agents={n: StopMidDebateAgent(n) for n in ("A0", "A1")},
                )
                result = orchestrator.run_debate()
        finally:
            # This test intentionally sets the process-global stop flag; do
            # not leak it into later API/CLI tests in the same pytest worker.
            reset_message_gateway()

        assert result["success"] is False
        assert result["status"] == "stopped"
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
        secret = "PRIVATE_PROVIDER_EXCEPTION_CANARY"
        status, result, error = gui.finalize_worker_after_exception(orch, {}, secret)
        assert status == "error"
        assert result is None
        assert secret not in error
        assert error == "Debate run failed; exception details omitted"

    def test_real_crash_archives_the_partial_transcript(self, gui, tmp_path):
        """RC-02 / DTR-01: a GUI crash used to leave no archive at all."""
        orch = FakeOrchestrator(FakeCheckpointGraph(make_state("kept")), stop_requested=False)
        runtime = {"archive_output_dir": str(tmp_path)}
        status, result, _ = gui.finalize_worker_after_exception(orch, {}, "boom", runtime)
        assert (status, result) == ("error", None)
        archive = Path(runtime["archive_path"])
        assert archive.parent == tmp_path and archive.stem.endswith("_aborted")
        assert json.loads(archive.read_text())["metadata"]["topic"] == "kept"

    def test_missing_message_gateway_stays_error(self, gui):
        secret = "PRIVATE_WORKER_EXCEPTION_CANARY"
        status, result, error = gui.finalize_worker_after_exception(SimpleNamespace(), {}, secret)
        assert status == "error"
        assert result is None
        assert secret not in error
        assert error == "Debate run failed; exception details omitted"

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


class TestSensitiveGuiErrors:
    def test_start_setup_failure_omits_exception_details(self, gui, monkeypatch):
        from pydantic import ValidationError

        from agents_debate.core.config import DebateConfig

        secret = "GUI_SECRET_XYZ"
        with pytest.raises(ValidationError) as captured_error:
            DebateConfig(topic="topic", api_key=("x" * 4_097) + secret)
        assert secret in str(captured_error.value)

        class FakeState(SimpleNamespace):
            def get(self, key, default=None):
                return getattr(self, key, default)

        class FakeStreamlit:
            session_state = FakeState(gui_session_id="browser-1", language="English")
            errors = []

            @staticmethod
            def error(message):
                FakeStreamlit.errors.append(message)

        class BrokenOrchestrator:
            def __init__(self, **_kwargs):
                self.message_gateway = None

            def setup(self, _config):
                raise captured_error.value

        monkeypatch.setattr(gui, "st", FakeStreamlit)
        monkeypatch.setattr(gui, "reset_debate_state", lambda: None)
        monkeypatch.setattr(
            gui,
            "get_runtime_store",
            lambda: {"lock": threading.RLock(), "runs": {}},
        )
        monkeypatch.setattr(gui, "DebateOrchestrator", BrokenOrchestrator)

        config = SimpleNamespace(provider_config={}, termination=SimpleNamespace(max_rounds=3))
        assert gui.start_debate(config) is False
        assert FakeStreamlit.errors == [gui.get_text("English", "debate_setup_failed")]
        assert secret not in str(FakeStreamlit.errors)

    def test_archive_load_error_omits_exception_details(self, gui, monkeypatch):
        secret = "/private/archive-database-error-canary"

        class FakeStreamlit:
            session_state = SimpleNamespace(
                language="English", debate_finished=False, debate_result=None
            )
            errors = []

            def __getattr__(self, name):
                if name == "expander":
                    return lambda *_args, **_kwargs: nullcontext()
                if name == "selectbox":
                    return lambda _label, options, **_kwargs: options[0]
                if name == "button":
                    return lambda label: label == gui.get_text("English", "archive_load")
                if name == "error":
                    return self.errors.append
                return lambda *_args, **_kwargs: None

        monkeypatch.setattr(gui, "st", FakeStreamlit())
        monkeypatch.setattr(
            gui,
            "_scan_archived_debates",
            lambda: (
                [
                    {
                        "path": "/outputs/archive.json",
                        "time": "",
                        "topic": "fixture",
                        "rounds": 1,
                        "messages": 1,
                        "status": "completed",
                    }
                ],
                0,
            ),
        )
        monkeypatch.setattr(
            gui, "_load_archived_result", lambda _path: (_ for _ in ()).throw(RuntimeError(secret))
        )

        gui.page_result()

        assert FakeStreamlit.errors == [gui.get_text("English", "archive_load_failed")]
        assert secret not in str(FakeStreamlit.errors)

    def test_manual_export_error_omits_exception_details(self, gui, monkeypatch):
        secret = "/private/output-path-error-canary"

        class FakeStreamlit:
            session_state = SimpleNamespace(
                language="English",
                debate_finished=True,
                debate_result={
                    "success": True,
                    "state": make_state(),
                    "summary": {"topic": "fixture", "rounds": 1, "total_messages": 1},
                    "conclusion": "fixture conclusion",
                    "messages": [],
                },
            )
            errors = []

            def __getattr__(self, name):
                if name == "columns":
                    return lambda count: [nullcontext() for _ in range(count)]
                if name == "expander":
                    return lambda *_args, **_kwargs: nullcontext()
                if name == "button":
                    return lambda label: label == gui.get_text("English", "export_button")
                if name == "error":
                    return self.errors.append
                return lambda *_args, **_kwargs: None

        monkeypatch.setattr(gui, "st", FakeStreamlit())
        monkeypatch.setattr(gui, "_scan_archived_debates", lambda: ([], 0))
        monkeypatch.setattr(
            DebateExporter,
            "export_to_json",
            staticmethod(lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError(secret))),
        )

        gui.page_result()

        assert FakeStreamlit.errors == [gui.get_text("English", "archive_export_failed")]
        assert secret not in str(FakeStreamlit.errors)
