"""Exercise documented archive backup/restore through the actual Results GUI."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import stat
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


def main() -> int:
    temp_root = Path(tempfile.mkdtemp(prefix="agents-debate-x13-restore-"))
    source_outputs = temp_root / "source-instance" / "outputs"
    source_outputs.mkdir(parents=True, mode=0o700)
    restore_outputs = temp_root / "restored-instance" / "outputs"
    restore_outputs.mkdir(parents=True, mode=0o700)

    archive = json.loads(
        (ROOT / "tests" / "acceptance" / "fixtures" / "debate_w10_completed.json").read_text(
            encoding="utf-8"
        )
    )
    archive["schema_version"] = 1
    archive["metadata"]["topic"] = "X13 restored completed archive"
    source_archive = source_outputs / "debate_x13_completed.json"
    source_archive.write_text(json.dumps(archive), encoding="utf-8")
    source_archive.chmod(0o600)
    if stat.S_IMODE(source_archive.stat().st_mode) != 0o600:
        raise AssertionError("source archive fixture did not have owner-only permissions")

    # This deliberately follows docs/DEPLOYMENT.md's archive-only tar workflow.
    backup_path = temp_root / "archives.tar.gz"
    subprocess.run(["tar", "-czf", str(backup_path), "-C", str(source_outputs), "."], check=True)
    listing = subprocess.run(
        ["tar", "-tzf", str(backup_path)], check=True, text=True, capture_output=True
    ).stdout.splitlines()
    if set(listing) != {"./", "./debate_x13_completed.json"}:
        raise AssertionError(f"backup does not contain the archive: {listing}")
    subprocess.run(
        [
            "tar",
            "-xzf",
            str(backup_path),
            "--no-same-owner",
            "-C",
            str(restore_outputs),
        ],
        check=True,
    )
    restored_archive = restore_outputs / source_archive.name
    if (
        not restored_archive.is_file()
        or restored_archive.read_bytes() != source_archive.read_bytes()
    ):
        raise AssertionError("restored archive bytes differ from the verified backup source")
    if stat.S_IMODE(restored_archive.stat().st_mode) != 0o600:
        raise AssertionError("restored archive permissions are not owner-only 0600")

    port = free_port()
    base = f"http://127.0.0.1:{port}"
    home = temp_root / "home"
    home.mkdir()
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
            "AGENTS_DEBATE_OUTPUTS_DIR": str(restore_outputs),
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        }
    )

    log_path = temp_root / "streamlit.log"
    server = None
    browser_errors: list[str] = []
    failed_requests: list[str] = []
    bad_responses: list[str] = []
    checks = 4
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
                page.get_by_text("Past debates (1)", exact=False).wait_for(timeout=10000)
                expander = page.get_by_test_id("stExpander").filter(has_text="Past debates")
                expander.locator("summary").click()
                picker = page.get_by_role("combobox", name="Pick a past debate")
                picker.focus()
                picker.press("Home")
                picker.press("Enter")
                page.get_by_role("button", name="Load").click()
                page.get_by_text(re.compile("Debate finished|辩论已完成")).wait_for(timeout=10000)
                page.get_by_text("X13 restored completed archive", exact=True).wait_for(
                    timeout=10000
                )
                page.get_by_text("Completed conclusion marker", exact=False).wait_for(timeout=10000)
                checks += 4
            finally:
                browser.close()

        if browser_errors or failed_requests or bad_responses:
            raise AssertionError(
                f"browser={browser_errors[:5]}, failed={failed_requests[:5]}, "
                f"http={bad_responses[:5]}"
            )
        print(
            f"PASS: {checks} documented backup/restore + Results GUI checks; "
            "archive integrity, completed status, topic, and conclusion verified; "
            "browser/network/HTTP errors=0"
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
