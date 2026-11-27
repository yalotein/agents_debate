"""No credential reaches what a process logs (R3 lenses:ADSEC-4; design 12, section 6).

A failed speech warns with its fixed cause alone: the CLI's own quoted words come with
DEBATE_DEBUG=1, at DEBUG. One filter, installed where each process starts, replaces what is
shaped like a credential in every record a handler takes. Every value here is a throwaway
marker made at run time; no real credential is read.
"""

import copy
import json
import logging
import logging.config
import sys
from types import SimpleNamespace

import pytest
import uvicorn

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.state import create_initial_state
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.utils.diagnostics import (
    HIDDEN,
    NoCredentials,
    hide,
    keep_credentials_out_of_logs,
    log_failure,
)

SESSION = "ams_" + "S" * 40  # AM's session token
KEY = "sk_am_" + "K" * 40  # an AM key
SEAT = "sk_ad_seat_" + "T" * 40  # a seat token
PASSWORD = "runner-" + "P" * 16  # a store role's password
DSN = "postgresql://ad_runner:" + PASSWORD + "@127.0.0.1:5432/ad"
MARKERS = (SESSION, KEY, SEAT, PASSWORD)


@pytest.fixture
def filters_as_they_were():
    """What a process start adds to the handlers of this test process is taken off afterwards."""
    handlers = [*logging.getLogger().handlers, logging.lastResort]
    before = [(handler, list(handler.filters)) for handler in handlers]
    yield
    for handler, filters in before:
        handler.filters[:] = filters


def leak(logger_name: str) -> None:
    """A record as unguarded code might write one: a bearer header, a key, a token, a DSN."""
    logging.getLogger(logger_name).warning(
        "call with %s as %s, token %s, at %s", f"Bearer {SESSION}", KEY, SEAT, DSN
    )


HIDDEN_DSN = "postgresql://ad_runner:" + HIDDEN + "@127.0.0.1:5432/ad"
KEPT = "POST http://127.0.0.1:8010/ad/v1 with the caller's bearer"


@pytest.mark.parametrize(
    ("written", "printed"),
    [
        (f"session {SESSION} for u", f"session {HIDDEN} for u"),
        (f"key {KEY}", f"key {HIDDEN}"),
        (f"Authorization: Bearer {SEAT}", f"Authorization: {HIDDEN}"),
        ("Authorization: Bearer " + "q" * 24, f"Authorization: {HIDDEN}"),  # no known shape
        (DSN, HIDDEN_DSN),
        ("sk_am_abcd and sk_ad_seat_...", "sk_am_abcd and sk_ad_seat_..."),  # display prefix
        (KEPT, KEPT),  # an address, and the word bearer with no value
        ("teams_scores and x-ams_scores", "teams_scores and x-ams_scores"),
    ],
)  # fmt: skip
def test_what_a_credential_looks_like_is_replaced_and_nothing_else_is(written, printed):
    assert hide(written) == printed


def test_the_filter_rewrites_the_message_the_string_arguments_and_the_traceback():
    def record(message, args, error=None):
        if error is not None:
            try:
                raise RuntimeError(error)
            except RuntimeError:
                return logging.LogRecord(
                    "t", logging.WARNING, __file__, 1, message, args, sys.exc_info()
                )
        return logging.LogRecord("t", logging.WARNING, __file__, 1, message, args, None)

    line = record("token %s; %s", (SEAT, DSN))
    assert NoCredentials().filter(line) is True
    assert line.getMessage() == f"token {HIDDEN}; {HIDDEN_DSN}"
    assert line.args == (HIDDEN, HIDDEN_DSN)  # in place: uvicorn's access formatter unpacks them

    named = logging.Logger("t").makeRecord(  # a mapping of arguments, as Logger._log keeps it
        "t", logging.WARNING, __file__, 1, "session %(session)s", ({"session": SESSION},), None
    )
    NoCredentials().filter(named)
    assert named.getMessage() == f"session {HIDDEN}"

    broken = record("key %s and %d", (KEY,))  # arguments that fit no format: the key still goes
    assert NoCredentials().filter(broken) is True
    assert broken.args == (HIDDEN,) and KEY not in broken.msg

    raised = record("store unreachable", None, f"could not connect to {DSN}")
    NoCredentials().filter(raised)
    printed = logging.Formatter("%(message)s").format(raised)
    assert "could not connect to postgresql://ad_runner:" + HIDDEN + "@" in printed
    assert PASSWORD not in printed


def test_a_failed_speech_warns_with_its_fixed_cause_and_keeps_the_cli_s_words_for_debug(
    caplog, monkeypatch
):
    monkeypatch.delenv("DEBATE_DEBUG", raising=False)
    logger = logging.getLogger("agents_debate.test_no_secret_leaks")
    cause = f'Claude Code CLI exited with status 1; it said "no seat {SEAT} opens this; CLI_WORDS"'
    with caplog.at_level(logging.DEBUG, logger=logger.name):
        try:
            raise RuntimeError("provider speech failed")
        except RuntimeError:
            log_failure(logger, "Provider speech failed", cause)
    warning = next(r.getMessage() for r in caplog.records if r.levelno == logging.WARNING)
    assert warning.startswith(
        "Provider speech failed; cause: Claude Code CLI exited with status 1; RuntimeError at "
    )
    assert "CLI_WORDS" not in caplog.text and SEAT not in caplog.text

    monkeypatch.setenv("DEBATE_DEBUG", "1")  # the words come, at DEBUG only
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=logger.name):
        log_failure(logger, "Provider speech failed", cause)
    said = [r for r in caplog.records if "CLI_WORDS" in r.getMessage()]
    assert [r.levelno for r in said] == [logging.DEBUG]
    assert said[0].getMessage() == f"Provider speech failed; it said {cause.split('; it said ')[1]}"


def test_a_cli_error_envelope_reaches_the_log_as_its_fixed_cause_alone(caplog, monkeypatch):
    monkeypatch.delenv("DEBATE_DEBUG", raising=False)
    events = [
        {"type": "system", "subtype": "init", "session_id": "s"},
        {
            "type": "result",
            "subtype": "success",
            "is_error": True,
            "result": f"seat {SEAT} is not known. CLI_WORDS",
        },
    ]
    provider = ClaudeCodeProvider(claude_path="claude")
    monkeypatch.setattr(
        provider,
        "_run_cli_with_retry",
        lambda *_a: ("\n".join(json.dumps(event) for event in events), None),
    )
    agent = ProviderAgent(name="A", persona="p", provider=provider)
    state = create_initial_state(
        "a failing CLI", agents=[{"name": "A", "stance": "neutral"}], config={}
    )

    with caplog.at_level(logging.DEBUG, logger="agents_debate"):
        with pytest.raises(RuntimeError, match="provider speech failed"):
            agent.generate_response(state)

    assert SEAT not in caplog.text and "CLI_WORDS" not in caplog.text
    assert (
        "Provider speech failed; cause: Claude Code CLI reported an error (success)" in caplog.text
    )


def test_the_runner_s_handler_takes_no_credential(caplog, monkeypatch, filters_as_they_were):
    from agents_debate import runner
    from agents_debate.runner import store

    monkeypatch.setenv("AD_RUNNER_DSN", DSN)
    monkeypatch.setattr(store, "preflight", lambda: None)
    monkeypatch.setattr(
        runner, "run", lambda kinds, shutdown: leak("agents_debate.runner.drive") or 0
    )
    with caplog.at_level(logging.INFO):
        assert runner.main(["--kinds", "claude_code"]) == 0

    assert not any(marker in caplog.text for marker in MARKERS)
    assert caplog.text.count(HIDDEN) == 4  # every marker had its place in the record


def test_the_bridge_process_takes_no_credential(caplog, monkeypatch, filters_as_they_were):
    from agents_debate import bridges

    monkeypatch.setenv("AGENTS_MEMORY_API_KEY", KEY)
    monkeypatch.setattr(bridges, "settings_from", lambda env, lang: object())
    monkeypatch.setattr("agents_debate.faces.cli.Client", lambda url, key, lang: None)
    monkeypatch.setattr(
        bridges, "_start", lambda ns, client, workspace, lang: ({"debate_id": "d1"}, 0)
    )
    monkeypatch.setattr("agents_debate.bridges.feishu.Feishu", lambda settings: None)
    monkeypatch.setattr(
        "agents_debate.bridges.relay.Relay",
        lambda *a, **k: SimpleNamespace(follow=lambda after: leak("agents_debate.bridges.relay") or 0),
    )  # fmt: skip
    listening = SimpleNamespace(server_address=("", 8020), shutdown=lambda: None)
    monkeypatch.setattr(bridges, "serve_inbound", lambda *a: listening)

    with caplog.at_level(logging.INFO):
        assert bridges.main(["feishu", "--debate", "d1"]) == 0

    assert not any(marker in caplog.text for marker in MARKERS)
    assert caplog.text.count(HIDDEN) == 4


def test_the_service_s_own_and_uvicorn_s_handlers_take_no_credential(
    caplog, monkeypatch, capsys, filters_as_they_were
):
    from agents_debate.faces import http

    def run(app, **options):  # what uvicorn does with the configuration before it serves
        uvicorn.Config(
            app, log_level=options["log_level"], log_config=options["log_config"]
        ).configure_logging()
        leak("uvicorn.error")
        # uvicorn's access line: the formatter unpacks these arguments itself
        logging.getLogger("uvicorn.access").info(
            '%s - "%s %s HTTP/%s" %d',
            "127.0.0.1:5000",
            "GET",
            f"/ad/v1/w/ws?token={SEAT}",
            "1.1",
            200,
        )
        leak("agents_debate.faces.http")  # the app's own record: the root logger's handler
        return None

    monkeypatch.setattr(uvicorn, "run", run)
    try:
        with caplog.at_level(logging.INFO):
            assert http.serve("127.0.0.1", 0, checked=True) == 0
        printed = capsys.readouterr()
    finally:
        logging.config.dictConfig(copy.deepcopy(uvicorn.config.LOGGING_CONFIG))  # as it was

    text = printed.out + printed.err
    assert not any(marker in text for marker in MARKERS)
    assert text.count(HIDDEN) == 5  # uvicorn.error's four, and the access line's path
    assert f'"GET /ad/v1/w/ws?token={HIDDEN} HTTP/1.1" 200 OK' in printed.out
    own = [r for r in caplog.records if r.name == "agents_debate.faces.http"]
    assert len(own) == 1 and own[0].getMessage().count(HIDDEN) == 4


def test_installing_twice_adds_the_filter_once_and_reaches_a_record_no_handler_takes(
    filters_as_they_were,
):
    keep_credentials_out_of_logs()
    keep_credentials_out_of_logs()
    root = logging.getLogger()
    assert sum(isinstance(one, NoCredentials) for one in root.handlers[0].filters) == 1
    unhandled = logging.LogRecord("t", logging.WARNING, __file__, 1, "token %s", (SEAT,), None)
    assert logging.lastResort.filter(unhandled)  # the last-resort handler's filter
    assert unhandled.getMessage() == f"token {HIDDEN}"


def test_the_live_sweep_takes_as_markers_every_credential_the_scripted_debate_used(monkeypatch):
    """R3 fixes:ADFIX-3-4: design 12 section 6 promises a search of one scripted debate's stores
    and logs by this file, which holds unit cases alone. The search is
    tests/integration/test_no_secret_leaks_live.py (gate tier 2); its markers are made here with
    throwaway values: two sessions, a seat token, and each store connection string with the role
    password inside it, as its DSN spells it and as the role uses it. A value too short to be a
    marker (a weak role password would be one) is left out."""
    from tests.integration.test_no_secret_leaks_live import holding, markers_of

    for name in ("AD_DSN", "AD_RUNNER_DSN", "AD_MIGRATE_DSN"):
        monkeypatch.delenv(name, raising=False)
    app_dsn = "postgresql://ad_app:" + "p%40" + "w" * 20 + "@127.0.0.1:5432/qa"
    runner_dsn = (
        "postgresql://ad_runner:short@127.0.0.1:5432/qa"  # a password too short to be a marker
    )
    monkeypatch.setenv("AD_DSN", app_dsn)
    monkeypatch.setenv("AD_RUNNER_DSN", runner_dsn)
    mine, theirs, seat = SESSION, "ams_" + "T" * 40, SEAT

    markers = markers_of(mine, theirs, seat)

    assert markers == {mine, theirs, seat, app_dsn, "p@" + "w" * 20, runner_dsn}
    assert holding(['{"actor_id": "user:x", "token": "' + seat + '"}'], markers)
    assert not holding(
        ['{"actor_kind": "user", "user_id": "usr_b"}', "POST /ad/v1/me 200"], markers
    )
