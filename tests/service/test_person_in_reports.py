"""What pytest shows of a ``Person`` (I-097, NEW-719): no part of its session.

A failing test's report names the arguments of a frame of its traceback by their ``repr``, and
pytest 9 prints them for every failing test: under the gate's flags the first frame and the last.
``Person`` held its session in its ``repr``, so a failing live test that was handed a person
printed it, cut in the middle by pytest: ``ams_`` and then the session's last characters. Harmless
on the gate's throwaway stack; on the owner's live stack a failed test would write part of a real
credential to a terminal or a log. The ``repr`` leaves the session out, and a user id and an email
still tell two persons apart. What a ``repr`` does not reach, a session handed on as a plain
string, is the scrubber's (``tests/report_redaction.py`` and its test), which stands behind this
file too: were the session put back into the ``repr``, the report would show ``token='<session>'``
and this file's three tests would still fail.

``person_in_reports_module.py`` is collected and run by the venv's pytest in a subprocess, as the
gate runs the suite. Its sessions are fake: nothing here makes an account.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tests.service.person_in_reports_module import FIRST, PERSONS, SECOND
from tests.service.support import Person

ROOT = Path(__file__).resolve().parents[2]
MODULE = "tests/service/person_in_reports_module.py"


def pytest_of_the_module(*options: str) -> subprocess.CompletedProcess[str]:
    """The venv's pytest on the module, from the checkout: quietly and writing no cache, as the
    gate runs the suite."""
    return subprocess.run(
        [sys.executable, "-m", "pytest", *options, "-p", "no:cacheprovider", MODULE],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_a_persons_repr_names_its_user_and_email_and_holds_no_part_of_its_session():
    first, second = PERSONS
    shown = repr(first)
    assert first.token == FIRST  # the session is where it was
    assert "'u-1'" in shown and "ad-1@example.test" in shown
    # Two persons are still told apart: by user id, and by email alone.
    assert repr(first) != repr(second)
    assert repr(first) != repr(Person("u-1", "ad-3@example.test", FIRST))

    # No part of the session: neither its start, which names it a session, nor any piece of eight
    # characters of it, so a shortened session and a session's last characters both fail here.
    assert "ams_" not in shown
    for session in (FIRST, SECOND):
        pieces = [session[start:start + 8] for start in range(len(session) - 7)]  # fmt: skip
        assert not [piece for piece in pieces if piece in shown], shown


def test_no_test_id_built_from_a_person_holds_its_session():
    done = pytest_of_the_module("--collect-only", "-q")
    shown = done.stdout + done.stderr
    assert done.returncode == 0, shown
    ids = [line for line in done.stdout.splitlines() if line.startswith(f"{MODULE}::")]
    # A fixture makes no id. Under pytest's own id a value of any other type takes its argument's
    # name and its index. An ``ids`` callable is the one way a value's repr reaches an id.
    assert ids == [
        f"{MODULE}::test_a_person_by_fixture",
        f"{MODULE}::test_a_person_by_parameter[who0]",
        f"{MODULE}::test_a_person_by_parameter[who1]",
        f"{MODULE}::test_a_person_by_parameter_whose_id_is_its_repr["
        "Person(user_id='u-1', email='ad-1@example.test')]",
        f"{MODULE}::test_a_person_by_parameter_whose_id_is_its_repr["
        "Person(user_id='u-2', email='ad-2@example.test')]",
    ]
    assert "ams_" not in shown


def test_the_report_of_a_failing_test_holds_no_session():
    done = pytest_of_the_module("-q")
    shown = done.stdout + done.stderr
    failed_on_purpose = done.returncode == 1 and "1 failed, 4 passed" in shown
    assert failed_on_purpose, shown
    assert "room = (" in shown, shown  # the arguments are named: the way a session reached a report
    assert "ams_" not in shown, shown
    # Who was handed over is still said.
    assert "Person(user_id='u-1', email='ad-1@example.test')" in shown, shown
