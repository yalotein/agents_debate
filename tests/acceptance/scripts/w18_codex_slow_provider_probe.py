"""Exercise slow Codex-backed GUI controls and process-tree RSS under a cap."""

from __future__ import annotations

import argparse
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path

from streamlit.testing.v1 import AppTest
from runtime_paths import configured_path

CODEX_ADAPTER = configured_path("AGENTS_DEBATE_CODEX_ADAPTER")


def _widget(app, collection_name: str, key: str):
    return next(item for item in getattr(app, collection_name) if item.key == key)


def _process_tree_rss_mib() -> float:
    pending = [os.getpid()]
    seen: set[int] = set()
    rss_kib = 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        proc = Path("/proc") / str(pid)
        try:
            children = (proc / "task" / str(pid) / "children").read_text().split()
            pending.extend(int(child) for child in children)
            for line in (proc / "status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    rss_kib += int(line.split()[1])
                    break
        except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError):
            continue
    return rss_kib / 1024


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true")
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print("No debate started. Pass --confirm-live to run this slow Codex-backed probe.")
        return 2
    if CODEX_ADAPTER is None:
        raise RuntimeError("set AGENTS_DEBATE_CODEX_ADAPTER to the authorized Codex CLI adapter")

    root = Path(__file__).resolve().parents[3]
    old_path = os.environ.get("PATH", "")
    old_outputs = os.environ.get("AGENTS_DEBATE_OUTPUTS_DIR")
    old_dotenv = os.environ.get("PYTHON_DOTENV_DISABLED")
    topic = f"W18 delayed Codex {uuid.uuid4().hex[:8]}"
    app = None
    started = False
    sampler_stop = threading.Event()
    samples: list[float] = []
    pause_latency = None
    resume_latency = None

    with tempfile.TemporaryDirectory(prefix="agents-debate-w18-codex-") as directory:
        base = Path(directory)
        bin_dir = base / "bin"
        outputs = base / "outputs"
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
        os.environ["PATH"] = f"{bin_dir}:{old_path}"
        os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = str(outputs)
        os.environ["PYTHON_DOTENV_DISABLED"] = "1"

        def sample_rss():
            while not sampler_stop.wait(0.5):
                samples.append(_process_tree_rss_mib())

        try:
            app = AppTest.from_file(str(root / "gui" / "app.py"), default_timeout=20).run()
            app.selectbox[0].select("English").run()
            next(
                button for button in app.button if "Configure debate" in button.label
            ).click().run()
            if app.exception:
                raise AssertionError("Configure page raised an AppTest exception")

            _widget(app, "text_input", "topic_input").set_value(topic).run()
            _widget(app, "radio", "agent_mode").set_value("custom").run()
            _widget(app, "slider", "custom_agent_count").set_value(2).run()
            _widget(app, "slider", "max_rounds_input").set_value(1).run()
            _widget(app, "checkbox", "early_termination_input").set_value(False).run()
            _widget(app, "text_input", "agent_name_0").set_value("Agent_1").run()
            _widget(app, "text_input", "agent_name_1").set_value("Agent_2").run()

            start = next(button for button in app.button if "Start Debate" in button.label)
            if start.disabled:
                readiness = [
                    item.value
                    for collection in (app.warning, app.error, app.info)
                    for item in collection
                ]
                raise AssertionError(
                    "Start Debate is disabled with the Codex adapter; "
                    f"readiness_feedback={readiness}"
                )
            baseline_rss = _process_tree_rss_mib()
            sampler = threading.Thread(target=sample_rss, daemon=True)
            sampler.start()
            start.click().run()
            started = True
            runner = app.session_state.get("debate_runner")
            if runner is None:
                raise AssertionError("the GUI did not expose a debate runner")

            deadline = time.monotonic() + 150
            pause_clicked = False
            while runner.status == "running" and time.monotonic() < deadline:
                time.sleep(0.5)
                app.run(timeout=20)
                runner = app.session_state.get("debate_runner", runner)
                if app.exception:
                    raise AssertionError("Live page raised an AppTest exception")
                if not pause_clicked:
                    pause = next((button for button in app.button if "Pause" in button.label), None)
                    if pause is not None:
                        before = time.monotonic()
                        pause.click().run()
                        pause_latency = time.monotonic() - before
                        pause_clicked = True
                        pause_deadline = time.monotonic() + 12
                        while time.monotonic() < pause_deadline:
                            gateway = app.session_state.get("message_gateway")
                            status = gateway.get_status() if gateway else {}
                            if status.get("paused"):
                                break
                            time.sleep(0.5)
                            app.run(timeout=20)
                        resume = next(
                            (button for button in app.button if "Resume" in button.label), None
                        )
                        if resume is None:
                            raise AssertionError("Resume control did not appear after Pause")
                        before = time.monotonic()
                        resume.click().run()
                        resume_latency = time.monotonic() - before

            sampler_stop.set()
            sampler.join(timeout=2)
            runner = app.session_state.get("debate_runner", runner)
            if runner.status != "finished":
                raise AssertionError(f"Codex-backed slow debate ended as {runner.status!r}")
            if not pause_clicked or pause_latency is None or resume_latency is None:
                raise AssertionError("Pause/Resume were not exercised during delayed provider work")
            if pause_latency > 2 or resume_latency > 2:
                raise AssertionError("Pause/Resume UI actions exceeded the 2-second response bound")
            app.run(timeout=20)
            metrics = [metric.value for metric in app.metric]
            if not any("Finished" in value for value in metrics):
                raise AssertionError("Live page did not return to Finished after Resume")
            peak_rss = max(samples, default=baseline_rss)
            print(
                "{"
                f'"status":"passed","provider":"Codex CLI adapter",'
                f'"pause_latency_seconds":{pause_latency:.3f},'
                f'"resume_latency_seconds":{resume_latency:.3f},'
                f'"rss_baseline_mib":{baseline_rss:.1f},'
                f'"rss_peak_mib":{peak_rss:.1f},"rss_samples":{len(samples)},'
                '"delay_seconds_per_speech":8,"app_exceptions":0}'
            )
            return 0
        finally:
            sampler_stop.set()
            if started and app is not None:
                try:
                    gateway = app.session_state.get("message_gateway")
                    orchestrator = app.session_state.get("orchestrator")
                    if gateway is not None:
                        gateway.request_stop()
                    if orchestrator is not None:
                        for agent in getattr(orchestrator, "agents", {}).values():
                            provider = getattr(agent, "provider", None)
                            if provider is not None and hasattr(provider, "stop"):
                                provider.stop()
                except Exception:
                    pass
            for name, value in (
                ("PATH", old_path),
                ("AGENTS_DEBATE_OUTPUTS_DIR", old_outputs),
                ("PYTHON_DOTENV_DISABLED", old_dotenv),
            ):
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


if __name__ == "__main__":
    raise SystemExit(main())
