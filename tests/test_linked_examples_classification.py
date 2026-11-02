"""Classify every example linked by examples/README.md as compile/import safe."""

import ast
import builtins
import importlib.util
import os
import re
import runpy
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_README = ROOT / "examples" / "README.md"


def _linked_python_examples():
    text = EXAMPLES_README.read_text(encoding="utf-8")
    return sorted(set(re.findall(r"\]\(([^)]+\.py)\)", text)))


def test_inventory_flags_api_credentials_and_llm_cost_signals():
    generator_path = ROOT / "tests" / "acceptance" / "scripts" / "build_example_inventory.py"
    spec = importlib.util.spec_from_file_location("example_inventory_generator", generator_path)
    assert spec is not None and spec.loader is not None
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)

    for filename, expected_marker in (
        ("demo_persona.py", "OpenRouter API"),
        ("demo_structured_output.py", "MiniMax API"),
    ):
        source = (ROOT / "examples" / filename).read_text(encoding="utf-8")
        variables = generator.env_names(ast.parse(source))
        markers = generator.external_cost_markers(source, variables)
        assert expected_marker in markers
        assert "API credentials/authentication" in markers

    indexed_env = ast.parse('os.environ["DIRECT_API_KEY"]')
    names = generator.env_names(indexed_env)
    assert names == ["DIRECT_API_KEY"]
    assert "API credentials/authentication" in generator.external_cost_markers(
        'os.environ["DIRECT_API_KEY"]', names
    )

    feishu_source = (ROOT / "examples" / "check_feishu_api.py").read_text(encoding="utf-8")
    feishu_names = generator.env_names(ast.parse(feishu_source))
    assert {"FEISHU_APP_ID_1", "FEISHU_APP_SECRET_1", "FEISHU_GROUP_CHAT_ID"} <= set(feishu_names)

    source = (ROOT / "examples" / "demo_mention_detection.py").read_text(encoding="utf-8")
    markers = generator.external_cost_markers(source, generator.env_names(ast.parse(source)))
    assert markers == []


def test_inventory_separates_fixture_smokes_from_live_runtime():
    generator_path = ROOT / "tests" / "acceptance" / "scripts" / "build_example_inventory.py"
    spec = importlib.util.spec_from_file_location(
        "example_inventory_generator_smokes", generator_path
    )
    assert spec is not None and spec.loader is not None
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    inventory = generator.build_inventory()
    rows = {row["file"]: row for row in inventory["examples"]}

    assert set(generator.LOCAL_FIXTURE_SMOKES) == set(rows)
    for filename, references in generator.LOCAL_FIXTURE_SMOKES.items():
        assert rows[filename]["local_fixture_smoke_status"] == "COVERED"
        assert rows[filename]["local_fixture_smoke_evidence"] == references
        assert rows[filename]["runtime_status"] == "NOT_RUN"

    for filename in (
        "demo_kimi_k3_debate.py",
        "demo_persona.py",
        "demo_structured_output.py",
        "run_provider_agents.py",
    ):
        assert rows[filename]["local_fixture_smoke_status"] == "COVERED"
        assert rows[filename]["runtime_status"] == "NOT_RUN"


def test_live_gated_examples_refuse_without_confirmation(tmp_path, monkeypatch, capsys):
    """Paid API/CLI demos must stop before dotenv, provider, or subprocess activity."""
    import dotenv

    import requests

    def forbidden(*_args, **_kwargs):
        raise AssertionError("an unconfirmed live example attempted external activity")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "archives"))
    for name in (
        "OPENROUTER_API_KEY",
        "MINIMAX_API_KEY",
        "FEISHU_APP_ID_1",
        "FEISHU_APP_SECRET_1",
        "FEISHU_GROUP_CHAT_ID",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(dotenv, "load_dotenv", forbidden)
    monkeypatch.setattr(requests, "get", forbidden)
    monkeypatch.setattr(requests, "post", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(os, "system", forbidden)

    outcomes = {}
    for index, filename in enumerate(
        (
            "demo_kimi_k3_debate.py",
            "demo_persona.py",
            "demo_structured_output.py",
            "run_provider_agents.py",
            "check_feishu_api.py",
            "check_feishu_setup.py",
            "check_messages.py",
            "feishu_simple_test.py",
            "get_chat_id.py",
            "quick_check.py",
            "demo_all_bots.py",
            "demo_moderator_feishu.py",
            "simple_monitor.py",
            "debug_feishu_debate.py",
            "demo_biotech_feishu.py",
            "demo_debate_simple.py",
            "demo_feishu_provider_agent.py",
            "demo_kimi_k3_feishu.py",
            "demo_longpoll.py",
            "demo_longpoll_hitl.py",
            "demo_mention_interrupt_live.py",
            "demo_user_mention_interrupt.py",
            "feishu_debate.py",
            "feishu_debate_config.py",
            "run_feishu_hitl_test.py",
            "run_longpoll_debug.py",
            "run_with_logs.py",
            "verify_memory_integration.py",
        )
    ):
        path = ROOT / "examples" / filename
        spec = importlib.util.spec_from_file_location(f"live_guard_example_{index}", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        entrypoint = (
            getattr(module, "get_chat_id", None)
            or getattr(module, "test_longpoll", None)
            or module.main
        )
        args = (
            ["--log-file", str(tmp_path / "must-not-be-created.log")]
            if filename == "run_with_logs.py"
            else []
        )
        outcomes[filename] = entrypoint(args)

    assert set(outcomes.values()) == {2}
    output = capsys.readouterr().out
    assert "confirm" in output.lower() or "authorize" in output.lower()
    assert "API key" not in output
    assert not list((tmp_path / "archives").glob("*"))
    assert not (tmp_path / "must-not-be-created.log").exists()


def test_every_readme_linked_python_example_compiles_and_imports_safely(
    tmp_path, monkeypatch, capsys
):
    paths = _linked_python_examples()
    assert len(paths) == 36
    assert all((ROOT / "examples" / path).is_file() for path in paths)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "archives"))
    for name in (
        "FEISHU_APP_ID_1",
        "FEISHU_APP_SECRET_1",
        "FEISHU_VERIFICATION_TOKEN_1",
        "FEISHU_GROUP_CHAT_ID",
        "MINIMAX_API_KEY",
        "OPENROUTER_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "AGENTS_MEMORY_DSN",
    ):
        monkeypatch.delenv(name, raising=False)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("an import classification attempted live I/O")

    import dotenv
    import requests

    monkeypatch.setattr(dotenv, "load_dotenv", forbidden)
    monkeypatch.setattr(requests, "get", forbidden)
    monkeypatch.setattr(requests, "post", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    monkeypatch.setattr(builtins, "input", forbidden)

    for index, relative_path in enumerate(paths):
        path = ROOT / "examples" / relative_path
        source = path.read_text(encoding="utf-8")
        compile(source, str(path), "exec")

        module_name = f"linked_example_classification_{index}"
        spec = importlib.util.spec_from_file_location(module_name, path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        original_path = list(sys.path)
        sys.path.insert(0, str(path.parent))
        try:
            spec.loader.exec_module(module)
        finally:
            sys.path[:] = original_path
            sys.modules.pop(module_name, None)

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
    assert not list((tmp_path / "archives").glob("*"))


def test_local_feishu_demo_harnesses_execute_without_external_io(monkeypatch, capsys):
    import importlib.util

    def forbidden(*_args, **_kwargs):
        raise AssertionError("local Feishu harness unexpectedly attempted external I/O")

    import requests

    monkeypatch.setattr(requests, "get", forbidden)
    monkeypatch.setattr(requests, "post", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(os, "system", forbidden)

    outcomes = {}
    for index, filename in enumerate(
        ("demo_hitl_integration.py", "demo_feishu_mention_parsing.py", "demo_mention_interrupt.py")
    ):
        path = ROOT / "examples" / filename
        spec = importlib.util.spec_from_file_location(f"offline_feishu_demo_{index}", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        outcomes[filename] = module.main()

    assert outcomes["demo_hitl_integration.py"] == 0
    assert outcomes["demo_feishu_mention_parsing.py"] is None
    assert outcomes["demo_mention_interrupt.py"] == 0
    assert "local-only" in " ".join(
        (ROOT / "examples" / "README.md").read_text(encoding="utf-8").lower().split()
    )
    assert capsys.readouterr().out


def test_offline_linked_example_smokes_execute_without_external_io(monkeypatch, capsys):
    """Run the three linked examples with no API, Feishu, or network boundary."""

    def forbidden(*_args, **_kwargs):
        raise AssertionError("offline example unexpectedly attempted external I/O")

    import requests

    monkeypatch.chdir(ROOT / "examples")
    monkeypatch.setattr(requests, "get", forbidden)
    monkeypatch.setattr(requests, "post", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    monkeypatch.setattr(builtins, "input", forbidden)

    mention = runpy.run_path("demo_mention_detection.py", run_name="__main__")
    prompt = runpy.run_path("demo_prompt_style.py", run_name="__main__")
    try:
        runpy.run_path("demo_ghost_mode.py", run_name="__main__")
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("ghost-mode example did not use its guarded CLI exit")

    assert "test_mention_detection" in mention
    assert "test_prompts" in prompt
    output = " ".join(capsys.readouterr().out.split())
    assert "@反对者 maps to Bot_2" in output
    assert "测试完成" in output
    assert "Ghost Mode Test Passed" in output


def test_feishu_mode_table_covers_every_feishu_example_source():
    documentation = EXAMPLES_README.read_text(encoding="utf-8")
    matrix = documentation.split("| Feishu example mode |", 1)[1].split(
        "Examples that start Claude Code sessions", 1
    )[0]
    feishu_scripts = [
        path.name
        for path in sorted((ROOT / "examples").glob("*.py"))
        if re.search(
            r"feishu|MultiFeishuBotManager|create_feishu_provider_agent",
            path.read_text(encoding="utf-8"),
            re.IGNORECASE,
        )
    ]

    assert len(feishu_scripts) == 26
    assert all(filename in matrix for filename in feishu_scripts)
