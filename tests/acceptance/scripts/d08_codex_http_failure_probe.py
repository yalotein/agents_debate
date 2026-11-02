"""Exercise Codex CLI's real HTTPS client against local 429/503 proxy replies.

The proxy accepts CONNECT but never establishes TLS, so no credentials or
application requests are forwarded upstream.
"""

from __future__ import annotations

import argparse
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from runtime_paths import configured_path

CODEX_ADAPTER = configured_path("AGENTS_DEBATE_CODEX_ADAPTER")
CODEX_CLI = configured_path("CODEX_CLI_PATH", "codex")


class _ConnectProxy(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, status: int):
        self.status = status
        self.connect_count = 0
        super().__init__(("127.0.0.1", 0), _Handler)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_CONNECT(self):  # noqa: N802 - stdlib handler API
        self.server.connect_count += 1
        reason = "Too Many Requests" if self.server.status == 429 else "Service Unavailable"
        self.wfile.write(
            f"HTTP/1.1 {self.server.status} {reason}\r\n"
            "Content-Length: 0\r\nConnection: close\r\n\r\n".encode("ascii")
        )
        self.wfile.flush()
        self.close_connection = True

    def log_message(self, _format, *_args):
        return


def run_case(status: int) -> dict[str, object]:
    proxy = _ConnectProxy(status)
    thread = threading.Thread(target=proxy.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{proxy.server_port}"
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        os.environ[key] = url
    provider = ClaudeCodeProvider(claude_path=str(CODEX_ADAPTER), timeout=90)
    try:
        result = provider.call_agent(
            "Say one short sentence about public libraries.",
            system_prompt="Do not use tools, inspect files, or browse.",
        )
        return {
            "injected_proxy_status": status,
            "provider_reported_success": bool(result.success),
            "error_present": bool(result.error),
            "proxy_connects": proxy.connect_count,
        }
    finally:
        provider.cleanup()
        proxy.shutdown()
        proxy.server_close()
        thread.join(timeout=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-local", action="store_true")
    args = parser.parse_args(argv)
    if not args.confirm_local:
        print("No Codex call started. Pass --confirm-local to use synthetic loopback errors.")
        return 2
    if CODEX_ADAPTER is None or CODEX_CLI is None:
        raise RuntimeError(
            "set AGENTS_DEBATE_CODEX_ADAPTER and make codex available via PATH or CODEX_CLI_PATH"
        )

    proxy_keys = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")
    old_proxy_values = {key: os.environ.get(key) for key in proxy_keys}
    outcomes = []
    try:
        for status in (429, 503):
            outcome = run_case(status)
            outcomes.append(outcome)
            if outcome["proxy_connects"] < 1:
                break
    finally:
        for key, value in old_proxy_values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    print(json.dumps(outcomes, sort_keys=True))
    return (
        0
        if len(outcomes) == 2
        and all(
            item["proxy_connects"] > 0 and not item["provider_reported_success"]
            for item in outcomes
        )
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
