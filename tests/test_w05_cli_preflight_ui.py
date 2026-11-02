"""W05 GUI contract for a failing Claude CLI preflight in both languages."""

import pytest
from streamlit.testing.v1 import AppTest


def _assert_unavailable_cli_shows_localized_action_and_disables_start(language):
    source = f"""
from gui import app as gui

class UnavailableCLI:
    DEFAULT_DISALLOWED_TOOLS = ["Bash", "Write"]
    def is_available(self):
        return False

gui.ClaudeCodeProvider = UnavailableCLI
gui.initialize_session_state()
gui.st.session_state.language = {language!r}
gui.page_configure()
"""
    app = AppTest.from_string(source, default_timeout=20).run()

    assert not app.exception
    start = next(
        button for button in app.button if "Start" in button.label or "开始辩论" in button.label
    )
    assert start.disabled
    preflight = next(error.value for error in app.error if "CLI" in error.value)
    if language == "English":
        assert "not available" in preflight
        assert "installed and logged in" in preflight
    else:
        assert "不可用" in preflight
        assert "安装并登录" in preflight


@pytest.mark.parametrize("language", ["English", "中文"])
def test_cli_preflight_translations(language):
    _assert_unavailable_cli_shows_localized_action_and_disables_start(language)
