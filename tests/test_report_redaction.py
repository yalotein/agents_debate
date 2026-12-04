"""What a failing test's report holds (I-098, NEW-721; ruling F104, option (a)): no credential.

A failing test's report names the arguments of the first frame of its traceback and of the last
by their ``repr``, and prints what the test and its fixtures wrote to stdout, stderr and the log.
A ``repr`` cannot reach a session, a key or a password that is itself a plain string in a frame
(``bearer=owner.token``, a bearer header handed on as a dict, a password in a body). The scrubber
on every report (``tests/report_redaction.py``, hooked from ``tests/conftest.py``) replaces each
credential's shape with a placeholder that names it: in the report's text, in its captured
sections and in the ids of the collected tests, and in the text of a warning, which pytest prints
whole in its warnings summary (a thread that died, a ``warnings.warn``) and which is no report.
Because it changes the report itself, what the terminal prints and what the junit or the log file
of a gate writes hold the cleaned text. A collection error's report and a value under a
credential's name are ``tests/test_report_redaction_reach.py``'s (I-108).

The probe is a small module this file writes under ``tests/``, so the suite's own conftest applies
to it, and the venv's pytest runs it in a subprocess as the gate runs the suite. Its folder starts
with a dot, so no collection recurses into it, and it is gone when the last test is over. Every
credential here and in it is made up: nothing is signed in to and no platform is reached.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from _pytest._code.code import ExceptionChainRepr, ExceptionInfo
from _pytest._io.saferepr import saferepr
from _pytest.reports import TestReport

from agents_debate.identity import AM_CREDENTIALS
from agents_debate.service.agents import SEAT_PREFIX
from agents_debate.utils import diagnostics
from tests import report_redaction

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "tests" / ".report_redaction_probe"
MODULE = "tests/.report_redaction_probe/test_probe.py"

#: Made up, each with the shape its maker gives it (``tests/report_redaction.py`` names where):
#: 43 URL-safe characters after a session's, a key's and a seat token's prefix; the tests'
#: password is ``throwaway-`` and 32 hexadecimal characters. Written in two pieces where the
#: secrets scanner would otherwise read a value assigned to such a name as one (scan_secrets.py).
SESSION = "ams_Q7xz9Kb3Vt-6wLm_2pRd8sYc5NfG1hJ4eZv0aTuHxW9"
KEY = "sk_am_F1kP0zR8jU-yB3n_7cWd2xHg6qSv5mLt4NaE9rXoTbCu"
SEAT = "sk_ad_seat_G4hT7wQ2mZ-xK9p_1bVn6cJs3dYe8fRa5gLt0uXoErNi"
PASSWORD = "throwaway-" + "0f1e2d3c4b5a69788796a5b4c3d2e1f0"
CREDENTIALS = (SESSION, KEY, SEAT, PASSWORD)

PROBE_SOURCE = '''\
"""Written by ``tests/test_report_redaction.py``, run there in a subprocess, removed after.

Every credential here is made up: nothing is signed in to and no platform is reached.
"""

import pytest

SESSION = "@SESSION@"
KEY = "@KEY@"
SEAT = "@SEAT@"
PASSWORD = "@PASSWORD@"


def call(method, path, *, bearer=None, headers=None, lang="en", body=None):
    """Where ``Platform.call`` stands when the platform refuses: the last frame of a traceback."""
    raise ConnectionError("the platform is away")


def test_a_session_a_bearer_header_and_a_password_in_the_frames():
    call("POST", "/workspaces.create", bearer=SESSION, lang="zh",
         headers={"Authorization": f"Bearer {KEY}", "Accept": "application/json"},
         body={"email": "ad-1@example.test", "password": PASSWORD})


def test_a_seat_token_compared_raw():
    assert SEAT == "nobody's", SEAT


def test_a_clean_failure():
    assert 1 + 1 == 3


def test_a_captured_stdout_line():
    print(f"signed in: the session is {SESSION}")
    assert False


def test_a_locals_line():
    headers = {"Authorization": f"Bearer {SESSION}"}
    assert headers == {}, headers


@pytest.mark.parametrize("token", [SESSION, "plain"])
def test_an_id(token):
    assert token == "plain"


@pytest.fixture
def a_printing_teardown():
    yield
    print(f"the teardown saw {SESSION}")


def test_a_failing_test_with_a_printing_teardown(a_printing_teardown):
    assert False


@pytest.mark.skip(reason="a probe's skip")
def test_a_skip():
    assert False


@pytest.mark.xfail(reason="a probe's xfail")
def test_an_xfail_that_fails():
    call("POST", "/keys.create", bearer=SESSION)


def test_a_cut_in_the_middle():
    """``headers`` shows past 240 characters, so pytest cuts it there; the cut falls inside the
    session and takes its prefix with it (_ellipsize, _pytest/_io/saferepr.py)."""
    wide = {"X-Note": "n" * 90, "Authorization": f"Bearer {SESSION}", "Y-Note": "y" * 80}
    call("GET", "/me", headers=wide)


def test_a_thread_that_dies_holding_a_session():
    """The test passes. Its thread dies with a session in its message, and a warning carries one
    too: neither is a report, and pytest prints both in the warnings summary."""
    import threading
    import warnings

    def refuse():
        raise RuntimeError(f"the platform refused {SESSION}")

    thread = threading.Thread(target=refuse, name="a-seat")
    thread.start()
    thread.join()  # dead before the next test's setup collects what the thread left
    warnings.warn(f"the session is {SESSION}")


def test_after_the_thread():
    assert True
'''


@pytest.fixture(scope="module")
def probe():
    """The probe under ``tests/``, for this module's tests; gone afterwards."""
    shutil.rmtree(PROBE, ignore_errors=True)  # a run that could not take it down
    PROBE.mkdir()
    source = PROBE_SOURCE
    for name, value in (("SESSION", SESSION), ("KEY", KEY), ("SEAT", SEAT), ("PASSWORD", PASSWORD)):
        source = source.replace(f"@{name}@", value)
    (PROBE / "test_probe.py").write_text(source, encoding="utf-8")
    yield PROBE
    shutil.rmtree(PROBE, ignore_errors=True)


def run_pytest(
    *options: str, out: Path | None = None, module: str = MODULE
) -> subprocess.CompletedProcess[str]:
    """The venv's pytest on ``module`` (the probe's, by default), from the checkout, quietly and
    writing no cache, as the gate runs the suite (``scripts/gate_local.sh``,
    ``scripts/gate_tier2.sh``). With ``out`` its terminal text goes to that file, as
    ``gate_tier2.sh`` writes ``pytest.out``."""
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *options, module]
    if out is None:
        return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
    with out.open("w", encoding="utf-8") as log:
        done = subprocess.run(
            command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, text=True, timeout=120
        )
    return subprocess.CompletedProcess(
        done.args, done.returncode, out.read_text(encoding="utf-8"), ""
    )


def pieces(value: str, size: int = 8) -> list[str]:
    return [value[start:start + size] for start in range(len(value) - size + 1)]  # fmt: skip


def assert_holds_no_credential(shown: str, credentials: tuple[str, ...] = CREDENTIALS) -> None:
    """No piece of eight characters of any credential the probe holds (``credentials``), so a
    shortened one and the last characters of one both fail here (as
    ``tests/service/test_person_in_reports.py`` reads a session)."""
    for value in credentials:
        leaked = [piece for piece in pieces(value) if piece in shown]
        assert not leaked, f"{shown}\n--- pieces of a credential are in it: {leaked[:4]}"


def test_the_terminal_and_the_log_file_of_a_gate_hold_no_credential(probe, tmp_path):
    log, junit = tmp_path / "pytest.out", tmp_path / "junit.xml"
    done = run_pytest("-rs", f"--junitxml={junit}", out=log)  # tier 2's flags
    shown = done.stdout + done.stderr
    assert done.returncode == 1, shown
    assert "8 failed" in shown and "1 skipped" in shown and "1 xfailed" in shown, shown
    assert_holds_no_credential(shown)

    # The frame is named with its other arguments: what a reader needs to see is still there.
    assert 'raise ConnectionError("the platform is away")' in shown, shown
    assert f"{MODULE}:" in shown and "ConnectionError: the platform is away" in shown, shown
    assert "bearer = '<session>'" in shown, shown
    assert "method = 'POST'" in shown and "lang = 'zh'" in shown, shown
    assert "'Authorization': 'Bearer <key>'" in shown, shown
    assert "'password': '<password>'" in shown
    assert "'<token>'" in shown, shown

    # The captured sections: the call's, and a passing teardown's, which the terminal prints
    # under a test that failed.
    assert "Captured stdout call" in shown and "signed in: the session is <session>" in shown
    assert "Captured stdout teardown" in shown and "the teardown saw <session>" in shown

    # What pytest's cut left of the session after its ellipsis, its prefix cut away.
    assert "<credential>" in shown, shown

    # The warnings summary, which is no report: a thread that died with a session in its message,
    # and a warning that carries one, print there with the whole traceback or text (WN-3).
    assert "warnings summary" in shown and "3 passed, 1 skipped" in shown, shown
    assert "PytestUnhandledThreadExceptionWarning: Exception in thread a-seat" in shown, shown
    assert "RuntimeError: the platform refused <session>" in shown, shown
    assert "UserWarning: the session is <session>" in shown, shown

    # The skip's reason still prints as pytest writes it (its longrepr stays a tuple).
    assert "SKIPPED [1]" in shown and "a probe's skip" in shown, shown
    assert "INTERNALERROR" not in shown, shown

    # The junit a gate would write.
    tree = ElementTree.parse(junit)
    written = " ".join(
        [element.text or "" for element in tree.iter("failure")]
        + [element.get("message") or "" for element in tree.iter("failure")]
        + [element.get("name") or "" for element in tree.iter("testcase")]
    )  # fmt: skip
    assert tree.getroot().find("testsuite").get("failures") == "8", written
    assert_holds_no_credential(written)
    assert "bearer = '<session>'" in written and "test_an_id[<session>]" in written, written


def test_the_ids_of_the_collected_tests_hold_no_session(probe):
    done = run_pytest("--collect-only")
    shown = done.stdout + done.stderr
    assert done.returncode == 0, shown
    ids = [line for line in done.stdout.splitlines() if line.startswith(f"{MODULE}::")]
    assert "13 tests collected" in shown, shown
    # The value of a string parameter is its id, the one way a session reaches an id without a
    # repr (the other is row M.2's, an ``ids`` callable).
    assert f"{MODULE}::test_an_id[<session>]" in ids, ids
    assert f"{MODULE}::test_an_id[plain]" in ids, ids
    assert_holds_no_credential(shown)


def test_what_showlocals_prints_of_a_bearer_header(probe):
    done = run_pytest("--showlocals")
    shown = done.stdout + done.stderr
    assert done.returncode == 1, shown
    assert_holds_no_credential(shown)
    assert "{'Authorization': 'Bearer <session>'}" in shown, shown


def test_the_failure_of_an_xfail(probe):
    """An xfail's failure is a failing test's report before the skipping plugin marks it: the
    wrapper is the innermost, so it is scrubbed first (no step of the gate asks for xfail)."""
    done = run_pytest("--xfail-tb")
    shown = done.stdout + done.stderr
    assert done.returncode == 1, shown
    assert "XFAILURES" in shown, shown
    assert_holds_no_credential(shown)
    assert "bearer = '<session>'" in shown, shown


def test_each_shape_takes_the_name_of_what_it_was():
    scrub = report_redaction.scrub
    assert scrub(f"bearer = '{SESSION}'") == "bearer = '<session>'"
    assert scrub(f"platform.call('GET', '/me', bearer='{KEY}')") == (
        "platform.call('GET', '/me', bearer='<key>')"
    )
    assert scrub(f"platform.principal('{SEAT}')") == "platform.principal('<token>')"
    # A bearer header's value takes the name of what it carries; one of no listed shape is a key,
    # as the web app shows the header (web/src/pages/ConnectHelp.vue).
    assert scrub(f"{{'Authorization': 'Bearer {SESSION}'}}") == (
        "{'Authorization': 'Bearer <session>'}"
    )
    assert scrub("Authorization: Bearer ZmFrZS1hLXNlbGVjdG9y") == "Authorization: Bearer <key>"
    assert scrub(f"body = {{'email': 'ad-1@example.test', 'password': '{PASSWORD}'}}") == (
        "body = {'email': 'ad-1@example.test', 'password': '<password>'}"
    )
    assert scrub(PASSWORD + "-new") == "<password>-new"  # tests/web/test_shell_live.py
    assert scrub("postgresql://ad_app:secretpw@127.0.0.1:55653/agents_debate_qa") == (
        "postgresql://ad_app:<password>@127.0.0.1:55653/agents_debate_qa"
    )


def test_ordinary_text_stays():
    scrub = report_redaction.scrub
    for text in (
        "teams_2026, params_version, programs_list",  # ams_ inside a word is no session
        'assert token.startswith("ams_")',  # the bare prefix, in a source line
        "E       assert 'sk_am_3fZa' == 'sk_am_3fZb'",  # a key's display prefix: four characters
        '"throwaway-credential" "throwaway-verification-token" "a-throwaway-value-nobody-may-see"',
        'headers={"Authorization": f"Bearer {who.token}"}',  # a source line, not a value
        "Bearer token",
        "const all = [...document.querySelectorAll('body *')]",  # an ellipsis, then a word
        "...Full output truncated (9 lines hidden), use '-vv' to show.",
        "Callable[..., str] and x[...]",
        "the quick brown fox ... jumps over the lazy dog ...and so on",
        "the ids ...a1b2c3 stay",  # eight characters after an ellipsis, not fewer
        "teams_2026...and so on",  # ams_ inside a word is no session, before an ellipsis too
    ):
        assert scrub(text) == text, text


def test_the_shapes_are_the_ones_the_product_knows():
    """The scrubber names exactly the prefixes the product's log filter replaces (design 12,
    section 6), so one list of credentials serves both; a prefix added to one and not the other
    fails here."""
    assert set(report_redaction.PREFIXES) == set(AM_CREDENTIALS) | {SEAT_PREFIX}
    listed = re.search(r"\(\?:(\w+)\|(\w+)\|(\w+)\)\[\\w-\]\{8,\}", diagnostics.CREDENTIAL.pattern)
    assert listed, diagnostics.CREDENTIAL.pattern
    assert set(listed.groups()) == set(report_redaction.PREFIXES)


def test_what_pytests_cut_of_a_credential_leaves():
    """``saferepr`` keeps a head and a tail around ``...``. A credential the cut goes through is
    named by the prefix in its head; with the prefix cut away, its tail is ``<credential>``."""
    scrub = report_redaction.scrub

    def headers(note: int, tail: int) -> str:
        return saferepr({"X-Note": "n" * note, "Authorization": f"Bearer {SESSION}",
                         "Y-Note": "y" * tail})  # fmt: skip

    whole = headers(0, 0)
    assert "..." not in whole
    assert scrub(whole) == "{'X-Note': '', 'Authorization': 'Bearer <session>', 'Y-Note': ''}"
    for note, tail, named, ellipsis in (
        (67, 80, "Bearer <session>'", False),  # the prefix is in the head
        (90, 80, "'Authorizatio...<credential>'", True),  # the cut took the prefix
        (120, 60, "...<credential>'", True),
    ):
        cut = headers(note, tail)
        assert SESSION not in cut and any(piece in cut for piece in pieces(SESSION)), cut
        clean = scrub(cut)
        assert_holds_no_credential(clean)
        assert named in clean and ("..." in clean) is ellipsis, clean

    for note, named in ((80, "'password': '<password>'"), (130, "<credential>")):
        cut = saferepr({"note": "n" * note, "password": PASSWORD, "more": "m" * 80})
        assert PASSWORD not in cut and any(piece in cut for piece in pieces(PASSWORD)), cut
        clean = scrub(cut)
        assert_holds_no_credential(clean)
        assert named in clean, clean

    # An assertion's summary line under -q cuts at 30 characters.
    assert saferepr(SEAT, maxsize=30) == "'sk_ad_seat_G...a5gLt0uXoErNi'"
    assert scrub(saferepr(SEAT, maxsize=30)) == "'<token>'"
    assert scrub(saferepr({"Authorization": f"Bearer {SESSION}"}, maxsize=30)) == (
        "{'Authorizati...<credential>'}"
    )


def through_the_hook(report, hook=report_redaction.pytest_runtest_makereport, **arguments):
    """``report`` as ``hook``, a wrapper, hands it on: the test report's, whose ``item`` and
    ``call`` are None, or another one named with the arguments it takes."""
    if not arguments:
        arguments = {"item": None, "call": None}
    wrapper = hook(**arguments)
    next(wrapper)
    try:
        wrapper.send(report)
    except StopIteration as handed_on:  # the wrapper's ``return report``
        return handed_on.value


def a_report(outcome, longrepr, when="call", sections=()):
    return TestReport("tests/x.py::test_x", ("tests/x.py", 1, "test_x"), {}, outcome, longrepr,
                      when, sections)  # fmt: skip


def traceback_of_a_call_to(bearer):
    try:
        raise RuntimeError("the platform is away")
    except RuntimeError:
        return ExceptionInfo.from_current().getrepr(funcargs=True)


def test_a_clean_report_keeps_pytests_own_longrepr():
    try:
        raise AssertionError("clean")
    except AssertionError:
        own = ExceptionInfo.from_current().getrepr(funcargs=True)
    assert isinstance(own, ExceptionChainRepr)
    sections = [("Captured log call", "WARNING a warning")]
    report = a_report("failed", own, sections=sections)
    clean = through_the_hook(report)
    assert clean is report
    assert clean.longrepr is own  # the same object: pytest's own rendering, not a text
    assert clean.sections == sections


def test_a_leaking_report_gets_its_text_scrubbed():
    def call(bearer, lang):
        raise RuntimeError("the platform is away")

    try:
        call(SESSION, "zh")
    except RuntimeError:
        own = ExceptionInfo.from_current().getrepr(funcargs=True)
    assert SESSION in str(own)
    clean = through_the_hook(a_report("failed", own))
    assert isinstance(clean.longrepr, str)
    assert "bearer = '<session>'" in clean.longrepr and "lang = 'zh'" in clean.longrepr
    assert_holds_no_credential(clean.longrepr)


def test_the_sections_of_a_passed_teardown_report_are_scrubbed():
    """The terminal prints a passing teardown's sections under a test that failed."""
    section = f"the teardown saw {SESSION}"
    clean = through_the_hook(
        a_report("passed", None, "teardown", [("Captured stdout teardown", section)])
    )
    assert clean.longrepr is None
    assert clean.sections == [("Captured stdout teardown", "the teardown saw <session>")]


def test_a_skipped_report_is_left_as_it_is():
    """``-rs`` reads a skip's longrepr as a tuple of path, line and reason (terminal.py), so the
    hook leaves alone a report that did not fail, whatever its reason holds."""
    own = ("tests/x.py", 3, f"SKIPPED: {KEY} is not set")
    clean = through_the_hook(a_report("skipped", own))
    assert clean.longrepr is own


def test_an_item_is_renamed_before_anything_prints_its_id():
    item = SimpleNamespace(
        name=f"test_an_id[{SESSION}]",
        parent=SimpleNamespace(nodeid="tests/x.py"),
        _nodeid=f"tests/x.py::test_an_id[{SESSION}]",
        location=("tests/x.py", 3, f"test_an_id[{SESSION}]"),
    )
    report_redaction.pytest_collection_modifyitems([item])
    assert item.name == "test_an_id[<session>]"
    assert item._nodeid == "tests/x.py::test_an_id[<session>]"
    assert "location" not in item.__dict__  # pytest computes it again, from the name
