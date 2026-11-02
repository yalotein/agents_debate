"""Touch-emulated mobile interaction smoke for primary Configure controls."""

from __future__ import annotations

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


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def audit_touch_controls(page, locale: str) -> int:
    english = locale == "en-US"
    configure = "Configure" if english else "配置"
    topic = "Topic" if english else "辩题"
    shuffle = "Shuffle speaker order each round" if english else "每轮随机发言顺序"
    custom = "Custom" if english else "自定义"
    advanced = "Advanced Settings" if english else "高级设置"
    early_termination = "Allow early termination" if english else "允许提前终止"

    # Mobile starts with the sidebar overlaying the app, so expose the route
    # link, navigate, and collapse it before touching the underlying form.
    page.get_by_role("link", name=configure).tap(timeout=5000)
    page.wait_for_url("**/app_configure", timeout=10000)
    collapse = page.get_by_test_id("stSidebar").get_by_test_id("stBaseButton-headerNoPadding")
    collapse.tap(timeout=5000)
    page.wait_for_function(
        "document.querySelector('[data-testid=stSidebar]')?.getAttribute('aria-expanded') === 'false'",
        timeout=5000,
    )

    topic_input = page.get_by_role("textbox", name=topic)
    topic_input.tap(timeout=5000)
    topic_input.fill("touch-emulated mobile draft")
    if topic_input.input_value() != "touch-emulated mobile draft":
        raise AssertionError(f"{locale}: topic draft did not persist after touch focus")

    shuffle_box = page.get_by_role("checkbox", name=shuffle)
    initial_shuffle = shuffle_box.is_checked()
    page.get_by_text(shuffle, exact=True).tap(timeout=5000)
    if shuffle_box.is_checked() == initial_shuffle:
        raise AssertionError(f"{locale}: speaker-order checkbox did not toggle by touch")

    custom_radio = page.get_by_role("radio", name=custom)
    page.get_by_text(custom, exact=True).tap(timeout=5000)
    if not custom_radio.is_checked():
        raise AssertionError(f"{locale}: Custom mode did not select by touch")
    page.get_by_text("Agent Count" if english else "智能体数量", exact=True).wait_for(timeout=5000)

    expander = page.get_by_test_id("stExpander").filter(has_text=advanced)
    expander.locator("summary").tap(timeout=5000)
    page.wait_for_function(
        """() => [...document.querySelectorAll('[data-testid="stExpanderDetails"]')]
          .some(element => !element.hasAttribute('inert') &&
            (element.innerText.includes('Allow early termination') ||
             element.innerText.includes('允许提前终止')))""",
        timeout=5000,
    )

    early_box = page.get_by_role("checkbox", name=early_termination)
    initial_early = early_box.is_checked()
    page.get_by_text(early_termination, exact=True).tap(timeout=5000)
    page.wait_for_function(
        """({label, expected}) => {
          const control = [...document.querySelectorAll('input[type="checkbox"]')]
            .find(element => element.getAttribute('aria-label') === label);
          return control && control.checked === expected;
        }""",
        arg={"label": early_termination, "expected": not initial_early},
        timeout=5000,
    )
    if early_box.is_checked() == initial_early:
        raise AssertionError(f"{locale}: early-termination checkbox did not toggle by touch")
    return 6


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    temp_root = Path(tempfile.mkdtemp(prefix="agents-debate-w04-mobile-touch-"))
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
    checks = 0
    errors: list[str] = []
    requests: list[str] = []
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
                        viewport={"width": 390, "height": 844},
                        locale=locale,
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
                        "response",
                        lambda response: (
                            errors.append(f"HTTP {response.status} {response.url}")
                            if response.status >= 400
                            else None
                        ),
                    )
                    page.on("request", lambda request: requests.append(request.url))
                    page.goto(base, wait_until="domcontentloaded")
                    page.get_by_text("Welcome to" if locale == "en-US" else "欢迎使用").wait_for(
                        timeout=10000
                    )
                    checks += audit_touch_controls(page, locale)
                    width = page.evaluate("document.documentElement.scrollWidth")
                    if width > 390:
                        raise AssertionError(f"{locale}: mobile horizontal overflow ({width}px)")
                    checks += 1
                    context.close()

                if errors:
                    raise AssertionError(f"browser errors observed: {errors}")
                if any(not request.startswith(base) for request in requests):
                    raise AssertionError("external request observed during local touch smoke")
                if outputs.exists() and list(outputs.glob("*.json")):
                    raise AssertionError("touch smoke unexpectedly created a debate archive")
                print(
                    f"PASS: {checks} touch-emulated mobile checks; "
                    "390x844; locales=en-US,zh-CN; no debate started"
                )
                return 0
            finally:
                browser.close()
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
