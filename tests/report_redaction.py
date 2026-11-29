"""What a failing test's report must not hold: a credential (I-098, NEW-721; ruling F104, option (a)).

A failing test's report names the arguments of the first frame of its traceback and of the last
by their ``repr``, prints what the test and its fixtures captured, and names a parametrised test
by the value of its parameter. A ``repr`` cannot reach a session, a key or a password that is
itself a plain string in a frame (``bearer=owner.token``, a bearer header handed on as a dict, a
password in a body), so :func:`scrub` replaces each credential's shape in a report with a
placeholder that names it and holds no part of the value. ``tests/conftest.py`` carries the four
hooks: a failed report's ``longrepr`` becomes its scrubbed text when the text holds a credential
(a clean report keeps pytest's own rendering), every report's captured sections are scrubbed, an
id built from a credential takes the placeholder, and a warning's text is scrubbed before the
terminal prints it in the warnings summary: a thread that died, an unraisable exception and any
``warnings.warn`` are printed whole there, whole traceback and all, and a warning is no report.
A collection error's report is cleaned the same way, as a failing test's is (I-108): a module that
raises at import prints under the gate's own flags what it wrote before it failed, in the report's
captured section, and under ``--tb=long`` or ``--full-trace`` the arguments of its frames.

The shapes, each read from the code that makes the value and never from a real one:

- The product's own, the ones its log filter knows (design 12, section 6;
  ``agents_debate/utils/diagnostics.py``, ``CREDENTIAL``): a session (``ams_``, agents_memory's
  ``accounts.SESSION_PREFIX``), a key (``sk_am_``, its ``apikey.DEFAULT_PREFIX``: what the Keys
  page shows once) and a seat token (``sk_ad_seat_``, ``agents_debate.service.agents``), each its
  prefix and eight or more characters; the value after ``Bearer``; the password of a connection
  string. Each is named by its prefix below.
- The tests' password: ``throwaway-`` and its 32 hexadecimal characters (``PASSWORD``,
  ``tests/service/support.py``). A bare ``throwaway-credential`` and the Feishu fake's bare
  ``throwaway-...`` values are not secrets and are not touched.
- What pytest's cut of a value leaves: ``saferepr`` keeps a head and a tail around ``...``
  (``_ellipsize``, ``_pytest/_io/saferepr.py``; 240 characters for a frame's arguments and its
  locals, 30 for an assertion's summary under ``-q``). A credential whose prefix is in the head
  is named by it; one whose prefix the cut took is ``<credential>``.
- A value under a credential's name (:data:`NAMES`), in quotes after ``=`` or ``:``: a frame's
  argument and a locals line (``password = '...'``), a captured or a logged line (``password=...``,
  ``"password": "..."``). Whatever its shape, the name in angle brackets takes its place
  (``password = '<password>'``, ``AD_DSN = '<AD_DSN>'``); a value a shape above already names
  keeps that name (``token = '<session>'``, and a DSN its lead, host and database).

Left alone (what a scrubber of shapes cannot know; dated 2026-11-29, wave O row O.1): a bare token
with no prefix and no name (a turn token outside the frames and the bodies that name it ``token``;
a role's password on its own); a value under a name nobody listed (``bearer``, ``credential``, a
dict of passwords by role, the bridge's ``settings_from`` locals ``secret`` and ``key``; a session
under ``access_token`` is caught by its shape alone), with a dot before it (an attribute's, or the
last part of a dotted catalogue key) or not in quotes (``password=None``); a value whose name
pytest's cut took; fewer than eight characters of a credential after an ellipsis, or eight to
fifteen of its letters with no digit, where the cut took the prefix; a skip's reason; a collection
error before the root conftest is loaded, at pytest's start; an internal error's traceback under
``--full-trace``, where every frame's arguments print and no report is made for the hooks below to
see (a conftest's or a plugin's hook that raises; not the gate's flags); ``-s`` and the live log,
which are no report; a warning raised before this module is loaded.
"""

from __future__ import annotations

import re

import pytest

from agents_debate.utils.diagnostics import CREDENTIAL

#: Each credential by the prefix its maker gives it and the placeholder that names it, the longest
#: prefix first (the random part of a key may hold ``ams_`` by chance). ``test_report_redaction.py``
#: holds this list to the product's filter's.
PREFIXES = {
    "sk_ad_seat_": "<token>",
    "sk_am_": "<key>",
    "ams_": "<session>",
}
#: A credential whose kind the text no longer says: the cut took its prefix, or it is of a shape
#: nobody listed.
UNNAMED = "<credential>"

#: The names a credential goes by, each read where the code reads or makes the value and never
#: from a real one: the settings the entry points read (the DSNs, ``AD_SECRET_KEY``, an AM key and
#: the seat token by name in ``agents_debate/``; ``provision``'s three role passwords and the owner
#: DSN, ``PASSWORDS`` and ``read_settings`` in ``agents_debate/provision.py``, the names
#: ``docs/usage/secrets.md`` gives them; the Feishu bridge's, ``FEISHU`` in
#: ``agents_debate/bridges/__init__.py``); the same bridge's own names for the same values, its
#: built ``Settings`` and the body it sends Feishu (``agents_debate/bridges/feishu.py``); a session
#: or a turn token in a frame (``Person.token``, ``tests/service/support.py``; ``token =
#: secrets.token_urlsafe(32)``, which has no prefix, ``agents_debate/service/turns.py``); and a
#: password outside a connection string (``scram_sha256(password, ...)``, the bodies' ``password``,
#: and the tests' ``PASSWORD``). ``test_report_redaction_reach.py`` holds this list to the code.
NAMES = (
    "AD_APP_PASSWORD",
    "AD_RUNNER_PASSWORD",
    "AD_MIGRATE_PASSWORD",
    "AD_DSN",
    "AD_RUNNER_DSN",
    "AD_MIGRATE_DSN",
    "AM_PG_OWNER_DSN",
    "AD_SECRET_KEY",
    "AGENTS_MEMORY_API_KEY",
    "AGENTS_DEBATE_SEAT_TOKEN",
    "FEISHU_APP_SECRET",
    "FEISHU_VERIFICATION_TOKEN",
    "FEISHU_ENCRYPT_KEY",
    "tenant_access_token",
    "app_secret",
    "encrypt_key",
    "token",
    "password",
    "PASSWORD",
)

#: The tests' password, exactly: ``throwaway-`` and ``uuid4().hex``.
_THROWAWAY = re.compile(r"(?<![\w-])throwaway-[0-9a-f]{32}")
#: A credential pytest cut in the middle, its prefix still in the head: named by it whatever is
#: left on either side of the ellipsis. After ``...`` comes at least one character, so the bare
#: ``ams_...`` of prose is not taken.
_CUT = re.compile(
    rf"(?<![\w-])(?:{'|'.join(PREFIXES)})[\w-]*\.\.\.[\w-]+"
    r"|(?<![\w-])throwaway-[0-9a-f]*\.\.\.[0-9a-f]+",
    re.ASCII,
)
#: What a cut left after its ellipsis when the prefix is gone (or was never listed): eight or more
#: characters with a digit among them, as a token has and a word has not.
_TAIL = re.compile(r"(?<=\.\.\.)(?=[A-Za-z0-9_-]*[0-9])[A-Za-z0-9_-]{8,}", re.ASCII)
#: What the product's bearer shape starts with; the value is what follows it.
_BEARER = re.compile(r"\bbearer\s+", re.IGNORECASE)
#: A value under one of the names, in quotes: a frame's argument and a locals line write
#: ``name = 'value'`` (``ReprFuncArgs`` and ``ReprLocal``, ``_pytest/_code/code.py``), a captured
#: or a logged line ``name="value"`` or ``"name": "value"``, a command line ``--name="value"``.
#: The name ends where the word ends, and begins where a word does: a dot before it is no
#: credential's name but the last part of a dotted key (``cli.auth.password``, a catalogue label).
#: The value ends at its own quote, and holds the other quote and an escaped character.
_ASSIGNED = re.compile(
    rf"(?<![\w.])(?P<name>{'|'.join(sorted(NAMES, key=len, reverse=True))})"
    rf"(?P<lead>['\"]?\s*[=:]\s*)(?P<quote>['\"])"
    r"(?P<value>(?:\\.|(?:(?!(?P=quote))[^\\\n]))+)(?P=quote)"
)


def _cut_named(found: re.Match[str]) -> str:
    text = found.group()
    for prefix, name in PREFIXES.items():
        if text.startswith(prefix):
            return name
    return "<password>"


def _named(found: re.Match[str]) -> str:
    """The placeholder for one of the product's shapes: a connection string's password keeps its
    lead, a prefixed credential takes its name (alone, or as the value of a bearer header), and a
    bearer header's value of no listed shape is ``Bearer <key>``, as the web app shows it."""
    if found.group("password") is not None:
        return found.group("lead") + "<password>"
    text = found.group()
    for prefix, name in PREFIXES.items():
        if prefix in text:
            return text[: text.index(prefix)] + name
    return "Bearer <key>" if _BEARER.match(text) else UNNAMED


def _by_name(found: re.Match[str]) -> str:
    """A value under a credential's name: scrubbed by its shape where a shape names it, else the
    name in angle brackets, whatever its shape."""
    name, lead, quote, value = found.group("name", "lead", "quote", "value")
    shaped = _shapes(value)
    return f"{name}{lead}{quote}{shaped if shaped != value else f'<{name}>'}{quote}"


def _shapes(text: str) -> str:
    """The shapes of the text, in their order: a whole credential on either side of an ellipsis
    first, what is left after one last."""
    text = _CUT.sub(_cut_named, text)
    text = _THROWAWAY.sub("<password>", text)
    text = CREDENTIAL.sub(_named, text)
    return _TAIL.sub(UNNAMED, text)


def scrub(text: str) -> str:
    """``text`` with every credential replaced by the placeholder that names it."""
    # First a value under a credential's name, whatever its shape; then the shapes.
    text = _ASSIGNED.sub(_by_name, text)
    return _shapes(text)


def _scrubbed(report):
    """A failed report's ``longrepr`` becomes its scrubbed text when the text holds a credential,
    so what the terminal, the junit and a gate's log file print hold none; a clean report keeps
    pytest's own ``longrepr`` object. The captured sections are scrubbed on every report, a passed
    teardown's too: the terminal prints those under a test that failed."""
    if report.failed and report.longrepr is not None:
        shown = str(report.longrepr)
        clean = scrub(shown)
        if clean != shown:
            report.longrepr = clean
    report.sections = [(name, scrub(content)) for name, content in report.sections]
    return report


@pytest.hookimpl(wrapper=True, trylast=True)
def pytest_runtest_makereport(item, call):
    """A failing test's report (:func:`_scrubbed`).

    ``trylast`` makes this the innermost wrapper (pluggy hands the first of its list the result
    first, nearest the report: ``_multicall``): it sees an xfail's failure before the skipping
    plugin turns the report into a skipped one, whose text ``--xfail-tb`` prints."""
    report = yield
    return _scrubbed(report)


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_make_collect_report(collector):
    """A collection error's report, as a failing test's is (I-108): a module that raises at import
    makes one, with the arguments of its frames under ``--tb=long`` and ``--full-trace``, and what
    the module wrote at import in its captured sections.

    ``tryfirst`` makes this the outermost wrapper (pluggy hands the last of its list the result
    last, ``_multicall``): the capture plugin's own wrapper of this hook has appended what the
    module wrote to ``sections`` before this one reads them (``_pytest/capture.py``), as has a
    wrapper of a conftest loaded after the root one, which a plain wrapper sits inside. The test
    report's hook is the innermost for its own reason, above."""
    report = yield
    return _scrubbed(report)


@pytest.hookimpl(tryfirst=True)
def pytest_warning_recorded(warning_message, nodeid, when, location):
    """A warning that holds a credential has its text scrubbed before the terminal reads it: a
    thread that died, an unraisable exception and any ``warnings.warn`` are printed whole in the
    warnings summary, and a warning is no report, so ``pytest_runtest_makereport`` never sees it.
    The terminal builds its entry from ``str(warning_message.message)``, which is the warning's one
    argument, so that argument is what is replaced, when the text changes.

    ``tryfirst`` and not a wrapper: the hook is historic (pytest calls what was recorded on each
    later plugin too, ``call_historic``), and a historic hook takes no wrapper. Among plain
    implementations pluggy runs a ``tryfirst`` one before the others, the terminal reporter's
    among them; ``tests/test_report_redaction.py`` holds it on the terminal's own text."""
    text = str(warning_message.message)
    clean = scrub(text)
    if clean != text:
        warning_message.message.args = (clean,)


def pytest_collection_modifyitems(items):
    """An item whose id holds a credential is named by the placeholder in its place, before any
    output names it: the collection, the progress line, a report's header and the junit. Its id
    is its name under its parent's (``_nodeid``, private to pytest 9.1.1) and its location is
    computed again from the name."""
    for item in items:
        clean = scrub(item.name)
        if clean != item.name:
            item.name = clean
            item._nodeid = f"{item.parent.nodeid}::{clean}"
            item.__dict__.pop("location", None)
