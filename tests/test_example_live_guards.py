import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LIVE_EXAMPLES = [
    ("check_feishu_api.py", "main"),
    ("check_feishu_setup.py", "main"),
    ("check_messages.py", "main"),
    ("get_chat_id.py", "get_chat_id"),
    ("quick_check.py", "main"),
    ("run_longpoll_debug.py", "main"),
    ("demo_longpoll.py", "test_longpoll"),
    ("demo_longpoll_hitl.py", "main"),
]
COST_OR_POSTING_EXAMPLES = [
    ("quick_start.py", "quick_debate"),
    ("run_provider_debate.py", "run_provider_debate"),
    ("run_provider_agents.py", "run_provider_agents"),
    ("demo_structured_output.py", "main"),
    ("demo_user_mention_interrupt.py", "main"),
]


def load_example(filename):
    path = ROOT / "examples" / filename
    spec = importlib.util.spec_from_file_location(f"live_example_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(("filename", "entrypoint"), LIVE_EXAMPLES)
def test_feishu_read_diagnostics_require_confirmation_before_credentials_or_network(
    filename, entrypoint, monkeypatch, capsys
):
    module = load_example(filename)
    if hasattr(module, "load_dotenv"):
        monkeypatch.setattr(
            module,
            "load_dotenv",
            lambda *_args, **_kwargs: pytest.fail("dotenv must not load before confirmation"),
        )
    if hasattr(module, "requests"):
        monkeypatch.setattr(
            module.requests,
            "get",
            lambda *_args, **_kwargs: pytest.fail("HTTP GET must not run without confirmation"),
        )
        monkeypatch.setattr(
            module.requests,
            "post",
            lambda *_args, **_kwargs: pytest.fail("HTTP POST must not run without confirmation"),
        )

    before_path = list(sys.path)
    result = getattr(module, entrypoint)([])

    assert result == 2
    assert "--confirm-live" in capsys.readouterr().out
    assert sys.path == before_path


@pytest.mark.parametrize(("filename", "entrypoint"), COST_OR_POSTING_EXAMPLES)
def test_cost_or_posting_examples_require_confirmation_before_live_setup(
    filename, entrypoint, monkeypatch, capsys
):
    module = load_example(filename)
    if hasattr(module, "load_dotenv"):
        monkeypatch.setattr(
            module,
            "load_dotenv",
            lambda *_args, **_kwargs: pytest.fail("dotenv must not load before confirmation"),
        )

    before_path = list(sys.path)
    function = getattr(module, entrypoint)
    result = (
        function()
        if entrypoint in {"quick_debate", "run_provider_debate", "run_provider_agents"}
        else function([])
    )

    assert result == 2
    assert "--confirm-live" in capsys.readouterr().out
    assert sys.path == before_path
