"""Verify two isolated GUI sessions run concurrent real Codex-backed debates."""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import Browser, Page, sync_playwright
from runtime_paths import configured_path

CODEX_ADAPTER = configured_path("AGENTS_DEBATE_CODEX_ADAPTER")
CHROMIUM = configured_path("PLAYWRIGHT_CHROMIUM_PATH", "google-chrome")


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _configure(page: Page, base: str, topic: str, names: tuple[str, str]) -> None:
    # Streamlit can serve its HTML before its frontend has hydrated. Waiting
    # for DOMContentLoaded has intermittently stalled despite a healthy HTTP
    # response, so synchronize on the rendered navigation control instead.
    page.goto(base, wait_until="commit", timeout=20_000)
    configure_link = page.get_by_role("link", name=re.compile("Configure|配置"))
    configure_link.wait_for(state="visible", timeout=90_000)
    configure_link.evaluate("element => element.click()")
    page.wait_for_url(re.compile(r".*/app_configure(?:\?.*)?$"), timeout=15_000)
    topic_input = page.get_by_test_id("stTextInput").locator("input").nth(0)
    try:
        topic_input.wait_for(state="visible", timeout=90_000)
    except Exception as exc:
        diagnostics = page.evaluate(
            "() => ({url: location.href, title: document.title, "
            "body: document.body.innerText.slice(0, 240), "
            "testids: [...new Set([...document.querySelectorAll('[data-testid]')]"
            ".map(node => node.getAttribute('data-testid')))].slice(0, 30)})"
        )
        print(f"CONFIG DIAGNOSTIC: {json.dumps(diagnostics, ensure_ascii=False)}", flush=True)
        raise RuntimeError("Configure topic field did not hydrate") from exc
    topic_input.fill(topic)
    max_rounds = page.get_by_role("slider", name=re.compile("Max Rounds|最大轮数"))
    max_rounds.wait_for(state="visible", timeout=45_000)
    max_rounds.press("Home")  # minimum one round, before custom-mode rerender

    custom_mode = page.get_by_test_id("stRadio").get_by_text(
        re.compile("Custom|自定义"), exact=False
    )
    custom_mode.wait_for(state="visible", timeout=15_000)
    custom_mode.evaluate("element => element.click()")

    agent_count = page.get_by_role("slider", name=re.compile("Agent Count|智能体数量"))
    agent_count.wait_for(state="visible", timeout=45_000)
    agent_count.press("Home")  # minimum two agents

    # The custom-mode and agent-count widgets rerun Streamlit. Wait for the
    # resulting pair of inputs as a group, then reacquire the locator for each
    # action so a React/Streamlit replacement cannot leave a stale node.
    name_selector = 'input[data-testid="stTextInputField"][aria-label="Name"]'
    page.wait_for_function(
        "selector => document.querySelectorAll(selector).length === 2",
        arg=name_selector,
        timeout=90_000,
    )
    for index, name in enumerate(names):
        page.locator(name_selector).nth(index).fill(name, timeout=30_000)
    page.wait_for_function(
        "({selector, expected}) => [...document.querySelectorAll(selector)]"
        ".map(input => input.value).join('\\n') === expected.join('\\n')",
        arg={"selector": name_selector, "expected": list(names)},
        timeout=30_000,
    )
    # Explicitly blur the final text input so Streamlit commits its widget
    # state before the start button is activated programmatically.
    page.locator(name_selector).nth(1).evaluate("element => element.blur()")
    page.wait_for_timeout(500)


def _start_debates(pages: list[Page]) -> None:
    # Submit both starts before waiting for navigation or provider work so the
    # first run cannot finish while the second browser is still being prepared.
    for index, page in enumerate(pages, start=1):
        print(f"RUN: clicking Start Debate {index}", flush=True)
        start = page.get_by_role("button", name=re.compile("Start Debate|开始辩论"))
        start.wait_for(state="visible", timeout=30_000)
        start.click(timeout=15_000, force=True, no_wait_after=True)
        print(f"RUN: Start Debate {index} click returned", flush=True)

    for index, page in enumerate(pages, start=1):
        page.wait_for_function(
            "() => window.location.pathname.endsWith('/app_live') || "
            "document.querySelector('[data-testid=stMainBlockContainer]')?.innerText.includes("
            "'Debate running in background') || "
            "document.querySelector('[data-testid=stMainBlockContainer]')?.innerText.includes("
            "'后台辩论进行中')",
            timeout=60_000,
        )
        if not page.url.split("?", 1)[0].endswith("/app_live"):
            page.get_by_role("button", name=re.compile("Live|实况")).click(timeout=15_000)
        page.wait_for_url(re.compile(r".*/app_live(?:\?.*)?$"), timeout=30_000)
        stop = page.get_by_role("button", name=re.compile("Stop Debate|停止辩论"))
        try:
            stop.wait_for(state="visible", timeout=30_000)
        except Exception as exc:
            body = page.evaluate("() => document.body?.innerText || ''")
            if "Finished" in body or "Completed" in body:
                raise RuntimeError(
                    f"debate {index} finished before overlap could be verified"
                ) from exc
            raise RuntimeError(f"debate {index} did not expose its Stop control") from exc
        print(f"PASS: Stop control {index} visible", flush=True)


def _stop_if_running(page: Page) -> None:
    try:
        stop = page.get_by_role("button", name=re.compile("Stop Debate|停止辩论"))
        if stop.is_visible() and stop.is_enabled():
            stop.click(timeout=3_000, no_wait_after=True)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true")
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print("No debate started. Pass --confirm-live to run two Codex-backed debates.")
        return 2
    if CODEX_ADAPTER is None:
        raise RuntimeError("set AGENTS_DEBATE_CODEX_ADAPTER to the authorized Codex CLI adapter")
    if CHROMIUM is None:
        raise RuntimeError("install Chrome or set PLAYWRIGHT_CHROMIUM_PATH")
    root = Path(__file__).resolve().parents[3]
    topics = [f"W15 isolated Codex {name} {uuid.uuid4().hex}" for name in ("alpha", "beta")]
    names = [(f"W15Alpha_{i}", f"W15Beta_{i}") for i in (1, 2)]
    port = _port()
    base = f"http://127.0.0.1:{port}"
    previous_env = {
        key: os.environ.get(key)
        for key in (
            "PATH",
            "AGENTS_DEBATE_OUTPUTS_DIR",
            "PYTHON_DOTENV_DISABLED",
            "AGENTS_DEBATE_CITATION_CHECK",
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS",
        )
    }

    with tempfile.TemporaryDirectory(prefix="agents-debate-w15-codex-browser-") as directory:
        base_dir = Path(directory)
        bin_dir = base_dir / "bin"
        outputs = base_dir / "outputs"
        bin_dir.mkdir()
        outputs.mkdir()
        wrapper = bin_dir / "claude"
        wrapper.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "--version" ] || { [ "$1" = "auth" ] && [ "$2" = "status" ]; }; then\n'
            f'  exec "{CODEX_ADAPTER}" "$@"\n'
            "fi\n"
            "sleep 8\n"
            f'exec "{CODEX_ADAPTER}" "$@"\n',
            encoding="utf-8",
        )
        wrapper.chmod(0o700)
        server_log = (base_dir / "streamlit.log").open("wb")
        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{bin_dir}:{env.get('PATH', '')}",
                "AGENTS_DEBATE_OUTPUTS_DIR": str(outputs),
                "AGENTS_DEBATE_CITATION_CHECK": "0",
                "PYTHON_DOTENV_DISABLED": "1",
                "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
                "PYTHONUNBUFFERED": "1",
            }
        )
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(root / "gui" / "app.py"),
                "--server.address",
                "127.0.0.1",
                "--server.port",
                str(port),
                "--server.headless",
                "true",
                "--server.fileWatcherType",
                "none",
            ],
            cwd=root,
            env=env,
            stdout=server_log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        browser: Browser | None = None
        pages: list[Page] = []
        errors: list[str] = []
        external_requests: list[str] = []
        finished = False
        playwright = None

        try:
            health = f"http://127.0.0.1:{port}/_stcore/health"
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError("isolated Streamlit server exited before health check")
                try:
                    with urlopen(health, timeout=1) as response:
                        if response.status == 200 and response.read() == b"ok":
                            break
                except (OSError, URLError):
                    time.sleep(0.25)
            else:
                raise TimeoutError("isolated Streamlit server did not become healthy")
            print("PASS: isolated Streamlit server healthy", flush=True)

            playwright = sync_playwright().start()
            browser = playwright.chromium.launch(
                headless=True,
                executable_path=str(CHROMIUM),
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
            print("PASS: bounded Chromium launched", flush=True)
            contexts = [
                browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
                for _ in range(2)
            ]
            pages = [context.new_page() for context in contexts]
            print("PASS: two browser contexts created", flush=True)
            for page in pages:
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on(
                    "console",
                    lambda message: (
                        errors.append(message.text) if message.type == "error" else None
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

            for index, page in enumerate(pages):
                _configure(page, base, topics[index], names[index])
            print("PASS: both browser sessions configured", flush=True)

            _start_debates(pages)
            print("RUN: both Codex debate starts submitted", flush=True)

            # Both independent browser sessions must own a live run at the
            # same time, with their own stop control and isolated state.
            for index, page in enumerate(pages):
                page.get_by_role("button", name=re.compile("Stop Debate|停止辩论")).wait_for(
                    state="visible", timeout=30_000
                )
                body = page.evaluate("() => document.body?.innerText || ''")
                if "Finished" in body or "Completed" in body:
                    raise AssertionError("a GUI session did not retain its own active debate")
                if names[1 - index][0] in body or topics[1 - index] in body:
                    raise AssertionError("active GUI session exposed the other debate")
            print("PASS: both browser sessions overlapped", flush=True)

            for index, page in enumerate(pages):
                terminal = page.get_by_text(
                    re.compile(r"^Finished$|^Completed$|^Failed$"), exact=True
                )
                try:
                    terminal.wait_for(timeout=310_000)
                except Exception as exc:
                    body = page.locator("body").inner_text()
                    if "Debate failed" in body or "辩论失败" in body:
                        raise RuntimeError(
                            "Codex-backed GUI debate reached the failure state"
                        ) from exc
                    raise RuntimeError(
                        "Codex-backed GUI debate missed the 310-second deadline"
                    ) from exc
                body = page.locator("body").inner_text()
                if "Debate failed" in body or "辩论失败" in body or "Failed" in body:
                    raise AssertionError("Codex-backed GUI debate failed")
                transcript = page.locator("body").inner_text()
                if not all(name in transcript for name in names[index]):
                    raise AssertionError("completed GUI transcript lost one of its own speakers")
                if any(name in transcript for name in names[1 - index]):
                    raise AssertionError(
                        "completed GUI transcript exposed another session's speakers"
                    )
                print(f"PASS: debate {index + 1} completed", flush=True)

            # Verify each browser can reach only its own current result.
            for index, page in enumerate(pages):
                page.get_by_role("link", name=re.compile("Results|结果")).click(timeout=15_000)
                page.wait_for_url(re.compile(r".*/app_result(?:\?.*)?$"), timeout=15_000)
                body = page.locator("body").inner_text()
                if topics[index] not in body or topics[1 - index] in body:
                    raise AssertionError("GUI result page mixed or lost concurrent debate state")
                if errors or external_requests:
                    raise AssertionError(
                        f"unexpected browser diagnostics: errors={len(errors)}, "
                        f"external_requests={len(external_requests)}"
                    )

            archives = []
            for path in outputs.glob("*.json"):
                data = json.loads(path.read_text(encoding="utf-8"))
                if (data.get("metadata") or {}).get("topic") in topics:
                    archives.append(data)
            if len(archives) != 2:
                raise AssertionError(f"expected two isolated archives, found {len(archives)}")
            for index, topic in enumerate(topics):
                archive = next(item for item in archives if item["metadata"].get("topic") == topic)
                transcript = json.dumps(archive, ensure_ascii=False)
                if archive["metadata"].get("status") != "completed":
                    raise AssertionError("concurrent Codex archive did not complete")
                if archive["metadata"].get("total_messages", 0) < 2:
                    raise AssertionError("concurrent Codex archive has no complete transcript")
                if topics[1 - index] in transcript or names[1 - index][0] in transcript:
                    raise AssertionError("concurrent debate archive contains foreign session data")

            finished = True
            print(
                json.dumps(
                    {
                        "status": "passed",
                        "provider": "Codex CLI adapter",
                        "browser_sessions": 2,
                        "overlap_observed": True,
                        "completed_archives": 2,
                        "cross_session_leaks": 0,
                        "browser_errors": 0,
                        "external_browser_requests": 0,
                    },
                    sort_keys=True,
                )
            )
            return 0
        finally:
            if not finished:
                for page in pages:
                    _stop_if_running(page)
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass
            if playwright is not None:
                try:
                    playwright.stop()
                except Exception:
                    pass
            if server.poll() is None:
                server.send_signal(signal.SIGTERM)
                try:
                    server.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(server.pid, signal.SIGKILL)
                    server.wait(timeout=5)
            server_log.close()
            for key, value in previous_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


if __name__ == "__main__":
    raise SystemExit(main())
