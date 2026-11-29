"""What a failing test's report must not hold: a credential (I-098, NEW-721; ruling F104, option (a)).

A failing test's report names the arguments of the first frame of its traceback and of the last
by their ``repr``, prints what the test and its fixtures captured, and names a parametrised test
by the value of its parameter. A ``repr`` cannot reach a session, a key or a password that is
itself a plain string in a frame (``bearer=owner.token``, a bearer header handed on as a dict, a
password in a body), so :func:`scrub` replaces each credential's shape in a report with a
placeholder that names it and holds no part of the value. ``tests/conftest.py`` carries the three
hooks: a failed report's ``longrepr`` becomes its scrubbed text when the text holds a credential
(a clean report keeps pytest's own rendering), every report's captured sections are scrubbed, an
id built from a credential takes the placeholder, and a warning's text is scrubbed before the
terminal prints it in the warnings summary: a thread that died, an unraisable exception and any
``warnings.warn`` are printed whole there, whole traceback and all, and a warning is no report.

The shapes, each read from the code that makes the value and never from a real one:

- The product's own, the ones its log filter knows (design 12, section 6;
  ``agents_debate/utils/diagnostics.py``, ``CREDENTIAL``): a session (``ams_``, agents_memory's
  ``accounts.SESSION_PREFIX``), a key (``sk_am_``, its ``apikey.DEFAULT_PREFIX``: what the Keys
  page shows once) and a seat token (``sk_ad_seat_``, ``agents_debate.service.agents``), each its
  prefix and eight or more characters; the value after ``Bearer``; the password of a connection
  string. Each is named by its prefix below.
- The tests' password: ``throwaway-`` and its 32 hexadecimal characters (``PASSWORD``,
  ``tests/service/support.py``). ``throwaway-credential`` and the Feishu fake's ``throwaway-...``
  values are not secrets and are not touched.
- What pytest's cut of a value leaves: ``saferepr`` keeps a head and a tail around ``...``
  (``_ellipsize``, ``_pytest/_io/saferepr.py``; 240 characters for a frame's arguments and its
  locals, 30 for an assertion's summary under ``-q``). A credential whose prefix is in the head
  is named by it; one whose prefix the cut took is ``<credential>``.

Left alone: a credential of a shape nobody listed that is not a bearer header's value (a turn
token has no prefix); fewer than eight characters of a credential after an ellipsis, or eight to
fifteen of its letters with no digit, where the cut took the prefix; a collection error's report;
a skip's reason; ``-s`` and the live log, which are no report; a warning raised before this
module is loaded, at pytest's start.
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


def scrub(text: str) -> str:
    """``text`` with every credential replaced by the placeholder that names it."""
    text = _CUT.sub(_cut_named, text)  # first: a whole credential on either side of the ellipsis
    text = _THROWAWAY.sub("<password>", text)
    text = CREDENTIAL.sub(_named, text)
    return _TAIL.sub(UNNAMED, text)  # last: what is left is a tail with no head to name it


@pytest.hookimpl(wrapper=True, trylast=True)
def pytest_runtest_makereport(item, call):
    """A failed report's ``longrepr`` becomes its scrubbed text when the text holds a credential,
    so what the terminal, the junit and a gate's log file print hold none; a clean report keeps
    pytest's own ``longrepr`` object. The captured sections are scrubbed on every report, a passed
    teardown's too: the terminal prints those under a test that failed.

    ``trylast`` makes this the innermost wrapper (pluggy runs the first registered one nearest
    the report, ``_multicall``): it sees an xfail's failure before the skipping plugin turns the
    report into a skipped one, whose text ``--xfail-tb`` prints."""
    report = yield
    if report.failed and report.longrepr is not None:
        shown = str(report.longrepr)
        clean = scrub(shown)
        if clean != shown:
            report.longrepr = clean
    report.sections = [(name, scrub(content)) for name, content in report.sections]
    return report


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
