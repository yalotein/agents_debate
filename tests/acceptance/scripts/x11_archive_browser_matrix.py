"""Verify malformed archives stay isolated while valid terminal archives load."""

from __future__ import annotations

import json
import os
import re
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
FIXTURES = ROOT / "tests" / "acceptance" / "fixtures"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    temp_root = Path(tempfile.mkdtemp(prefix="agents-debate-x11-browser-"))
    outputs = temp_root / "outputs"
    outputs.mkdir()
    completed = json.loads((FIXTURES / "debate_w10_completed.json").read_text(encoding="utf-8"))
    completed["schema_version"] = 1
    (outputs / "debate_02_completed.json").write_text(json.dumps(completed), encoding="utf-8")
    shutil.copyfile(FIXTURES / "debate_w10_aborted.json", outputs / "debate_01_aborted.json")
    (outputs / "debate_90_truncated.json").write_text('{"metadata":', encoding="utf-8")
    (outputs / "debate_91_unknown.json").write_text(
        json.dumps(
            {
                "schema_version": 999,
                "metadata": {"topic": "unsupported schema"},
                "messages": [],
                "termination": {},
                "conclusion": None,
            }
        ),
        encoding="utf-8",
    )
    (outputs / "debate_92_boolean_version.json").write_text(
        json.dumps(
            {
                "schema_version": True,
                "metadata": {"topic": "boolean version"},
                "messages": [],
                "termination": {},
                "conclusion": None,
            }
        ),
        encoding="utf-8",
    )
    (outputs / "debate_93_missing_termination.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "metadata": {"topic": "missing termination"},
                "messages": [],
                "conclusion": None,
            }
        ),
        encoding="utf-8",
    )
    (outputs / "debate_94_invalid_utf8.json").write_bytes(b"\xff\xfe\xfa")

    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("FEISHU_", "AGENTS_MEMORY_")) or name.endswith(
            ("_API_KEY", "_APP_ID", "_APP_SECRET", "_VERIFY_TOKEN", "_ENCRYPT_KEY")
        ):
            env.pop(name, None)
    env.update(
        {
            "HOME": str(temp_root / "home"),
            "PYTHON_DOTENV_DISABLED": "1",
            "AGENTS_DEBATE_OUTPUTS_DIR": str(outputs),
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        }
    )
    Path(env["HOME"]).mkdir()
    log_path = temp_root / "streamlit.log"
    server = None
    browser_errors: list[str] = []
    failed_requests: list[str] = []
    bad_responses: list[str] = []
    checks = 0
    try:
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
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if server.poll() is not None:
                raise RuntimeError(f"Streamlit exited early with status {server.returncode}")
            try:
                with urllib.request.urlopen(f"{base}/_stcore/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except (OSError, urllib.error.URLError):
                time.sleep(0.2)
        else:
            raise TimeoutError("Streamlit health endpoint did not become ready")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=True,
                executable_path=shutil.which("google-chrome"),
                args=["--no-sandbox"],
            )
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800}, locale="en-US")
                page.on("pageerror", lambda exc: browser_errors.append(str(exc)))
                page.on(
                    "console",
                    lambda msg: browser_errors.append(msg.text) if msg.type == "error" else None,
                )
                page.on(
                    "requestfailed",
                    lambda req: failed_requests.append(f"{req.method} {req.url}: {req.failure}"),
                )
                page.on(
                    "response",
                    lambda response: (
                        bad_responses.append(f"HTTP {response.status} {response.url}")
                        if response.status >= 400
                        else None
                    ),
                )
                page.goto(base, wait_until="domcontentloaded")
                page.locator('a[href*="app_result"]').first.click()
                page.wait_for_url("**/app_result", timeout=10000)
                page.get_by_text("Skipped 5 unreadable or unsupported archive(s)").wait_for(
                    timeout=10000
                )
                checks += 1
                expander = page.get_by_test_id("stExpander").filter(has_text="Past debates")
                page.get_by_text("Past debates (2)", exact=False).wait_for(timeout=5000)
                checks += 1
                expander.locator("summary").click()
                picker = page.get_by_role("combobox", name="Pick a past debate")
                picker.focus()
                picker.press("Home")
                picker.press("Enter")
                page.get_by_role("button", name="Load").click()
                page.get_by_text(re.compile("Debate finished|辩论已完成")).wait_for(timeout=10000)
                page.get_by_text("W10 completed fixture", exact=True).wait_for(timeout=10000)
                checks += 2

            finally:
                browser.close()

        if browser_errors or failed_requests or bad_responses:
            raise AssertionError(
                f"browser={browser_errors[:5]}, failed={failed_requests[:5]}, "
                f"http={bad_responses[:5]}"
            )
        print(
            f"PASS: {checks} archive isolation/load checks; 5 malformed archives skipped; "
            "schema-v1 completed and legacy-v0 aborted choices remain available; "
            "completed archive loads; browser/network/HTTP errors=0"
        )
        return 0
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        shutil.rmtree(temp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
