"""Exercise a successful local-fixture debate through GUI and browser diagnostics."""

from __future__ import annotations

import argparse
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


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def sidebar_is_collapsed(sidebar) -> bool:
    """Support Streamlit releases that expose either collapse attribute."""
    return (
        sidebar.get_attribute("data-collapsed") == "true"
        or sidebar.get_attribute("aria-expanded") == "false"
    )


def wait_for_home(page, *, timeout: int = 30000) -> None:
    """Wait for localized Home text in the rendered main container."""
    page.get_by_test_id("stMainBlockContainer").wait_for(timeout=timeout)
    page.wait_for_function(
        """(marker) => {
            const root = document.querySelector('[data-testid="stMainBlockContainer"]');
            return Boolean(root && marker.split('|').some((part) => root.innerText.includes(part)));
        }""",
        arg="Welcome to|欢迎使用",
        timeout=timeout,
    )


def wait_for_route(page, route: str, *, timeout: int = 15000) -> None:
    """Wait for Streamlit's client-side multipage route without a nav-event race."""
    page.wait_for_function(
        "route => window.location.pathname.replace(/\\/$/, '') === route",
        arg=route,
        timeout=timeout,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mobile-width",
        type=int,
        default=390,
        help="touch-emulated mobile viewport width (320–600 CSS pixels)",
    )
    args = parser.parse_args()
    if not 320 <= args.mobile_width <= 600:
        parser.error("--mobile-width must be between 320 and 600")
    mobile_width = args.mobile_width
    mobile_height = 720 if mobile_width <= 320 else 844
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    temp_root = Path(tempfile.mkdtemp(prefix="agents-debate-w20-success-"))
    home = temp_root / "home"
    outputs = temp_root / "outputs"
    home.mkdir()
    fake_bin = temp_root / "bin"
    fake_bin.mkdir()
    (fake_bin / "claude").symlink_to(
        ROOT / "tests" / "acceptance" / "fixtures" / "fake_claude_cli.py"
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
    errors: list[str] = []
    failed_requests: list[str] = []
    bad_responses: list[str] = []
    requested_urls: list[str] = []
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
                for locale in ("en-US", "zh-CN"):
                    context = browser.new_context(
                        viewport={"width": 1280, "height": 720}, locale=locale
                    )
                    page = context.new_page()
                    page.on("pageerror", lambda exc: errors.append(str(exc)))
                    page.on(
                        "console",
                        lambda msg: errors.append(msg.text) if msg.type == "error" else None,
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
                    wait_for_home(page)
                    configure_link = page.get_by_role("link", name=re.compile("Configure|配置"))
                    configure_link.wait_for(state="visible", timeout=10000)
                    configure_link.click(no_wait_after=True)
                    wait_for_route(page, "/app_configure")
                    topic_value = f"W20 local success {locale}"
                    page.locator('[data-testid="stTextInput"] input').nth(0).fill(topic_value)
                    slider = page.get_by_role(
                        "slider", name="Max Rounds" if locale == "en-US" else "最大轮数"
                    )
                    slider.focus()
                    slider.press("Home")
                    page.get_by_role("button", name=re.compile("Start Debate|开始辩论")).click(
                        no_wait_after=True
                    )
                    wait_for_route(page, "/app_live")
                    page.get_by_test_id("stMainBlockContainer").get_by_text(
                        "Finished" if locale == "en-US" else "已完成", exact=False
                    ).wait_for(timeout=20000)
                    page.locator('a[href*="app_result"]').first.click(no_wait_after=True)
                    wait_for_route(page, "/app_result")
                    page.get_by_text(topic_value, exact=False).first.wait_for(timeout=10000)
                    checks += 4
                    context.close()

                # A touch-emulated mobile-width success workflow supports W19's
                # main-action requirement rather than only checking page fit.
                context = browser.new_context(
                    viewport={"width": mobile_width, "height": mobile_height},
                    locale="en-US",
                    is_mobile=True,
                    has_touch=True,
                )
                page = context.new_page()
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.on(
                    "console",
                    lambda msg: errors.append(msg.text) if msg.type == "error" else None,
                )
                page.on(
                    "requestfailed",
                    lambda req: failed_requests.append(f"{req.method} {req.url}: {req.failure}"),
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
                wait_for_home(page)
                configure_link = page.get_by_role("link", name="Configure")
                configure_link.wait_for(state="visible", timeout=10000)
                configure_link.tap(timeout=5000, no_wait_after=True)
                wait_for_route(page, "/app_configure")
                page.get_by_test_id("stSidebar").get_by_test_id("stBaseButton-headerNoPadding").tap(
                    timeout=5000
                )
                page.wait_for_function(
                    "(() => { const el = document.querySelector('[data-testid=stSidebar]'); "
                    "return el?.getAttribute('data-collapsed') === 'true' || "
                    "el?.getAttribute('aria-expanded') === 'false'; })()",
                    timeout=5000,
                )
                mobile_topic = f"W20 local success mobile {mobile_width}px"
                page.get_by_role("textbox", name="Topic").fill(mobile_topic)
                mobile_slider = page.get_by_role("slider", name="Max Rounds")
                mobile_slider.focus()
                mobile_slider.press("Home")
                start = page.get_by_role("button", name=re.compile("Start Debate"))
                start.scroll_into_view_if_needed()
                start.tap(timeout=5000, no_wait_after=True)
                wait_for_route(page, "/app_live")
                page.get_by_test_id("stMainBlockContainer").get_by_text(
                    "Finished", exact=False
                ).wait_for(timeout=20000)
                live_width = page.evaluate("document.documentElement.scrollWidth")
                if live_width > mobile_width:
                    raise AssertionError(
                        f"mobile Live horizontal overflow: {live_width}px > {mobile_width}px"
                    )
                result_link = page.get_by_role("link", name=re.compile("Result|结果"))
                if not result_link.get_attribute("href"):
                    raise AssertionError("mobile Result route link has no href")
                # Streamlit multipage route paths are client-side links; direct
                # document navigation to /app_result returns a server 404.
                page.evaluate(
                    "selector => document.querySelector(selector).click()", 'a[href*="app_result"]'
                )
                wait_for_route(page, "/app_result")
                sidebar = page.get_by_test_id("stSidebar")
                if not sidebar_is_collapsed(sidebar):
                    sidebar.get_by_test_id("stBaseButton-headerNoPadding").tap(timeout=5000)
                expander = page.get_by_test_id("stExpander").filter(has_text="Past debates")
                expander.locator("summary").tap(timeout=5000)
                mobile_picker = page.get_by_role("combobox", name="Pick a past debate")
                mobile_picker.focus()
                mobile_picker.press("ArrowDown")
                mobile_picker.press("Enter")
                page.get_by_role("button", name="Load").tap(timeout=5000)
                page.get_by_text(mobile_topic, exact=False).first.wait_for(timeout=10000)
                result_width = page.evaluate("document.documentElement.scrollWidth")
                if result_width > mobile_width:
                    raise AssertionError(
                        f"mobile Result horizontal overflow: {result_width}px > {mobile_width}px"
                    )
                checks += 7
                context.close()

                archives = sorted(outputs.glob("*.json"))
                if len(archives) != 3:
                    raise AssertionError(f"expected 3 completed archives, found {len(archives)}")
                for archive in archives:
                    data = json.loads(archive.read_text(encoding="utf-8"))
                    if data.get("metadata", {}).get("status") != "completed":
                        raise AssertionError(f"archive is not completed: {archive.name}")
                    checks += 1

                # Restart the GUI process with the same isolated output directory and
                # prove the persisted archive can be selected and rendered anew.
                server.terminate()
                server.wait(timeout=10)
                with log_path.open("a", encoding="utf-8") as log:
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
                        raise RuntimeError(
                            f"restarted Streamlit exited early with status {server.returncode}"
                        )
                    try:
                        with urllib.request.urlopen(f"{base}/_stcore/health", timeout=1) as resp:
                            if resp.status == 200:
                                break
                    except (OSError, urllib.error.URLError):
                        time.sleep(0.2)
                else:
                    raise TimeoutError("restarted Streamlit did not become ready")

                context = browser.new_context(
                    viewport={"width": 1280, "height": 720}, locale="en-US"
                )
                page = context.new_page()
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.on(
                    "console",
                    lambda msg: errors.append(msg.text) if msg.type == "error" else None,
                )
                page.on(
                    "requestfailed",
                    lambda req: failed_requests.append(f"{req.method} {req.url}: {req.failure}"),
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
                wait_for_home(page)
                result_link = page.get_by_role("link", name=re.compile("Result|结果"))
                result_link.wait_for(state="visible", timeout=10000)
                result_link.click(no_wait_after=True)
                wait_for_route(page, "/app_result")
                expander = page.get_by_test_id("stExpander").filter(has_text="Past debates")
                expander.locator("summary").click()
                picker = page.get_by_role("combobox", name="Pick a past debate")
                picker.focus()
                picker.press("ArrowDown")
                picker.press("Enter")
                page.get_by_role("button", name="Load").click()
                page.get_by_text(re.compile("Debate finished|辩论已完成")).wait_for(timeout=10000)
                # The archive picker sorts by saved time, so it may load the
                # mobile run instead of either localized desktop run.
                page.get_by_text(re.compile("W20 local success")).first.wait_for(timeout=10000)
                checks += 1
                context.close()
            finally:
                browser.close()

        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        server_error_like = [
            line
            for line in log_text.splitlines()
            if re.search(r"\b(error|exception|traceback|failed)\b", line, re.I)
        ]
        expected_fallback = [
            line
            for line in server_error_like
            if "conclusion (exception details omitted)" in line
            or "Failed to generate conclusion; using a state-derived fallback" in line
        ]
        unexplained_server_errors = [
            line for line in server_error_like if line not in expected_fallback
        ]
        external = [url for url in requested_urls if not url.startswith(base)]
        if errors or failed_requests or bad_responses or external or unexplained_server_errors:
            raise AssertionError(
                "unexpected diagnostics: "
                f"browser={errors[:3]}, failed={failed_requests[:3]}, "
                f"http={bad_responses[:3]}, external={external[:3]}, "
                f"server={unexplained_server_errors[:3]}"
            )
        checks += 1
        print(
            f"PASS: {checks} successful local GUI/browser checks; browser_errors=0, "
            f"failed_requests=0, bad_http=0, external_requests=0, "
            f"expected_fallback_lines={len(expected_fallback)}, unexplained_server_errors=0; "
            f"three completed archives, mobile={mobile_width}x{mobile_height}; "
            "reloaded after GUI process restart; "
            "local fixture only"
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
