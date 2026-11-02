"""Run a bounded current-source Streamlit AppTest debate with the Codex adapter."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
import uuid
from pathlib import Path

from streamlit.testing.v1 import AppTest
from runtime_paths import configured_path

CODEX_ADAPTER = configured_path("AGENTS_DEBATE_CODEX_ADAPTER")


def _widget(app, collection_name: str, key: str):
    return next(item for item in getattr(app, collection_name) if item.key == key)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true")
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print("No debate started. Pass --confirm-live to run this Codex-backed AppTest.")
        return 2
    if CODEX_ADAPTER is None:
        raise RuntimeError("set AGENTS_DEBATE_CODEX_ADAPTER to the authorized Codex CLI adapter")

    root = Path(__file__).resolve().parents[3]
    old_path = os.environ.get("PATH", "")
    old_outputs = os.environ.get("AGENTS_DEBATE_OUTPUTS_DIR")
    old_dotenv = os.environ.get("PYTHON_DOTENV_DISABLED")
    topic = f"W06 Codex AppTest {uuid.uuid4().hex[:8]}"
    started = False
    app = None

    with tempfile.TemporaryDirectory(prefix="agents-debate-w06-apptest-") as directory:
        base = Path(directory)
        bin_dir = base / "bin"
        outputs = base / "outputs"
        bin_dir.mkdir()
        outputs.mkdir()
        (bin_dir / "claude").symlink_to(CODEX_ADAPTER)
        os.environ["PATH"] = f"{bin_dir}:{old_path}"
        os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = str(outputs)
        os.environ["PYTHON_DOTENV_DISABLED"] = "1"

        try:
            app = AppTest.from_file(str(root / "gui" / "app.py"), default_timeout=20).run()
            next(
                button
                for button in app.button
                if "开始配置" in button.label or "Configure debate" in button.label
            ).click().run()
            if app.exception:
                raise AssertionError("Configure page raised an AppTest exception")

            _widget(app, "text_input", "topic_input").set_value(topic).run()
            _widget(app, "radio", "agent_mode").set_value("custom").run()
            _widget(app, "slider", "custom_agent_count").set_value(2).run()
            _widget(app, "slider", "max_rounds_input").set_value(2).run()
            _widget(app, "checkbox", "shuffle_speakers_input").set_value(True).run()
            _widget(app, "checkbox", "early_termination_input").set_value(False).run()
            _widget(app, "text_input", "agent_name_0").set_value("Agent_1").run()
            _widget(app, "text_input", "agent_name_1").set_value("Agent_2").run()

            start = next(
                button
                for button in app.button
                if "开始辩论" in button.label or "Start Debate" in button.label
            )
            if start.disabled:
                raise AssertionError("Start Debate remained disabled with the Codex adapter ready")
            start.click().run()
            started = True
            if app.exception:
                raise AssertionError("starting the debate raised an AppTest exception")

            runner = app.session_state.get("debate_runner")
            if runner is None:
                raise AssertionError("the GUI did not expose a debate runner")
            deadline = time.monotonic() + 130
            while runner.status == "running" and time.monotonic() < deadline:
                time.sleep(1)
                app.run(timeout=20)
                runner = app.session_state.get("debate_runner", runner)
            if runner.status != "finished":
                raise AssertionError(f"Codex-backed GUI run ended as {runner.status!r}")

            # The provider may finish before the first polling iteration. In
            # that case the loop above performs no rerun, so the UI-thread
            # terminal sync (which writes the archive) would never execute.
            app.run(timeout=20)
            runner = app.session_state.get("debate_runner", runner)

            if app.exception:
                raise AssertionError("Live page raised an AppTest exception")
            metrics = [metric.value for metric in app.metric]
            if not any("Finished" in value or "已完成" in value for value in metrics):
                raise AssertionError("Live page did not render the finished status metric")
            if not any("2/2" in value for value in metrics):
                raise AssertionError("Live page did not render the final two-round metric")
            if not any("Concluded" in value or "已结束" in value for value in metrics):
                raise AssertionError("Live page did not render the concluded-stage metric")
            state = (runner.result or {}).get("state") or {}
            messages = state.get("messages") or []
            speakers = {
                message.get("agent_name") for message in messages if message.get("agent_name")
            }
            if not {"Agent_1", "Agent_2"}.issubset(speakers):
                raise AssertionError("the live graph did not contain both configured speakers")

            archives = []
            for path in outputs.glob("*.json"):
                data = json.loads(path.read_text(encoding="utf-8"))
                if (data.get("metadata") or {}).get("topic") == topic:
                    archives.append(data)
            if len(archives) != 1:
                output_files = sorted(path.name for path in outputs.iterdir())
                raise AssertionError(
                    "expected one completed archive, found "
                    f"{len(archives)}; outputs={output_files}; "
                    f"last_export_path={bool(app.session_state.get('last_export_path'))}; "
                    f"archive_save_error={bool(app.session_state.get('archive_save_error'))}; "
                    f"runner_final_synced={bool(getattr(runner, 'final_synced', False))}; "
                    f"debate_running={bool(app.session_state.get('debate_running'))}; "
                    f"current_page={app.session_state.get('_current_page_script_hash', 'unknown')}"
                )
            metadata = archives[0].get("metadata") or {}
            if metadata.get("status") != "completed" or metadata.get("total_rounds") != 2:
                raise AssertionError("the archived run did not preserve completed two-round status")
            if metadata.get("shuffle_enabled") is not True:
                raise AssertionError("the archived run lost the browser-selected shuffle setting")
            termination = (archives[0].get("config") or {}).get("termination") or {}
            if termination.get("enable_early_termination") is not False:
                raise AssertionError(
                    "the archived run lost the browser-selected termination setting"
                )
            shuffle_history = archives[0].get("shuffle_history") or []
            if not shuffle_history or any(
                set(item.get("order", [])) != {"Agent_1", "Agent_2"} for item in shuffle_history
            ):
                raise AssertionError("the archive did not preserve full-speaker shuffle history")
            print(
                json.dumps(
                    {
                        "status": "completed",
                        "rounds": metadata.get("total_rounds"),
                        "speaker_count": len(
                            {name for name in speakers if name in {"Agent_1", "Agent_2"}}
                        ),
                        "stage_metric": "Concluded",
                        "provider": "Codex CLI adapter",
                        "app_exceptions": 0,
                    },
                    sort_keys=True,
                )
            )
            return 0
        finally:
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
            if old_path:
                os.environ["PATH"] = old_path
            else:
                os.environ.pop("PATH", None)
            if old_outputs is None:
                os.environ.pop("AGENTS_DEBATE_OUTPUTS_DIR", None)
            else:
                os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = old_outputs
            if old_dotenv is None:
                os.environ.pop("PYTHON_DOTENV_DISABLED", None)
            else:
                os.environ["PYTHON_DOTENV_DISABLED"] = old_dotenv


if __name__ == "__main__":
    raise SystemExit(main())
