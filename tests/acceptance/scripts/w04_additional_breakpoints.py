"""Exercise all GUI routes at tablet/desktop breakpoints in local Chromium.

This smoke test uses only the actual local Streamlit app and fixture-free
empty states. It does not start a debate or contact external providers.
"""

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
ROUTES = ("app_home", "app_configure", "app_live", "app_result", "app_feishu")
VIEWPORTS = ((768, 1024), (1024, 768))


def audit_config_help(page, locale: str) -> int:
    """Verify visible Configure help tooltips in the requested UI language."""
    english = locale == "en-US"
    page.get_by_test_id("stRadio").get_by_text("Custom" if english else "自定义", exact=True).click(
        timeout=10000, no_wait_after=True
    )
    page.get_by_text("Agent Count" if english else "智能体数量", exact=True).wait_for(timeout=15000)

    expander = page.get_by_test_id("stExpander").filter(
        has_text="Advanced Settings" if english else "高级设置"
    )
    details = expander.get_by_test_id("stExpanderDetails")
    if details.get_attribute("inert") is not None:
        expander.locator("summary").click(timeout=5000)
    page.wait_for_function(
        """() => {
          const details = [...document.querySelectorAll('[data-testid="stExpanderDetails"]')]
            .find(element => element.innerText.includes('Allow Web Research') ||
              element.innerText.includes('允许 Agent 联网检索'));
          return details && !details.hasAttribute('inert');
        }""",
        timeout=5000,
    )

    expected = {
        "Maximum number of debate rounds (1-20)" if english else "辩论的最大轮数（1-20）",
        (
            "Randomize the speaker order each round to reduce order bias"
            if english
            else "随机调整每轮智能体发言顺序，减少顺序偏差"
        ),
        (
            "End early when the round-overlap threshold is reached or the flow-control model judges discussion should stop. Vocabulary overlap is not agreement."
            if english
            else "达到轮间词汇重合阈值，或流控模型判断适合结束时，提前终止辩论。词汇重合不等于观点一致。"
        ),
        "Number of agents in the debate (2-6)" if english else "参与辩论的智能体数量（2-6）",
        (
            "When off, Claude cannot use WebSearch/WebFetch tools"
            if english
            else "关闭后 Claude 将无法使用 WebSearch/WebFetch 工具"
        ),
        (
            "Can also come from the {PROVIDER}_API_KEY or MODERATOR_LLM_API_KEY env vars"
            if english
            else "也可通过环境变量 {PROVIDER}_API_KEY 或 MODERATOR_LLM_API_KEY 提供"
        ),
    }
    icons = page.get_by_test_id("stTooltipIcon")
    if icons.count() < len(expected):
        raise AssertionError(f"only {icons.count()} Configure help icons rendered")
    visible_tooltips: set[str] = set()
    for index in range(icons.count()):
        icon = icons.nth(index)
        if not icon.is_visible():
            continue
        icon.scroll_into_view_if_needed()
        box = icon.bounding_box()
        if not box:
            raise AssertionError(f"Configure tooltip {index} has no visible bounds")
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_timeout(450)
        visible_tooltips.update(
            " ".join(text.split()) for text in page.locator('[role="tooltip"]').all_inner_texts()
        )
    missing = [text for text in expected if " ".join(text.split()) not in visible_tooltips]
    if missing:
        raise AssertionError(f"{locale} missing Configure help tooltip(s): {missing}")
    return len(expected)


def audit_config_accessible_names(page, locale: str) -> int:
    """Smoke-check accessible role/name exposure for primary Configure controls."""
    english = locale == "en-US"
    controls = (
        page.get_by_role("textbox", name="Topic" if english else "辩题"),
        page.get_by_role("slider", name="Max Rounds" if english else "最大轮数"),
        page.get_by_role(
            "checkbox", name="Shuffle speaker order each round" if english else "每轮随机发言顺序"
        ),
        page.get_by_role("radio", name="Custom" if english else "自定义"),
        page.get_by_role("button", name=re.compile("Start Debate|开始辩论")),
    )
    for control in controls:
        control.wait_for(state="visible", timeout=15000)
    return len(controls)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    temp_root = Path(tempfile.mkdtemp(prefix="agents-debate-w04-breakpoints-"))
    home = temp_root / "home"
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
            "AGENTS_DEBATE_OUTPUTS_DIR": str(temp_root / "outputs"),
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
            "PATH": f"{fake_bin}{os.pathsep}{env.get('PATH', '')}",
        }
    )
    log_path = temp_root / "streamlit.log"
    server = None
    checks = 0
    completed = False
    errors: list[str] = []
    requested: list[str] = []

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
                    for width, height in VIEWPORTS:
                        context = browser.new_context(
                            viewport={"width": width, "height": height}, locale=locale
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
                        page.on("request", lambda req: requested.append(req.url))
                        response = page.goto(base, wait_until="domcontentloaded")
                        if response is None or response.status != 200:
                            raise AssertionError(
                                f"{locale} {width}x{height} home: bad HTTP response"
                            )
                        # Browser locale is only the first-visit default; choose
                        # the UI language explicitly so the audit checks both
                        # translations even when Streamlit reuses/sticks a locale.
                        language = "English" if locale == "en-US" else "中文"
                        page.get_by_test_id("stAppViewContainer").wait_for(timeout=15000)
                        page.get_by_text("语言 / Language", exact=True).wait_for(timeout=15000)
                        selector = page.get_by_role("combobox").first
                        selector.click(timeout=10000)
                        page.get_by_role("option", name=language, exact=True).click(timeout=10000)
                        expected_welcome = "Welcome to" if locale == "en-US" else "欢迎使用"
                        page.get_by_text(expected_welcome, exact=False).wait_for(timeout=10000)
                        for route in ROUTES:
                            if route != "app_home":
                                page.locator(f'a[href*="{route}"]').first.click()
                                page.wait_for_url(f"**/{route}", timeout=10000)
                            page.get_by_test_id("stAppViewContainer").wait_for(timeout=10000)
                            page.wait_for_timeout(250)
                            measured = page.evaluate("""() => ({
                                  viewport: window.innerWidth,
                                  root: document.documentElement.scrollWidth,
                                  body: document.body.scrollWidth
                                })""")
                            if any(measured[key] > width for key in ("root", "body")):
                                raise AssertionError(
                                    f"{locale} {width}x{height} {route}: overflow {measured}"
                                )
                            if measured["viewport"] != width:
                                raise AssertionError(
                                    f"{locale} {width}x{height} {route}: viewport mismatch {measured}"
                                )
                            checks += 1

                        # Exercise the core Configure draft field at both breakpoints;
                        # submit only invalid setups; never start a debate.
                        page.locator('a[href*="app_configure"]').first.click()
                        page.wait_for_url("**/app_configure", timeout=10000)
                        checks += audit_config_help(page, locale)
                        checks += audit_config_accessible_names(page, locale)
                        text_inputs = page.locator('[data-testid="stTextInput"] input')
                        text_input = text_inputs.nth(0)
                        text_input.fill("responsive layout draft")
                        if text_input.input_value() != "responsive layout draft":
                            raise AssertionError(
                                f"{locale} {width}x{height}: topic draft did not persist"
                            )
                        checks += 1

                        start = page.get_by_role("button", name=re.compile("Start Debate|开始辩论"))
                        if not start.is_enabled():
                            raise AssertionError(
                                "fixture Claude CLI should enable the Start button"
                            )

                        # Empty topic
                        text_input.fill("")
                        start.click()
                        empty_error = (
                            "Enter the debate topic" if locale == "en-US" else "输入要辩论的话题"
                        )
                        page.get_by_text(empty_error, exact=True).wait_for(timeout=5000)
                        checks += 1

                        # The input widget itself caps the inclusive 2,000-character limit.
                        text_inputs.nth(0).fill("x" * 2001)
                        entered_topic = text_inputs.nth(0).input_value()
                        if len(entered_topic) > 2000:
                            raise AssertionError("topic input accepted more than 2,000 characters")
                        start.click()
                        if "/app_live" in page.url:
                            raise AssertionError("over-limit topic unexpectedly started a debate")
                        checks += 1

                        # Duplicate names are case-insensitive and rejected before orchestration.
                        text_inputs.nth(0).fill("Valid topic")
                        custom_mode = "Custom" if locale == "en-US" else "自定义"
                        page.get_by_text(custom_mode, exact=True).click()
                        text_inputs = page.locator('[data-testid="stTextInput"] input')
                        text_inputs.nth(1).fill("Alice")
                        page.locator('[data-testid="stTextInput"] input').nth(2).fill("alice")
                        start.click()
                        duplicate_error = (
                            "Agent names must be unique (case-insensitive)"
                            if locale == "en-US"
                            else "智能体名称必须唯一（不区分大小写）"
                        )
                        page.get_by_text(duplicate_error, exact=True).wait_for(timeout=5000)
                        if "/app_live" in page.url:
                            raise AssertionError(
                                "invalid configuration unexpectedly started a debate"
                            )
                        checks += 1
                        context.close()
            finally:
                browser.close()

        if errors:
            raise AssertionError(f"browser errors: {errors[:5]}")
        external = [url for url in requested if not url.startswith(base)]
        if external:
            raise AssertionError(f"unexpected external requests: {external[:5]}")
        archives = list((temp_root / "outputs").glob("*.json"))
        if archives:
            raise AssertionError(f"invalid setup unexpectedly created archives: {len(archives)}")
        print(
            f"PASS: {checks} route/interaction/validation checks; locales=en-US,zh-CN; "
            "viewports=768x1024,1024x768; no overflow, browser errors, or external requests"
        )
        completed = True
        return 0
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        if completed:
            subprocess.run(["gio", "trash", str(temp_root)], check=False, capture_output=True)
        else:
            print(f"W04 diagnostics retained at {temp_root}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
