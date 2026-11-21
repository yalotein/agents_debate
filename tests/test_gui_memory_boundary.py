"""M14 per-user GUI memory scope and disclosure boundaries."""

import pytest
from streamlit.testing.v1 import AppTest

from gui.auth_identity import memory_user_id_from_headers
from agents_debate.core.config import DebateConfig
from gui.auth_identity import bind_authenticated_memory_scope


def test_proxy_subject_maps_to_stable_non_pii_user_scope():
    headers = {"X-Authenticated-Subject": "immutable-subject-123"}
    first = memory_user_id_from_headers(
        headers, header_name="X-Authenticated-Subject", secret="s" * 32
    )
    second = memory_user_id_from_headers(
        {"x-authenticated-subject": "immutable-subject-123"},
        header_name="X-Authenticated-Subject",
        secret="s" * 32,
    )

    assert first == second
    assert first.startswith("web_")
    assert "immutable-subject-123" not in first


def test_proxy_subjects_are_isolated_and_invalid_identity_fails_closed():
    secret = "s" * 32
    alice = memory_user_id_from_headers(
        {"X-Authenticated-Subject": "alice"},
        header_name="X-Authenticated-Subject",
        secret=secret,
    )
    bob = memory_user_id_from_headers(
        {"X-Authenticated-Subject": "bob"},
        header_name="X-Authenticated-Subject",
        secret=secret,
    )

    assert alice and bob and alice != bob
    assert (
        memory_user_id_from_headers({}, header_name="X-Authenticated-Subject", secret=secret)
        is None
    )
    assert (
        memory_user_id_from_headers(
            {"X-Authenticated-Subject": "alice,bob"},
            header_name="X-Authenticated-Subject",
            secret=secret,
        )
        is None
    )
    assert (
        memory_user_id_from_headers(
            {"X-Authenticated-Subject": "alice"},
            header_name="X-Authenticated-Subject",
            secret="short",
        )
        is None
    )


def test_gui_memory_scope_uses_authenticated_subject_and_disables_shared_index(monkeypatch):
    config = DebateConfig(topic="scope", memory={"enabled": True, "dsn": "postgresql://db"})
    headers = {"X-Authenticated-Subject": "user-one-opaque-id"}

    assert bind_authenticated_memory_scope(
        config,
        headers,
        trusted_header="X-Authenticated-Subject",
        identity_secret="i" * 32,
        memory_dsn_configured=False,
    )
    first_scope = config.memory.user
    assert first_scope.startswith("web_")
    assert config.memory.tenant == first_scope  # agents_memory refuses tenant != user
    assert config.memory.semantic_index_enabled is False

    other = DebateConfig(topic="scope", memory={"enabled": True, "dsn": "postgresql://db"})
    assert bind_authenticated_memory_scope(
        other,
        {"X-Authenticated-Subject": "user-two-opaque-id"},
        trusted_header="X-Authenticated-Subject",
        identity_secret="i" * 32,
        memory_dsn_configured=False,
    )
    assert other.memory.user != first_scope


def test_gui_memory_scope_fails_closed_without_trusted_identity(monkeypatch):
    config = DebateConfig(topic="scope", memory={"enabled": True, "dsn": "postgresql://db"})

    assert not bind_authenticated_memory_scope(
        config,
        {},
        trusted_header="X-Authenticated-Subject",
        identity_secret="i" * 32,
        memory_dsn_configured=False,
    )
    assert config.memory.user is None


def test_gui_memory_scope_does_not_require_identity_when_no_backend_is_configured():
    config = DebateConfig(topic="scope", memory={"enabled": True})

    assert bind_authenticated_memory_scope(
        config,
        {},
        trusted_header="X-Authenticated-Subject",
        identity_secret="",
        memory_dsn_configured=False,
    )


def test_gui_memory_scope_is_single_user_without_proxy_settings():
    config = DebateConfig(
        topic="scope",
        memory={"enabled": True, "dsn": "postgresql://db", "tenant": "acct-1", "user": "acct-1"},
    )

    assert bind_authenticated_memory_scope(
        config,
        {},
        trusted_header="",
        identity_secret="",
        memory_dsn_configured=True,
    )
    assert config.memory.tenant == config.memory.user == "acct-1"
    assert config.memory.semantic_index_enabled is False


@pytest.mark.parametrize("language", ["English", "中文"])
def test_configure_page_discloses_semantic_index_scope_without_echoing_dsn(monkeypatch, language):
    sentinel_dsn = "postgresql://private-user:private-password@example.invalid/db"
    monkeypatch.setenv("AGENTS_MEMORY_DSN", sentinel_dsn)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    source = f"""
from gui import app as gui
gui.initialize_session_state()
gui.st.session_state.language = {language!r}
gui.page_configure()
"""

    app = AppTest.from_string(source, default_timeout=20).run()

    assert not app.exception
    warning = next(item.value for item in app.warning if "agents_memory" in item.value)
    assert "example.invalid" not in warning
    assert "private-password" not in warning
    if language == "English":
        assert "scopes memory by the authenticated identity" in warning
        assert "disables the current tenant-only semantic index" in warning
        assert "will not start if identity is missing" in warning
        assert "single-user" in warning
    else:
        assert "按受信任登录代理提供的用户身份隔离记忆" in warning
        assert "关闭目前仅支持 tenant 范围的语义索引" in warning
        assert "身份缺失时不会启动带记忆的辩论" in warning
        assert "单用户模式" in warning
