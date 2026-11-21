"""Exercise the GUI's local CLI speech-failure path in both UI languages."""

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
CANARY = "PRIVATE_CLAUDE_STDERR_CANARY"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    temp_root = Path(tempfile.mkdtemp(prefix="agents-debate-w04-cli-failure-"))
    home = temp_root / "home"
    outputs = temp_root / "outputs"
    home.mkdir()
    fake_bin = temp_root / "bin"
    fake_bin.mkdir()
    (fake_bin / "claude").symlink_to(
        ROOT / "tests" / "acceptance" / "fixtures" / "failing_claude_cli.py"
    )

    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("FEISHU_", "AGENTS_MEMORY_")) or name.endswith(
            ("_API_KEY", "_APP_ID", "_APP_SECRET", "_VERIFY_TOKEN", "_ENCRYPT_KEY")
        ):
            env.pop(name, None)
    env.update(
        {
            "HOME": str(home),
            "PYTHON_DOTENV_DISABLED": "1",
            "AGENTS_DEBATE_OUTPUTS_DIR": str(outputs),
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
            "PATH": f"{fake_bin}{os.pathsep}{env.get('PATH', '')}",
        }
    )

    log_path = temp_root / "streamlit.log"
    server = None
    checks = 0
    browser_errors: list[str] = []
    failed_requests: list[str] = []
    bad_responses: list[str] = []
    requested_urls: list[str] = []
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
                for locale in ("en-US", "zh-CN"):
                    context = browser.new_context(
                        viewport={"width": 1024, "height": 768}, locale=locale
                    )
                    page = context.new_page()
                    page.on("pageerror", lambda exc: browser_errors.append(str(exc)))
                    page.on(
                        "console",
                        lambda msg: (
                            browser_errors.append(msg.text) if msg.type == "error" else None
                        ),
                    )
                    page.on(
                        "requestfailed",
                        lambda req: failed_requests.append(
                            f"{req.method} {req.url}: {req.failure}"
                        ),
                    )
                    page.on("request", lambda req: requested_urls.append(req.url))
                    page.on(
                        "response",
                        lambda response: (
                            bad_responses.append(f"HTTP {response.status} {response.url}")
                            if response.status >= 400
                            else None
                        ),
                    )
                    page.goto(base, wait_until="domcontentloaded")
                    page.locator('a[href*="app_configure"]').first.click()
                    page.wait_for_url("**/app_configure", timeout=10000)
                    topic = page.locator('[data-testid="stTextInput"] input').nth(0)
                    topic.fill("local CLI speech failure privacy probe")
                    rounds = page.get_by_role(
                        "slider", name="Max Rounds" if locale == "en-US" else "最大轮数"
                    )
                    rounds.focus()
                    rounds.press("Home")
                    page.get_by_role("button", name=re.compile("Start Debate|开始辩论")).click()
                    page.wait_for_url(re.compile(r".*/app_live(?:\?.*)?$"), timeout=10000)
                    # The status metric, not any text: the zh controls help
                    # also contains 已完成 and matched while the debate ran.
                    terminal_label = "🏁 " + ("Finished" if locale == "en-US" else "已完成")
                    page.get_by_test_id("stMainBlockContainer").get_by_text(
                        terminal_label, exact=False
                    ).wait_for(timeout=20000)
                    page.locator('a[href*="app_result"]').first.click()
                    page.wait_for_url(re.compile(r".*/app_result(?:\?.*)?$"), timeout=10000)
                    page.get_by_text(
                        "Speech failed; see sanitized application diagnostics", exact=False
                    ).filter(visible=True).first.wait_for(timeout=10000)
                    body = page.locator("body").inner_text()
                    if CANARY in body:
                        raise AssertionError(f"{locale} leaked private CLI stderr to the browser")
                    checks += 2
                    context.close()

                if not outputs.exists():
                    raise AssertionError("successful archive fixture was not created")
                archives = sorted(outputs.glob("*.json"))
                if len(archives) != 2:
                    raise AssertionError(f"expected one archive per locale, found {len(archives)}")
                for archive in archives:
                    payload = json.loads(archive.read_text(encoding="utf-8"))
                    serialized = json.dumps(payload, ensure_ascii=False)
                    if CANARY in serialized:
                        raise AssertionError(f"private CLI stderr leaked into {archive.name}")
                    if "Speech failed; see sanitized application diagnostics" not in serialized:
                        raise AssertionError(f"sanitized failure missing from {archive.name}")
                    checks += 1
            finally:
                browser.close()

        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        if CANARY in log_text:
            raise AssertionError("private CLI stderr leaked into the Streamlit server log")
        server_error_like = [
            line
            for line in log_text.splitlines()
            if re.search(r"\b(error|exception|traceback|failed)\b", line, re.I)
        ]
        expected_fallback_lines = [
            line
            for line in server_error_like
            # Sanitized diagnostics (utils/diagnostics.py): the fixed cause, no stderr.
            if "Provider speech failed; cause: Claude Code CLI exited with status 23" in line
            or "Agent failed to speak; " in line
            # The judge runs on the same failing CLI (row 3.1): a fixed notice.
            or "[Judge] Judge CLI call failed; exception details omitted" in line
        ]
        unexplained_server_errors = [
            line for line in server_error_like if line not in expected_fallback_lines
        ]
        external_requests = [url for url in requested_urls if not url.startswith(base)]
        if browser_errors:
            raise AssertionError(f"browser errors: {browser_errors[:5]}")
        if failed_requests:
            raise AssertionError(f"failed requests: {failed_requests[:5]}")
        if bad_responses:
            raise AssertionError(f"HTTP error responses: {bad_responses[:5]}")
        if external_requests:
            raise AssertionError(f"unexpected external requests: {external_requests[:5]}")
        if unexplained_server_errors:
            raise AssertionError(
                f"unexplained server error-like log lines: {unexplained_server_errors[:5]}"
            )
        checks += 1
        print(
            f"PASS: {checks} local CLI speech-failure privacy/browser checks; "
            f"browser_errors={len(browser_errors)}, failed_requests={len(failed_requests)}, "
            f"bad_http={len(bad_responses)}, external_requests={len(external_requests)}, "
            f"expected_fallback_log_lines={len(expected_fallback_lines)}, "
            f"unexplained_server_errors={len(unexplained_server_errors)}; "
            "local fake only; no provider, Feishu, or memory service"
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
