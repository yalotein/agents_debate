"""Reopen completed, aborted, and error archives through Streamlit AppTest."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest


def main() -> int:
    root = Path(__file__).resolve().parents[3]
    fixture_root = root / "tests" / "acceptance" / "fixtures"
    gui_path = root / "gui" / "app.py"
    previous_outputs = os.environ.get("AGENTS_DEBATE_OUTPUTS_DIR")
    previous_dotenv = os.environ.get("PYTHON_DOTENV_DISABLED")

    with tempfile.TemporaryDirectory(prefix="agents-debate-w10-apptest-") as directory:
        outputs = Path(directory) / "outputs"
        outputs.mkdir()
        fixture_paths = {}
        for status in ("completed", "aborted", "error"):
            name = f"debate_w10_{status}.json"
            target = outputs / name
            shutil.copy2(fixture_root / name, target)
            fixture_paths[status] = str(target)

        os.environ["PYTHON_DOTENV_DISABLED"] = "1"
        os.environ["AGENTS_DEBATE_OUTPUTS_DIR"] = str(outputs)
        try:
            app = AppTest.from_file(str(gui_path), default_timeout=20).run()
            result_button = next(
                button
                for button in app.button
                if "查看结果" in button.label or "View results" in button.label
            )
            result_button.click().run()
            if app.exception:
                raise AssertionError("Results route raised an AppTest exception")

            picker = next(
                selectbox for selectbox in app.selectbox if selectbox.key == "archive_pick"
            )
            rendered_options = "\n".join(picker.options)
            for text in ("W10 completed fixture", "W10 aborted fixture", "W10 error fixture"):
                if text not in rendered_options:
                    raise AssertionError(f"archive picker omitted {text!r}")

            for status, status_key, content_marker in (
                ("completed", "success_banner", "Completed transcript marker"),
                (
                    "aborted",
                    "archive_aborted_status",
                    "Aborted partial transcript marker",
                ),
                ("error", "archive_error_status", "Error partial transcript marker"),
            ):
                picker = next(
                    selectbox for selectbox in app.selectbox if selectbox.key == "archive_pick"
                )
                picker.select(fixture_paths[status]).run()
                next(
                    button for button in app.button if button.label in {"查看", "Load"}
                ).click().run()
                if app.exception:
                    raise AssertionError(f"loading {status} archive raised an AppTest exception")
                localized_status = app.session_state.get("language", "中文")
                from gui.app import get_text

                expected_status = get_text(localized_status, status_key)
                visible_statuses = [
                    element.value
                    for collection in (app.success, app.warning, app.error)
                    for element in collection
                ]
                expected_status = (
                    expected_status.replace("✅ ", "").replace("⚠️ ", "").replace("❌ ", "")
                )
                if not any(expected_status in value for value in visible_statuses):
                    raise AssertionError(
                        f"{status} archive status was not rendered: "
                        f"expected={expected_status!r}, visible={visible_statuses!r}, "
                        f"selected={app.session_state['debate_result'].get('status')!r}"
                    )
                visible_content = "\n".join(
                    element.value for element in (*app.markdown, *app.text, *app.subheader)
                )
                if content_marker not in visible_content:
                    raise AssertionError(f"{status} archive transcript was not rendered")
                if not app.session_state["debate_result"].get("archived"):
                    raise AssertionError(f"{status} archive was not selected as an archive")

            print("PASS: completed, aborted, and error archives load with status and transcript")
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
