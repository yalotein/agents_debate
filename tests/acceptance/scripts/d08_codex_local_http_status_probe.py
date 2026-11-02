"""Send synthetic HTTP 401/429/503 responses to Codex CLI via a loopback provider.

The custom provider requires no API key. It listens only on 127.0.0.1, the
request body is discarded, and the Codex CLI runs with user config disabled,
ephemeral state, and the read-only sandbox.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from runtime_paths import configured_path

CODEX_CLI = configured_path("CODEX_CLI_PATH", "codex")
PROXY_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy")


class _StatusServer(ThreadingHTTPServer):
    daemon_threads = True
    request_count = 0
    post_count = 0
    request_paths: list[str] = []

    def __init__(self, status: int):
        self.status = status
        self.request_count = 0
        self.post_count = 0
        self.request_paths = []
        super().__init__(("127.0.0.1", 0), _Handler)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:  # noqa: N802 - stdlib handler API
        # Drain but never retain or print the synthetic request body.
        length = int(self.headers.get("Content-Length", "0"))
        if length:
            self.rfile.read(length)
        self.server.request_count += 1
        self.server.post_count += 1
        self.server.request_paths.append(self.path)
        content_type = "application/json"
        if self.server.post_count > 1:
            status = 200
            reason = "OK"
            content_type = "text/event-stream"
            events = [
                {
                    "type": "response.created",
                    "response": {"id": "resp_local_recovery"},
                },
                {
                    "type": "response.output_item.done",
                    "item": {
                        "type": "message",
                        "role": "assistant",
                        "id": "msg_local_recovery",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "Synthetic recovery succeeded.",
                            }
                        ],
                    },
                },
                {
                    "type": "response.completed",
                    "response": {
                        "id": "resp_local_recovery",
                        "usage": {
                            "input_tokens": 3,
                            "input_tokens_details": {"cached_tokens": 0},
                            "output_tokens": 4,
                            "output_tokens_details": {"reasoning_tokens": 0},
                            "total_tokens": 7,
                        },
                    },
                },
            ]
            payload = "".join(
                f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events
            ).encode("utf-8")
        elif self.server.status == 401:
            status = 401
            reason = "Unauthorized"
            payload = json.dumps(
                {
                    "error": {
                        "message": "synthetic local auth expiry",
                        "type": "authentication_error",
                    }
                }
            ).encode("utf-8")
        else:
            status = self.server.status
            if status == 429:
                reason = "Too Many Requests"
                error_type = "rate_limit_error"
            else:
                reason = "Service Unavailable"
                error_type = "server_error"
            payload = json.dumps(
                {"error": {"message": "synthetic local failure", "type": error_type}}
            ).encode("utf-8")
        self.send_response(status, reason)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Retry-After", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)
        self.close_connection = True

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        # Some Codex builds query the model list before the Responses request.
        self.server.request_count += 1
        self.server.request_paths.append(self.path)
        payload = json.dumps({"object": "list", "data": []}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)
        self.close_connection = True

    def log_message(self, _format: str, *_args: Any) -> None:
        return


def _adapter_source(codex_cli: str, base_url: str, output_path: str, workdir: str) -> str:
    return f"""#!{shutil.which("python3") or "/usr/bin/python3"}
import json, os, subprocess, sys
args = sys.argv[1:]
system = ""
if "--append-system-prompt" in args:
    system = args[args.index("--append-system-prompt") + 1]
instruction = sys.stdin.read()
prompt = ("SYSTEM INSTRUCTIONS:\\n" + system + "\\n\\n" if system else "") + instruction
env = {{key: value for key, value in os.environ.items() if key in {{"PATH", "HOME", "TMP", "TEMP", "TMPDIR", "LANG", "LC_ALL", "XDG_CONFIG_HOME"}}}}
command = [
    {codex_cli!r}, "exec", "--ignore-user-config", "--ephemeral", "--sandbox", "read-only",
    "--skip-git-repo-check", "-C", {workdir!r}, "--json", "--output-last-message", {output_path!r},
    "-m", "gpt-5",
    "-c", "model_provider=local_probe",
    "-c", 'model_providers.local_probe.name="Local probe"',
    "-c", 'model_providers.local_probe.base_url="{base_url}"',
    "-c", "model_providers.local_probe.wire_api=responses",
    "-c", "model_providers.local_probe.request_max_retries=0",
    "-c", "model_providers.local_probe.stream_max_retries=0",
    "-c", "model_providers.local_probe.requires_openai_auth=false",
    "-c", "model_providers.local_probe.supports_websockets=false",
]
try:
    run = subprocess.run(command, input=prompt, text=True, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env=env, timeout=60, check=False)
except subprocess.TimeoutExpired:
    raise SystemExit(124)
if run.returncode != 0:
    raise SystemExit(run.returncode)
try:
    response = open({output_path!r}, encoding="utf-8").read()
except OSError:
    raise SystemExit(1)
print(json.dumps({{"type": "result", "result": response, "num_turns": 1}}))
"""


def _run_case(status: int, codex_cli: str, temp_root: Path) -> dict[str, object]:
    server = _StatusServer(status)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}/v1"
    case_root = temp_root / str(status)
    case_root.mkdir(mode=0o700)
    output_path = case_root / "codex-last-message.txt"
    adapter = case_root / "claude"
    adapter.write_text(
        _adapter_source(codex_cli, base_url, str(output_path), str(case_root)), encoding="utf-8"
    )
    adapter.chmod(adapter.stat().st_mode | stat.S_IXUSR)
    provider = ClaudeCodeProvider(claude_path=str(adapter), timeout=70)
    started = time.monotonic()
    try:
        result = provider.call_agent(
            "Return one short sentence about public libraries.",
            system_prompt="Do not use tools or access files. This is a synthetic error-path check.",
        )
        recovery_result = None
        if status in (401, 429, 503):
            recovery_result = provider.call_agent(
                "Return the synthetic recovery sentence.",
                system_prompt="Do not use tools or access files. This is a synthetic recovery check.",
            )
        elapsed = time.monotonic() - started
        scratch_path = Path(provider._scratch_dir) if provider._scratch_dir else None
        provider.cleanup()
        return {
            "injected_http_status": status,
            "provider_failed_closed": not result.success and bool(result.error),
            "recovery_call_succeeded": bool(
                recovery_result
                and recovery_result.success
                and "Synthetic recovery succeeded." in recovery_result.result
            ),
            "local_requests": server.request_count,
            "local_post_requests": server.post_count,
            "request_paths": sorted(set(server.request_paths)),
            "elapsed_seconds": round(elapsed, 2),
            "provider_scratch_cleaned": scratch_path is None or not scratch_path.exists(),
            "codex_output_file_created": output_path.exists(),
        }
    finally:
        provider.cleanup()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-local",
        action="store_true",
        help="Run Codex CLI against a synthetic loopback-only provider; no upstream API is used.",
    )
    parser.add_argument("--status", type=int, choices=(401, 429, 503), action="append")
    args = parser.parse_args()
    if not args.confirm_local:
        print("No CLI call started. Pass --confirm-local to run the loopback probe.")
        return 2
    if CODEX_CLI is None:
        raise RuntimeError("the Codex CLI executable is unavailable")

    saved_env = dict(os.environ)
    outcomes: list[dict[str, object]] = []
    expected_statuses = args.status or [429, 503]
    try:
        for key in PROXY_KEYS:
            os.environ.pop(key, None)
        for key in (
            "ANTHROPIC_API_KEY",
            "ANTHROPIC_AUTH_TOKEN",
            "ANTHROPIC_BASE_URL",
            "OPENAI_API_KEY",
            "CODEX_HOME",
        ):
            os.environ.pop(key, None)
        with tempfile.TemporaryDirectory(prefix="agents-debate-d08-local-") as temp:
            temp_root = Path(temp)
            os.chmod(temp_root, 0o700)
            os.environ["HOME"] = temp
            os.environ["XDG_CONFIG_HOME"] = temp
            os.environ["PYTHON_DOTENV_DISABLED"] = "1"
            for status in expected_statuses:
                outcomes.append(_run_case(status, str(CODEX_CLI), temp_root))
        print(json.dumps(outcomes, sort_keys=True))
    finally:
        os.environ.clear()
        os.environ.update(saved_env)

    return (
        0
        if len(outcomes) == len(expected_statuses)
        and all(
            item["provider_failed_closed"]
            and item["local_post_requests"] == 2
            and item["request_paths"] == ["/v1/responses"]
            and item["provider_scratch_cleaned"]
            and item["recovery_call_succeeded"]
            for item in outcomes
        )
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
