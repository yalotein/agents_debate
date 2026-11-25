"""Tests for ruling F57 / NEW-242: agents_memory is required; serve, runner and doctor fail cleanly.

Verifies that:
1. ``agents-debate serve`` (and ``serve --with-runner``) fails with one clear, localized,
   actionable error line (no traceback) and non-zero exit when agents_memory or AD_DSN is down.
2. ``agents-debate runner`` fails with one clear, localized, actionable error line (no traceback)
   and non-zero exit when AD_RUNNER_DSN is unset, unreachable, missing schema agents_debate, or
   names a role that may not use it (I-059: the check asks for the privilege, not the name).
3. ``agents-debate doctor`` fails with clear, localized, actionable output (no traceback) and
   exit 4 when the API or agents_memory at AD_PLATFORM_URL is unreachable.
4. ``README.md`` and ``README_zh.md`` list agents_memory as a required prerequisite with the
   install/start order (no "optional" wording).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import uvicorn

from agents_debate.faces import cli, http
from agents_debate.faces.http import create_app
from agents_debate.identity import Platform
from agents_debate.runner import store as runner_store
from tests.test_error_envelope import closed_port

ROOT = Path(__file__).resolve().parents[1]


def _run_cli(*words: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    base = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("AD_", "AGENTS_DEBATE_", "AGENTS_MEMORY_"))
    }
    return subprocess.run(
        [sys.executable, "-m", "agents_debate", *words],
        capture_output=True,
        text=True,
        timeout=30,
        stdin=subprocess.DEVNULL,
        env={**base, **(env or {})},
    )


class _HealthyPlatform:
    """Minimal local HTTP stub returning 200 on GET /health."""

    def __init__(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: Any) -> None:
                pass

            def do_GET(self) -> None:
                body = b'{"status":"ok"}'
                self.send_response(200 if self.path == "/health" else 404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def __enter__(self) -> _HealthyPlatform:
        return self

    def __exit__(self, *_exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()


# -- serve -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("en", ("agents_memory", "AD_PLATFORM_URL")),
        ("zh", ("agents_memory", "AD_PLATFORM_URL")),
    ],
)
def test_serve_fails_with_one_clear_line_when_agents_memory_is_unreachable(lang, expected):
    dead = f"http://127.0.0.1:{closed_port()}"
    res = _run_cli("--lang", lang, "serve", env={"AD_PLATFORM_URL": dead})
    assert res.returncode == 4
    lines = [line for line in res.stderr.splitlines() if line.strip()]
    assert len(lines) == 1, res.stderr
    assert "Traceback" not in res.stderr
    for token in expected:
        assert token in lines[0]


def test_serve_fails_cleanly_on_invalid_platform_url_and_unreachable_store():
    bad = _run_cli("--lang", "en", "serve", env={"AD_PLATFORM_URL": "ftp://invalid"})
    assert bad.returncode == 2
    assert len(bad.stderr.strip().splitlines()) == 1 and "AD_PLATFORM_URL" in bad.stderr
    assert "Traceback" not in bad.stderr

    with _HealthyPlatform() as am:
        no_dsn = _run_cli("--lang", "en", "serve", env={"AD_PLATFORM_URL": am.url})
        assert no_dsn.returncode == 2
        assert len(no_dsn.stderr.strip().splitlines()) == 1 and "AD_DSN" in no_dsn.stderr
        assert "Traceback" not in no_dsn.stderr

        dead_pg = f"postgresql://ad_app:throwaway@127.0.0.1:{closed_port()}/agents_memory"
        down_db = _run_cli(
            "--lang", "zh", "serve", env={"AD_PLATFORM_URL": am.url, "AD_DSN": dead_pg}
        )
        assert down_db.returncode == 4
        assert len(down_db.stderr.strip().splitlines()) == 1 and "AD_DSN" in down_db.stderr
        assert "Traceback" not in down_db.stderr


def test_serve_with_runner_fails_before_spawning_runner_when_agents_memory_is_down(
    monkeypatch, capsys
):
    spawned = []
    monkeypatch.setattr(cli.subprocess, "Popen", lambda *a, **k: spawned.append((a, k)))
    monkeypatch.setenv("AD_PLATFORM_URL", f"http://127.0.0.1:{closed_port()}")
    with pytest.raises(SystemExit) as caught:
        cli.main(["--lang", "en", "serve", "--with-runner"])
    assert caught.value.code == 4
    assert spawned == []
    err = capsys.readouterr().err
    assert len(err.strip().splitlines()) == 1 and "agents_memory" in err and "Traceback" not in err


# -- runner ------------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_runner_fails_with_one_clear_line_when_store_is_unreachable(lang):
    dead_pg = f"postgresql://ad_runner:throwaway@127.0.0.1:{closed_port()}/agents_memory"
    res = _run_cli("--lang", lang, "runner", env={"AD_RUNNER_DSN": dead_pg})
    assert res.returncode == 4
    lines = [line for line in res.stderr.splitlines() if line.strip()]
    assert len(lines) == 1, res.stderr
    assert "AD_RUNNER_DSN" in lines[0] and "agents_memory" in lines[0]
    assert "Traceback" not in res.stderr


def test_runner_fails_cleanly_when_schema_missing(monkeypatch, capsys):
    from agents_debate import runner

    monkeypatch.setenv("AD_RUNNER_DSN", "postgresql://ad_runner:throwaway@127.0.0.1:5432/am")
    monkeypatch.setenv("AGENTS_DEBATE_LANG", "en")
    monkeypatch.setattr(runner_store, "preflight", lambda: "schema_missing")
    code = runner.main([])
    assert code == 4
    err = capsys.readouterr().err
    assert len(err.strip().splitlines()) == 1
    assert "provision" in err and "migrate" in err and "Traceback" not in err


def test_the_store_check_asks_for_the_privilege_to_use_the_schema(monkeypatch):
    """I-059: the runner's store check reads what its role may do with schema agents_debate, never the
    schema's name, which stays visible to a role that may not use the schema."""
    asked: list[str] = []

    class Store:
        def __init__(self, answer: tuple) -> None:
            self.answer = answer

        def __enter__(self) -> "Store":
            return self

        def __exit__(self, *_exc: object) -> None:
            return None

        def execute(self, sql: str, *_params: object):
            asked.append(sql)
            return SimpleNamespace(fetchone=lambda: self.answer)

    monkeypatch.setenv("AD_RUNNER_DSN", "postgresql://ad_runner:throwaway@127.0.0.1:5432/am")
    answers = (((True,), None), ((False,), "schema_denied"), ((None,), "schema_missing"))
    for answer, problem in answers:
        monkeypatch.setattr(runner_store, "connect", lambda answer=answer: Store(answer))
        assert runner_store.preflight() == problem
    assert len(asked) == len(answers) and all("has_schema_privilege" in sql for sql in asked), asked


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_runner_names_a_role_that_cannot_use_the_schema_in_one_line(monkeypatch, capsys, lang):
    from agents_debate import runner

    monkeypatch.setenv("AD_RUNNER_DSN", "postgresql://ad_runner:throwaway@127.0.0.1:5432/am")
    monkeypatch.setenv("AGENTS_DEBATE_LANG", lang)
    monkeypatch.setattr(runner_store, "preflight", lambda: "schema_denied")
    code = runner.main([])
    assert code == 4
    err = capsys.readouterr().err
    lines = [line for line in err.splitlines() if line.strip()]
    assert len(lines) == 1 and "Traceback" not in err, err
    assert "AD_RUNNER_DSN" in lines[0] and "agents_debate" in lines[0], lines[0]


# -- doctor ------------------------------------------------------------------------------------


def test_doctor_fails_cleanly_when_debate_api_or_agents_memory_is_unreachable():
    """Regression guard, not a statement of row J.2: it holds at a136134 too. What it guards is the CLI's one line for an unreachable service, and the API's 503
    IDENTITY_UNAVAILABLE whose hint already named AD_PLATFORM_URL and agents_memory there."""
    # Case 1: debate API itself is unreachable.
    dead_api = f"http://127.0.0.1:{closed_port()}"
    res = _run_cli("--lang", "en", "--url", dead_api, "doctor")
    assert res.returncode == 4
    assert len(res.stderr.strip().splitlines()) == 1 and "Traceback" not in res.stderr

    # Case 2: real AD API running, but agents_memory at AD_PLATFORM_URL is unreachable.
    dead_am = f"http://127.0.0.1:{closed_port()}"
    port = closed_port()
    app = create_app(Platform(dead_am), web=None)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        while not server.started:
            thread.join(0.05)
        url = f"http://127.0.0.1:{port}"
        for lang in ("en", "zh"):
            done = _run_cli(
                "--lang",
                lang,
                "--url",
                url,
                "doctor",
                env={"AGENTS_MEMORY_API_KEY": "sk_am_throwaway"},
            )
            assert done.returncode == 4
            assert "AD_PLATFORM_URL" in done.stderr and "agents_memory" in done.stderr
            assert "Traceback" not in done.stderr
    finally:
        server.should_exit = True
        thread.join(10)


def test_doctor_localizes_failed_check_causes_in_both_languages(capsys):
    report = {
        "ok": False,
        "version": "0.1.0",
        "user_id": "u-1",
        "checks": [
            {"name": "identity", "ok": False, "cause": "identity_unavailable"},
            {"name": "database", "ok": False, "cause": "store_unavailable"},
            {"name": "memory", "ok": False, "cause": "memory_unavailable"},
        ],
    }

    class StubHandler(BaseHTTPRequestHandler):
        def log_message(self, *_args: Any) -> None:
            pass

        def do_GET(self) -> None:
            body = json.dumps(report).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        for lang, expected in (
            ("en", ("AD_PLATFORM_URL", "AD_DSN")),
            ("zh", ("无法连接 AD_PLATFORM_URL 上的 agents_memory", "无法连接 AD_DSN 上的辩论存储")),
        ):
            with pytest.raises(SystemExit) as caught:
                cli.main(["--lang", lang, "--url", url, "doctor"])
            assert caught.value.code == 4
            out = capsys.readouterr()
            assert "Traceback" not in out.err
            assert "identity_unavailable" not in out.out  # translated, never raw code
            for snippet in expected:
                assert snippet in out.out
    finally:
        srv.shutdown()
        srv.server_close()


def test_preflight_helper_returns_zero_when_platform_and_store_are_ready(monkeypatch):
    from agents_debate.service.doctor import Check

    with _HealthyPlatform() as am:
        monkeypatch.setenv("AD_PLATFORM_URL", am.url)
        monkeypatch.setenv("AD_DSN", "postgresql://ad_app:x@127.0.0.1:5432/am")
        monkeypatch.setattr(
            http,
            "store_checks",
            lambda: [
                Check(name="database", ok=True),
                Check(name="schema", ok=True),
                Check(name="rls", ok=True),
            ],
        )
        assert http.preflight("en") == 0


# -- README / README_zh (NEW-242) --------------------------------------------------------------


def test_both_readmes_list_agents_memory_as_required_with_start_order():
    en = (ROOT / "README.md").read_text(encoding="utf-8")
    zh = (ROOT / "README_zh.md").read_text(encoding="utf-8")

    assert "agents_memory" in en and "required — install and start first" in en
    assert "agents-debate provision" in en and "agents-debate migrate" in en
    assert "agents-debate doctor" in en
    assert "Optional: cross-debate memory" not in en

    assert "agents_memory" in zh and "必需，请先安装并启动" in zh
    assert "agents-debate provision" in zh and "agents-debate migrate" in zh
    assert "agents-debate doctor" in zh
    assert "可选：跨场记忆" not in zh
