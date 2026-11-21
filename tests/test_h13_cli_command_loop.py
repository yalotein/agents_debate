"""H13 command-loop behavior with local stdin and an isolated gateway."""

import logging
import time
from types import SimpleNamespace

from agents_debate import commands
from agents_debate import cli
from agents_debate.core.message_gateway import MessageGateway


def test_command_loop_dispatches_controls_and_exits_cleanly(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    gateway = MessageGateway()
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)
    inputs = iter(["/help", "/status", "/pause", "/resume add a counterpoint", "/stop", "exit"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))

    commands.interactive_command_loop()

    status = gateway.get_status()
    assert status["stop_requested"] is True
    assert status["interrupt_requested"] is True
    assert status["pause_requested"] is False
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["message"] == "add a counterpoint"
    assert "available commands" in caplog.text.lower()
    assert "pause requested" in caplog.text.lower()
    assert "resume requested with user input" in caplog.text.lower()
    assert "stop requested" in caplog.text.lower()
    assert "type ctrl+d or exit to leave" in caplog.text.lower()


def test_command_loop_eof_exits_without_error(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    gateway = MessageGateway()
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)

    def eof(_prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    commands.interactive_command_loop()

    assert not gateway.check_stop()
    assert "exiting" in caplog.text.lower()


def test_resume_command_releases_pause_and_queues_the_message(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)
    gateway.request_pause()

    assert commands.handle_command("/resume address the latest concern") is True

    assert gateway.wait_if_paused(poll_seconds=0.01) is False
    interrupt = gateway.check_and_clear_interrupt()
    assert interrupt is not None
    assert interrupt["message"] == "address the latest concern"


def test_resume_command_without_message_only_releases_pause(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)
    gateway.request_pause()

    assert commands.handle_command("/resume") is True

    assert gateway.wait_if_paused(poll_seconds=0.01) is False
    assert gateway.check_interrupt() is None


def test_main_interactive_cli_controls_the_running_orchestrator(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)
    config_inputs = iter(["A local test topic", "", "Alice,support,Expert,ai", "", "1"])
    monkeypatch.setattr(
        cli,
        "console",
        SimpleNamespace(input=lambda _prompt="": next(config_inputs), print=lambda *_a: None),
    )
    command_inputs = iter(["/resume add a concern", "/stop", "exit"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(command_inputs))
    monkeypatch.setattr(cli, "check_environment", lambda *_: True)
    monkeypatch.setattr(cli.sys, "stdin", SimpleNamespace(isatty=lambda: True))

    class RunningOrchestrator:
        def __init__(self, **_kwargs):
            self.config = None

        def setup(self, config):
            self.config = config

        def run_debate(self):
            deadline = time.monotonic() + 3
            while not gateway.check_stop() and time.monotonic() < deadline:
                time.sleep(0.005)
            assert gateway.check_stop()
            interrupt = gateway.check_interrupt()
            assert interrupt is not None
            assert interrupt["message"] == "add a concern"
            return {"success": True}

    monkeypatch.setattr(cli, "DebateOrchestrator", RunningOrchestrator)

    cli.interactive_mode()

    assert gateway.check_stop()
