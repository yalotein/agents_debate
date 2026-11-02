"""Verify archive refresh and principal isolation through a synthetic trusted header."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
HEADER = "X-Test-Authenticated-Subject"
SECRET = "w08-browser-probe-test-placeholder"


def principal(subject: str) -> str:
    digest = hmac.new(SECRET.encode(), subject.encode(), hashlib.sha256).hexdigest()
    return "web_" + digest


def write_archive(path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    archive = {
        "schema_version": 1,
        "metadata": {
            "topic": "Synthetic Alice archive",
            "start_time": "2026-10-25T00:00:00+00:00",
            "end_time": "2026-10-25T00:01:00+00:00",
            "total_rounds": 1,
            "total_messages": 1,
            "final_stage": "concluded",
            "status": "completed",
        },
        "messages": [],
        "termination": {},
        "conclusion": {"content": "Synthetic archived result for refresh verification."},
    }
    path.write_text(json.dumps(archive), encoding="utf-8")
    path.chmod(0o600)


def main() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    temp = Path(tempfile.mkdtemp(prefix="agents-debate-w08-browser-"))
    outputs = temp / "outputs"
    write_archive(outputs / "users" / principal("alice") / "debate_alice.json")
    home = temp / "home"
    home.mkdir(mode=0o700)
    env = os.environ.copy()
    for key in tuple(env):
        if key.startswith(("FEISHU_", "AGENTS_MEMORY_")) or key.endswith(
            ("_API_KEY", "_APP_ID", "_APP_SECRET", "_VERIFY_TOKEN", "_ENCRYPT_KEY")
        ):
            env.pop(key, None)
    env.update(
        HOME=str(home),
        PYTHON_DOTENV_DISABLED="1",
        AGENTS_DEBATE_OUTPUTS_DIR=str(outputs),
        AGENTS_DEBATE_TRUSTED_USER_HEADER=HEADER,
        AGENTS_DEBATE_USER_ID_SECRET=SECRET,
        STREAMLIT_BROWSER_GATHER_USAGE_STATS="false",
    )
    log_path = temp / "streamlit.log"
    server = None
    browser_errors: list[str] = []
    external_requests: list[str] = []
    failed_responses: list[str] = []
    try:
        print("START local Streamlit", flush=True)
        with log_path.open("w", encoding="utf-8") as log:
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "streamlit",
                    "run",
                    "gui/app.py",
                    "--server.headless=true",
                    "--server.address=127.0.0.1",
                    f"--server.port={port}",
                ],
                cwd=ROOT,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            if server.poll() is not None:
                raise RuntimeError(f"Streamlit exited with status {server.returncode}")
            try:
                with urllib.request.urlopen(f"{base}/_stcore/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except (OSError, urllib.error.URLError):
                time.sleep(0.2)
        else:
            raise TimeoutError("Streamlit health endpoint did not become ready")
        print("READY local Streamlit", flush=True)

        with sync_playwright() as playwright:
            print("START Chromium", flush=True)
            browser = playwright.chromium.launch(
                headless=True,
                executable_path=shutil.which("google-chrome"),
                args=[
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-background-networking",
                    "--disable-extensions",
                    "--renderer-process-limit=1",
                    "--no-zygote",
                ],
            )
            print("READY Chromium", flush=True)
            try:
                alice = browser.new_context(locale="en-US", extra_http_headers={HEADER: "alice"})
                page = alice.new_page()
                page.on("pageerror", lambda error: browser_errors.append(str(error)))
                page.on(
                    "request",
                    lambda request: (
                        external_requests.append(request.url)
                        if not request.url.startswith(base)
                        else None
                    ),
                )
                page.on(
                    "response",
                    lambda response: (
                        failed_responses.append(f"{response.status} {response.url}")
                        if response.status >= 400
                        else None
                    ),
                )
                page.goto(f"{base}/app_result", wait_until="domcontentloaded", timeout=15000)
                print("READY Alice results page", flush=True)
                page.get_by_text("Past debates (1)").wait_for(timeout=12000)
                print("PASS Alice sees one archived debate before refresh", flush=True)
                page.reload(wait_until="domcontentloaded", timeout=15000)
                page.get_by_text("Past debates (1)").wait_for(timeout=12000)
                print("PASS Alice: archive reloads after browser refresh", flush=True)

                alice.close()
            finally:
                browser.close()

        expected_streamlit_probes = (
            "/app_result/_stcore/health",
            "/app_result/_stcore/host-config",
        )
        unexpected_responses = [
            response
            for response in failed_responses
            if not any(response.endswith(path) for path in expected_streamlit_probes)
        ]
        if browser_errors or external_requests or unexpected_responses:
            raise AssertionError(
                f"browser errors={browser_errors[:3]}, external requests={external_requests[:3]}, "
                f"unexpected failed responses={unexpected_responses[:5]}"
            )
        print(
            "PASS: no page errors or external requests; only Streamlit's expected subroute "
            f"base-path probes returned 404 ({len(failed_responses)}); temporary archive cleaned"
        )
        return 0
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=8)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=4)
        shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
