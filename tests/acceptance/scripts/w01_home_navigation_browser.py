"""Check localized Home navigation with a real browser and local Streamlit."""

from __future__ import annotations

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


def main() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    temp = Path(tempfile.mkdtemp(prefix="agents-debate-w01-browser-"))
    home = temp / "home"
    outputs = temp / "outputs"
    home.mkdir()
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
        STREAMLIT_BROWSER_GATHER_USAGE_STATS="false",
    )
    log_path = temp / "streamlit.log"
    server = None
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

        with sync_playwright() as playwright:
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
            try:
                for locale, names, paths in (
                    (
                        "en-US",
                        [
                            "Configure debate →",
                            "Open live debate →",
                            "View results →",
                            "Set up Feishu →",
                        ],
                        ["app_configure", "app_live", "app_result", "app_feishu"],
                    ),
                ):
                    context = browser.new_context(
                        viewport={"width": 1280, "height": 900}, locale=locale
                    )
                    page = context.new_page()
                    browser_errors: list[str] = []
                    external_requests: list[str] = []
                    page.on("pageerror", lambda error: browser_errors.append(str(error)))
                    page.on(
                        "console",
                        lambda message: (
                            browser_errors.append(message.text) if message.type == "error" else None
                        ),
                    )
                    page.on(
                        "request",
                        lambda request: (
                            external_requests.append(request.url)
                            if not request.url.startswith(base)
                            else None
                        ),
                    )
                    page.goto(base, wait_until="domcontentloaded", timeout=15000)
                    for name, route in zip(names, paths, strict=True):
                        page.wait_for_function(
                            "markers => { const root = document.querySelector("
                            "'[data-testid=stMainBlockContainer]'); return Boolean(root && "
                            "markers.split('|').some(marker => root.innerText.includes(marker))); }",
                            arg="Welcome to|欢迎使用",
                            timeout=15000,
                        )
                        button = page.get_by_role("button", name=name, exact=True)
                        button.wait_for(state="visible", timeout=10000)
                        button.focus()
                        button.press("Enter")
                        page.wait_for_function(
                            "route => window.location.pathname.endsWith('/' + route)",
                            arg=route,
                            timeout=10000,
                        )
                        checks += 1
                        print(f"PASS {locale}: keyboard route {route}", flush=True)
                        if route != "app_feishu":
                            home_link = page.get_by_role("link", name=re.compile("Home|主页"))
                            home_link.wait_for(state="visible", timeout=5000)
                            home_link.click(timeout=5000)
                            page.wait_for_function(
                                "() => window.location.pathname === '/' || "
                                "window.location.pathname.endsWith('/app_home')",
                                timeout=10000,
                            )
                    if browser_errors or external_requests:
                        raise AssertionError(
                            f"{locale}: browser errors={browser_errors[:3]}, "
                            f"external requests={external_requests[:3]}"
                        )
                    context.close()
            finally:
                browser.close()
        print(
            f"PASS: {checks} keyboard Home route activations in English; "
            "loopback only, no browser errors, no external requests, no debate started"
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
