#!/usr/bin/env python3
"""Exercise control-token rotation and access-log redaction on real Uvicorn.

Uses only loopback, a random local port, an in-process ASGI app, and synthetic
throwaway tokens. No external provider or Feishu service is contacted.
"""

from __future__ import annotations

import contextlib
import copy
import io
import socket
import threading
import time

import httpx
import uvicorn

from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server.webhook_server import create_app


def free_loopback_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def make_app(token: str):
    manager = MultiFeishuBotManager([{"app_id": "cli_s03probe", "app_secret": "synthetic"}])
    return create_app(
        bot_manager=manager,
        control_token=token,
        strict_bot_tokens=False,
    )


def run_generation(token: str, supplied_tokens: tuple[str, ...]) -> tuple[int, dict[str, int], str]:
    port = free_loopback_port()
    captured = io.StringIO()
    log_config = copy.deepcopy(uvicorn.config.LOGGING_CONFIG)
    log_config["handlers"]["default"]["stream"] = captured
    log_config["handlers"]["access"]["stream"] = captured
    server = uvicorn.Server(
        uvicorn.Config(
            make_app(token),
            host="127.0.0.1",
            port=port,
            log_level="info",
            access_log=True,
            log_config=log_config,
        )
    )

    def serve() -> None:
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            server.run()

    thread = threading.Thread(target=serve, name="s03-uvicorn-probe", daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.02)
        if not server.started:
            raise RuntimeError("loopback Uvicorn did not become ready")

        statuses: dict[str, int] = {}
        with httpx.Client(timeout=3) as client:
            for label, supplied in zip(("old", "new"), supplied_tokens, strict=True):
                response = client.get(
                    f"http://127.0.0.1:{port}/api/status",
                    headers={"X-Debate-Token": supplied},
                )
                statuses[label] = response.status_code
        return port, statuses, captured.getvalue()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        if thread.is_alive():
            server.force_exit = True
            thread.join(timeout=2)
        if thread.is_alive():
            raise RuntimeError("loopback Uvicorn did not stop cleanly")


def main() -> int:
    old_token = "synthetic-s03-old-token-9c4d"
    new_token = "synthetic-s03-new-token-a71f"

    old_port, old_status, old_logs = run_generation(old_token, (old_token, new_token))
    new_port, new_status, new_logs = run_generation(new_token, (old_token, new_token))
    combined_logs = old_logs + new_logs
    leaked = any(secret in combined_logs for secret in (old_token, new_token))
    access_log_requests = combined_logs.count('"GET /api/status HTTP/1.1"')

    print(f"old_generation_port=127.0.0.1:{old_port}")
    print(f"new_generation_port=127.0.0.1:{new_port}")
    print(f"old_generation_statuses={old_status}")
    print(f"new_generation_statuses={new_status}")
    print(f"captured_uvicorn_access_log_requests={access_log_requests}")
    print(f"synthetic_token_in_uvicorn_logs={str(leaked).lower()}")

    expected = old_status == {"old": 200, "new": 401} and new_status == {
        "old": 401,
        "new": 200,
    }
    return 0 if expected and access_log_requests == 4 and not leaked else 1


if __name__ == "__main__":
    raise SystemExit(main())
