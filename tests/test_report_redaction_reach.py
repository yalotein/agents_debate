"""What else the scrubber reaches (I-108, NEW-749): a collection error's report, and a value under
a credential's name.

A module that raises at import makes a collection error, whose report ``pytest_make_collect_report``
makes (``_pytest/runner.py``). ``tests/report_redaction.py`` wraps that hook as it wraps a failing
test's, so the report is cleaned the same way: its text, and what the module wrote at import, which
the capture plugin's own wrapper of the hook appends to the report (``_pytest/capture.py``) and the
terminal prints under the error. And a value of a shape nobody listed is replaced when a credential's
name the code reads is assigned it (``password = '...'``): in a frame's argument, in a locals line
under ``--showlocals`` and on a captured line.

The probe is as ``tests/test_report_redaction.py`` writes its: modules this file writes under
``tests/`` in a folder that starts with a dot, the venv's pytest runs in a subprocess, gone when the
last test is over. Every credential here and in it is made up.
"""

from __future__ import annotations

import re
import shutil

import pytest
from _pytest._code.code import ExceptionChainRepr, ExceptionInfo
from _pytest.reports import CollectReport

from agents_debate.bridges import FEISHU
from agents_debate.provision import PASSWORDS
from tests import report_redaction
from tests.service.support import Person
from tests.test_report_redaction import (
    PASSWORD,
    ROOT,
    SESSION,
    assert_holds_no_credential,
    run_pytest,
    through_the_hook,
)

FOLDER = "tests/.report_redaction_reach_probe"
IMPORT_ERROR, CLEAN = f"{FOLDER}/test_import_error.py", f"{FOLDER}/test_import_error_clean.py"

#: A password of no listed shape: no prefix, not the tests' ``throwaway-``. Lowercase letters and
#: hyphens, so the secrets scanner reads it as the placeholder it is (scan_secrets.py).
UNLISTED = "vortex-lantern-quay"
#: A turn token's shape, 43 URL-safe characters and no prefix (``secrets.token_urlsafe(32)``,
#: ``agents_debate/service/turns.py``): the session's random part alone.
TURN = SESSION.removeprefix("ams_")

IMPORT_ERROR_SOURCE = '''\
"""Written by ``tests/test_report_redaction_reach.py``, run there in a subprocess, removed after.

A module that raises at import, in a frame holding a made-up session and a password of no listed
shape: a collection error. Every credential here is made up.
"""

SESSION = "@SESSION@"
PASSWORD = "@PASSWORD@"


def load(bearer, password, lang="en"):
    """The last frame of the collection error."""
    raise RuntimeError("the platform is away")


print(f"the import saw the session {SESSION}")  # what the module wrote before it failed
print(f'password="{PASSWORD}"')
load(bearer=SESSION, password=PASSWORD)


def test_never_run():
    assert False
'''

CLEAN_SOURCE = '''\
"""Written by ``tests/test_report_redaction_reach.py``, run there in a subprocess, removed after.

A module that raises at import with no credential anywhere: its report is pytest's own.
"""


def load(path):
    """The last frame of the collection error."""
    raise RuntimeError("the platform is away")


load(path="/workspaces.create")
'''

#: A conftest of the probe's folder, loaded after the root one when the folder is collected: it
#: wraps the collect hook as pytest's capture plugin does, from outside a plain wrapper of the
#: root conftest.
LATER_CONFTEST_SOURCE = '''\
"""Written by ``tests/test_report_redaction_reach.py``, removed with the probe."""

import pytest

SESSION = "@SESSION@"


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    report = yield
    if collector.nodeid.endswith("test_import_error.py"):
        report.sections.append(("Captured log call", f"a later conftest saw the session {SESSION}"))
    return report
'''


@pytest.fixture(scope="module")
def probe():
    """The two modules and a conftest under ``tests/``, for this module's tests; gone afterwards."""
    folder = ROOT / FOLDER
    shutil.rmtree(folder, ignore_errors=True)  # a run that could not take it down
    folder.mkdir()
    for name, source in (
        ("conftest.py", LATER_CONFTEST_SOURCE),
        ("test_import_error.py", IMPORT_ERROR_SOURCE),
        ("test_import_error_clean.py", CLEAN_SOURCE),
    ):
        for constant, value in (("@SESSION@", SESSION), ("@PASSWORD@", UNLISTED)):
            source = source.replace(constant, value)
        (folder / name).write_text(source, encoding="utf-8")
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.mark.parametrize(
    "options, still_shown",
    (
        ((), ("the import saw the session <session>", 'password="<password>"')),  # the gate's flags
        (("--tb=long",), ("bearer = '<session>'", "password = '<password>'")),
        (("--full-trace",), ("bearer = '<session>'", "password = '<password>'")),
        (("--showlocals",), ()),
    ),
    ids=("gate", "tb-long", "full-trace", "showlocals"),
)
def test_a_collection_error_holds_no_credential(probe, options, still_shown):
    """The session and the named password: in no frame's arguments, in no locals line, in no
    captured line, neither the capture plugin's nor a later conftest's, in no junit. What a
    reader needs is still there: the error, its cause and its place."""
    junit = probe / "junit.xml"
    done = run_pytest(f"--junitxml={junit}", *options, module=IMPORT_ERROR)
    shown = done.stdout + done.stderr
    assert done.returncode == 2, shown  # Interrupted: 1 error during collection
    assert "ERROR collecting" in shown and "RuntimeError: the platform is away" in shown, shown
    assert_holds_no_credential(shown + junit.read_text(encoding="utf-8"), (SESSION, UNLISTED))
    assert "a later conftest saw the session <session>" in shown, shown
    for line in still_shown:
        assert line in shown, shown
    if options == ("--showlocals",):
        lines = (r"password\s+= '<password>'", r"PASSWORD\s+= '<PASSWORD>'")
        for line in (*lines, r"bearer\s+= '<session>'"):
            assert re.search(r"^\s+" + line + r"$", shown, re.M), shown


def test_a_clean_collection_error_keeps_pytests_own_report(probe):
    done = run_pytest("--tb=long", module=CLEAN)
    shown = done.stdout + done.stderr
    assert done.returncode == 2, shown
    assert "ERROR collecting" in shown and "1 error" in shown, shown
    assert "path = '/workspaces.create'" in shown, shown
    assert 'raise RuntimeError("the platform is away")' in shown, shown


def collection(outcome, longrepr, sections=()):
    return CollectReport("tests/x.py", outcome, longrepr, None, sections)


def through_the_collect_hook(report):
    """``report`` as the collection hook hands it on."""
    return through_the_hook(
        report, hook=report_redaction.pytest_make_collect_report, collector=None
    )


def test_a_leaking_collection_report_gets_its_text_scrubbed():
    def collect(bearer, password):
        raise RuntimeError("the platform is away")

    try:
        collect(SESSION, UNLISTED)
    except RuntimeError:
        own = ExceptionInfo.from_current().getrepr(funcargs=True)
    captured = f'the import saw the session {SESSION} and password="{UNLISTED}"'
    clean = through_the_collect_hook(collection("failed", own, [("Captured stdout", captured)]))
    assert isinstance(clean.longrepr, str)
    assert "bearer = '<session>'" in clean.longrepr, clean.longrepr
    assert "password = '<password>'" in clean.longrepr, clean.longrepr
    assert_holds_no_credential(clean.longrepr + str(clean.sections), (SESSION, UNLISTED))
    assert clean.sections == [
        ("Captured stdout", 'the import saw the session <session> and password="<password>"')
    ]


def test_a_clean_collection_report_keeps_pytests_own_longrepr():
    try:
        raise RuntimeError("clean")
    except RuntimeError:
        own = ExceptionInfo.from_current().getrepr(funcargs=True)
    assert isinstance(own, ExceptionChainRepr)
    sections = [("Captured stdout", "the import saw a path")]
    report = collection("failed", own, sections)
    clean = through_the_collect_hook(report)
    assert clean is report
    assert clean.longrepr is own  # the same object: pytest's own rendering, not a text
    assert clean.sections == sections


def test_a_skipped_collection_report_is_left_as_it_is():
    """``-rs`` reads a skipped collection's longrepr as a tuple of path, line and reason
    (``_pytest/terminal.py``), as a skipped test's."""
    own = ("tests/x.py", 3, f"SKIPPED: {SESSION} is not set")
    clean = through_the_collect_hook(collection("skipped", own))
    assert clean.longrepr is own


def test_a_value_under_a_credentials_name_is_replaced_whatever_its_shape():
    scrub = report_redaction.scrub
    # A frame's argument and a locals line; a captured line; a body printed as JSON; a command
    # line, where a hyphen precedes the name.
    assert scrub(f"password = '{UNLISTED}'") == "password = '<password>'"
    assert scrub(f'password="{UNLISTED}"') == 'password="<password>"'
    assert scrub(f'--password="{UNLISTED}"') == '--password="<password>"'
    assert scrub(f'{{"password": "{UNLISTED}"}}') == '{"password": "<password>"}'
    assert scrub(f"PASSWORD = '{UNLISTED}'") == "PASSWORD = '<PASSWORD>'"
    assert scrub(f"token = '{TURN}'") == "token = '<token>'"  # a turn token
    # The settings: the placeholder names the name.
    assert scrub(f"AD_APP_PASSWORD = '{UNLISTED}'") == "AD_APP_PASSWORD = '<AD_APP_PASSWORD>'"
    assert scrub(f"AGENTS_MEMORY_API_KEY = '{UNLISTED}'") == (
        "AGENTS_MEMORY_API_KEY = '<AGENTS_MEMORY_API_KEY>'"
    )
    # A quote inside the value, as Python's repr and JSON write one.
    assert scrub('password = "it\'s-made-up"') == 'password = "<password>"'
    assert scrub(r'{"token": "made\"up"}') == '{"token": "<token>"}'


def test_a_value_with_a_listed_shape_keeps_its_shapes_name_under_a_name():
    """The shapes read the value first: a session under ``token`` is a session, the tests'
    password under ``PASSWORD`` a password, and a DSN keeps its lead."""
    scrub = report_redaction.scrub
    assert scrub(f"token = '{SESSION}'") == "token = '<session>'"
    assert scrub(f"PASSWORD = '{PASSWORD}'") == "PASSWORD = '<password>'"
    assert scrub("AD_DSN = 'postgresql://ad_app:secretpw@127.0.0.1:55653/agents_debate_qa'") == (
        "AD_DSN = 'postgresql://ad_app:<password>@127.0.0.1:55653/agents_debate_qa'"
    )
    assert scrub(f"AD_DSN = '{UNLISTED}'") == "AD_DSN = '<AD_DSN>'"


def test_a_line_that_only_mentions_the_word_password_keeps_its_text():
    scrub = report_redaction.scrub
    for text in (
        'assert body["password"] == PASSWORD',  # a key of a body, read
        'headers = {"Authorization": f"Bearer {who.password}"}',  # a source line
        "KeyCreate(label='x', password=Password)",  # the type, not a value
        "password = None",  # no quotes: no value of a string
        "password = ''",  # empty: nothing to hide
        '{"grant_type": "password"}',  # the word as another name's value
        "token_sha256 = 'a-digest'",  # another name: a digest is no credential
        "the password field is required",
    ):
        assert scrub(text) == text, text


def test_the_names_are_pinned_to_the_code():
    """Each name the scrubber knows is one the code reads, and each credential setting the code
    reads is one it knows: the settings by every read by name in the package's source and by the
    tables ``provision`` and the bridge keep, ``token`` by ``Person``, and the names
    ``docs/usage/secrets.md`` gives the passwords and the DSNs."""
    names = set(report_redaction.NAMES)
    package = sorted((ROOT / "agents_debate").rglob("*.py"))
    source = "\n".join(path.read_text(encoding="utf-8") for path in package)
    read = re.findall(
        r"\b(?:environ\.get\(|environ\[|getenv\(|env\.get\()[\"']([A-Z][A-Z0-9_]+)[\"']", source
    )  # fmt: skip
    says_what_it_is = re.compile(r"_(?:DSN|PASSWORD|TOKEN|SECRET|KEY)$")
    settings = {name for name in read + list(PASSWORDS.values()) + list(FEISHU) if says_what_it_is.search(name)}  # fmt: skip
    assert settings == names - {"token", "password", "PASSWORD"}, settings
    assert {"token", "password", "PASSWORD"} <= names
    assert "token" in Person.__dataclass_fields__
    secrets = (ROOT / "docs/usage/secrets.md").read_text(encoding="utf-8")
    named = re.findall(r"`(AD_(?:[A-Z]+_)?(?:PASSWORD|DSN)|AM_PG_OWNER_DSN)`", secrets)
    assert len(named) >= 7 and set(named) <= names, named
