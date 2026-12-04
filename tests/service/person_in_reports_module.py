"""The module ``tests/service/test_person_in_reports.py`` has pytest collect and run in a
subprocess (I-097, NEW-719). The suite does not collect it: its name is no ``test_*``, so no step
of the gate selects it.

A failing test's report names the arguments of a frame of its traceback by their ``repr``, and
pytest 9 prints them for every failing test: under the gate's flags the first frame and the last.
The live tests hand their persons over in fixtures (a tuple, a namespace), so a failing live test
printed each ``Person`` it was handed, session and all. Here a ``Person`` reaches a test both ways
it can, by a fixture and as a parameter, and the parameter is named by pytest's own id and by an
``ids`` callable, the one way a value's ``repr`` reaches an id. One test fails on purpose, to give
the report its case. The sessions are fake and no account is made: nothing here reaches a platform.
"""

from types import SimpleNamespace

import pytest

from tests.service.support import Person

#: Two fake sessions, long enough that pytest cuts in the middle the line it shows of a test's
#: arguments (240 characters at most, ``DEFAULT_REPR_MAX_SIZE`` in ``_pytest/_io/saferepr.py``):
#: ``ams_`` and then the session's last characters, as the board describes the gate's reports.
FIRST = "ams_" + "Q7xz9K" * 12
SECOND = "ams_" + "w3Tv8b" * 12
PERSONS = [
    Person("u-1", "ad-1@example.test", FIRST),
    Person("u-2", "ad-2@example.test", SECOND),
]


@pytest.fixture(scope="module")
def room():
    """As ``tests/service/test_join_leftovers_live.py`` hands its persons over: a tuple, and a
    namespace holding one."""
    return PERSONS[0], PERSONS[1], SimpleNamespace(who=PERSONS[0], team="team_1", made=[])


def test_a_person_by_fixture(room):
    """Fails on purpose: its report is what the test reads."""
    assert room[0].user_id == "nobody"


@pytest.mark.parametrize("who", PERSONS)
def test_a_person_by_parameter(who):
    """Collected for its id."""
    assert who.user_id.startswith("u-")


@pytest.mark.parametrize("who", PERSONS, ids=repr)
def test_a_person_by_parameter_whose_id_is_its_repr(who):
    """Collected for its id: an ``ids`` callable is the one way a value's ``repr`` reaches an id."""
    assert who.user_id.startswith("u-")
