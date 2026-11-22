"""Costed provider example entrypoints must fail closed before setup."""

import importlib.util
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL_EFFECT_EXAMPLES = [
    ("quick_start.py", "main", "--confirm-live"),
    ("run_provider_debate.py", "main", "--confirm-live"),
    ("verify_memory_integration.py", "main", "--confirm-live"),
]


def _load_example(filename):
    path = ROOT / "examples" / filename
    spec = importlib.util.spec_from_file_location(f"external_guard_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_external_effect_example_inventory_is_documented():
    documentation = (ROOT / "examples" / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(documentation.split())
    assert "paid model calls" in normalized
    assert "explicit authorization, not dry-run modes" in normalized
    for filename, _entrypoint, confirmation_flag in EXTERNAL_EFFECT_EXAMPLES:
        assert filename in normalized
        assert confirmation_flag in normalized


@pytest.mark.parametrize(("filename", "entrypoint", "confirmation_flag"), EXTERNAL_EFFECT_EXAMPLES)
def test_external_effect_example_refuses_before_credentials_or_io(
    filename, entrypoint, confirmation_flag, tmp_path, monkeypatch, capsys
):
    module = _load_example(filename)
    monkeypatch.chdir(tmp_path)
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
        raise AssertionError("unconfirmed example attempted live setup or I/O")

    import dotenv
    import requests

    monkeypatch.setattr(dotenv, "load_dotenv", forbidden)
    if hasattr(module, "load_dotenv"):
        monkeypatch.setattr(module, "load_dotenv", forbidden)
    monkeypatch.setattr(requests, "get", forbidden)
    monkeypatch.setattr(requests, "post", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(os, "system", forbidden)

    before_path = list(sys.path)
    result = getattr(module, entrypoint)([])

    output = capsys.readouterr().out
    assert result == 2
    assert confirmation_flag in output
    assert sys.path == before_path


@pytest.mark.parametrize(
    ("filename", "entrypoint", "confirmation_flag"),
    EXTERNAL_EFFECT_EXAMPLES,
)
def test_all_confirmed_external_examples_fail_preflight_without_credentials_or_io(
    filename, entrypoint, confirmation_flag, tmp_path, monkeypatch, capsys
):
    """Every direct live example must stop on missing configuration before I/O."""
    module = _load_example(filename)
    monkeypatch.chdir(tmp_path)
    for name in list(os.environ):
        if name.startswith(("FEISHU_", "AGENTS_MEMORY_")) or name.endswith("_API_KEY"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")

    def forbidden(*_args, **_kwargs):
        raise AssertionError(f"{filename} reached a client or external I/O before preflight")

    import dotenv
    import requests

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *_a, **_k: None)
    if hasattr(module, "load_dotenv"):
        monkeypatch.setattr(module, "load_dotenv", lambda *_a, **_k: None)
    monkeypatch.setattr(requests, "get", forbidden)
    monkeypatch.setattr(requests, "post", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(os, "system", forbidden)

    from agents_debate.providers.claude_code_provider import ClaudeCodeProvider

    monkeypatch.setattr(
        ClaudeCodeProvider,
        "readiness",
        lambda _self: (False, "provider readiness unavailable (injected test result)"),
    )

    result = getattr(module, entrypoint)([confirmation_flag])
    output = capsys.readouterr().out.lower()
    assert any(
        marker in output
        for marker in (
            "missing",
            "required",
            "not set",
            "not found",
            "configure",
            "set agents_memory",
            "please set",
            "invalid",
            "not ready",
            "not available",
            "cli not available",
        )
    ), f"result={result!r}; output={output!r}"
    assert result in (1, 2)
