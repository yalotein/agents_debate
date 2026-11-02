#!/usr/bin/env python3
"""Exercise agents_memory connect timeout and debate continuity locally.

Requires the sibling ``agents_memory`` checkout and its runtime dependencies.
The synthetic PostgreSQL endpoint binds only to 127.0.0.1, accepts a socket,
and deliberately never speaks the PostgreSQL protocol. No external service,
credential, model, or database is used.
"""

from __future__ import annotations

import contextlib
import io
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[3]
MEMORY_ROOT = REPO_ROOT.parent / "agents_memory"
if not MEMORY_ROOT.is_dir():
    raise SystemExit(f"Sibling agents_memory checkout is required at {MEMORY_ROOT}")
sys.path.insert(0, str(MEMORY_ROOT))

from agents_debate.agents.provider_agent import ProviderAgent  # noqa: E402
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig  # noqa: E402
from agents_debate.core.message_gateway import reset_message_gateway  # noqa: E402
from agents_debate.orchestrator import DebateOrchestrator  # noqa: E402
from agents_debate.providers.base import AgentResult  # noqa: E402


class SyntheticProvider:
    def call_agent(self, instruction: str, system_prompt: str | None = None, **kwargs):
        return AgentResult(
            success=True,
            result="Synthetic speech proves the core debate continues.",
            trajectory=[],
            metadata={},
        )

    def stop(self) -> None:
        pass


def main() -> None:
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    accepted = threading.Event()
    release = threading.Event()

    def stalled_postgres_handshake() -> None:
        try:
            connection, _address = listener.accept()
            accepted.set()
            with connection:
                release.wait(timeout=12)
        finally:
            listener.close()

    server = threading.Thread(target=stalled_postgres_handshake, daemon=True)
    server.start()
    agent = ProviderAgent(
        name="Bot_1",
        persona="synthetic test participant",
        provider=SyntheticProvider(),
        stance="support",
    )
    config = DebateConfig(
        topic="Optional memory timeout must not stop the debate",
        agents=[AgentConfig(name="Bot_1", role="test participant", stance="support")],
        termination=TerminationConfig(max_rounds=1),
    )
    reset_message_gateway()

    env = {
        "AGENTS_MEMORY_DSN": f"postgresql://synthetic:synthetic@127.0.0.1:{port}/fake",
        "AGENTS_DEBATE_OUTPUTS_DIR": "",
    }
    for name in (
        "MODERATOR_LLM_PROVIDER",
        "MODERATOR_LLM_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENAI_API_KEY",
        "MINIMAX_API_KEY",
    ):
        env[name] = ""

    try:
        with tempfile.TemporaryDirectory(prefix="agents-debate-m03-") as output_dir:
            env["AGENTS_DEBATE_OUTPUTS_DIR"] = output_dir
            logs = io.StringIO()
            started = time.monotonic()
            with patch.dict(os.environ, env):
                with contextlib.redirect_stdout(logs):
                    orchestrator = DebateOrchestrator(use_provider_agent=True, post_speech_delay=0)
                    orchestrator.setup(config, prebuilt_agents={"Bot_1": agent})
                    memory_disabled = (
                        orchestrator.memory_client is not None
                        and not orchestrator.memory_client.enabled
                    )
                    result = orchestrator.run_debate()
            elapsed = time.monotonic() - started
            messages = result.get("state", {}).get("messages", [])
            synthetic_speech_present = any(
                "Synthetic speech proves the core debate continues." in str(message)
                for message in messages
            )
            dsn_not_logged = f"127.0.0.1:{port}" not in logs.getvalue()

            assert accepted.is_set(), "database driver never reached the local stalled socket"
            assert elapsed < 8, f"connection failure exceeded the 8-second bound ({elapsed:.2f}s)"
            assert memory_disabled, "memory must disable after connect timeout"
            assert result.get("success") is True, "core debate must survive the memory timeout"
            assert synthetic_speech_present, "synthetic participant speech must reach state"
            assert dsn_not_logged, "the synthetic DSN must not appear in application logs"
            print(
                "stalled_socket=accepted memory_disabled=true debate_success=true "
                f"synthetic_speech=true elapsed_seconds={elapsed:.2f} dsn_not_logged=true"
            )
    finally:
        release.set()
        server.join(timeout=1)


if __name__ == "__main__":
    main()
