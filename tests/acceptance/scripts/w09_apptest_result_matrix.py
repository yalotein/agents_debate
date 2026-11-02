"""Verify current-source archived debate details through Streamlit AppTest."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest


def main() -> int:
    root = Path(__file__).resolve().parents[3]
    gui_path = root / "gui" / "app.py"
    previous_outputs = os.environ.get("AGENTS_DEBATE_OUTPUTS_DIR")
    previous_dotenv = os.environ.get("PYTHON_DOTENV_DISABLED")

    with tempfile.TemporaryDirectory(prefix="agents-debate-w09-apptest-") as directory:
        outputs = Path(directory) / "outputs"
        outputs.mkdir()
        archive_path = outputs / "debate_w09_result.json"
        archive_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "metadata": {
                        "topic": "W09 result rendering fixture",
                        "total_rounds": 2,
                        "total_messages": 2,
                        "final_stage": "concluded",
                        "status": "completed",
                    },
                    "messages": [
                        {
                            "agent": "Agent_1",
                            "role": "agent",
                            "content": "W09 transcript rendering marker",
                            "round": 2,
                            "stage": "closing",
                            "resources": [],
                        }
                    ],
                    "resources": {
                        "total_count": 1,
                        "all_resources": [
                            {
                                "title": "Synthetic format-checked source",
                                "url": "https://example.invalid/w09-source",
                                "format_valid": True,
                                "verified": False,
                            }
                        ],
                    },
                    "termination": {
                        "reason": "max_rounds",
                        "round_vocabulary_overlap": 0.72,
                        "round_vocabulary_overlap_measured": True,
                    },
                    "conclusion": {"content": "W09 conclusion rendering marker"},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        os.environ["PYTHON_DOTENV_DISABLED"] = "1"
        os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = str(outputs)
        try:
            app = AppTest.from_file(str(gui_path), default_timeout=20).run()
            next(
                button
                for button in app.button
                if "查看结果" in button.label or "View results" in button.label
            ).click().run()
            picker = next(
                selectbox for selectbox in app.selectbox if selectbox.key == "archive_pick"
            )
            picker.select(str(archive_path)).run()
            next(button for button in app.button if button.label in {"查看", "Load"}).click().run()
            if app.exception:
                raise AssertionError("loading the result archive raised an AppTest exception")

            result = app.session_state["debate_result"]
            if result["status"] != "completed" or result["success"] is not True:
                raise AssertionError("completed result status was not preserved")
            if result["summary"] != {
                "rounds": 2,
                "total_messages": 2,
                "consensus_level": 0.72,
                "consensus_measured": True,
                "stage": "concluded",
                "topic": "W09 result rendering fixture",
            }:
                raise AssertionError("result summary metrics did not match the archive")
            rendered_text = "\n".join(
                element.value
                for collection in (
                    app.success,
                    app.subheader,
                    app.markdown,
                    app.metric,
                    app.caption,
                )
                for element in collection
            )
            for marker in (
                "W09 conclusion rendering marker",
                "W09 transcript rendering marker",
                "Synthetic format-checked source",
                "https://example.invalid/w09-source",
            ):
                if marker not in rendered_text:
                    raise AssertionError(f"result page omitted {marker!r}")
            if not any("72%" in metric.value for metric in app.metric):
                raise AssertionError("measured round-overlap metric was not rendered")
            if not any("2" == metric.value for metric in app.metric):
                raise AssertionError("round/message metrics were not rendered")
            print(
                "PASS: completed status, conclusion, summary metrics, transcript, and source render"
            )
            return 0
        finally:
            if previous_outputs is None:
                os.environ.pop("AGENTS_DEBATE_OUTPUTS_DIR", None)
            else:
                os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = previous_outputs
            if previous_dotenv is None:
                os.environ.pop("PYTHON_DOTENV_DISABLED", None)
            else:
                os.environ["PYTHON_DOTENV_DISABLED"] = previous_dotenv


if __name__ == "__main__":
    raise SystemExit(main())
