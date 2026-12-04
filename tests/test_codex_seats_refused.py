"""While no live runner offers Codex, the service refuses its seat (R1 lenses:TRUTH-1, CRITIC-2).

A runner offers ``codex`` only where ``AD_ENABLE_CODEX=1`` is set and its Codex read canary
printed REFUSED (rulings F35 and F98). The service process holds no agent CLI login and starts
no CLI (design 10, the API's row), so it reads that verdict as the doctor does: from the kinds
the live runners publish (``ad_runners``). It refuses a Codex seat with ``NO_RUNNER_FOR_KIND``
while no live runner offers the kind, and takes it while one does. The API once accepted the
seat when ``AD_ENABLE_CODEX=1`` was set in the server's environment alone, and the debate then
waited in the queue until someone stopped it; the doctor said the kind was on. The variable is a
runner's (design 50) and opens nothing in the service: the switch in its own environment is not
read. A store that does not answer fails closed.
"""

from types import SimpleNamespace

import pytest

from agents_debate import db
from agents_debate.errors import ApiError
from agents_debate.service import debates, doctor
from agents_debate.service.debates import Seat

CODEX = Seat(name="Cx", stance="support", kind="codex")
HUMAN = Seat(name="Ana", stance="oppose", kind="human")


class Store:
    """The store as ``ad_runners`` shows it: the rows given, or no answer at all."""

    def __init__(self, rows=(), down=False):
        self.rows, self.down = list(rows), down

    def __enter__(self):
        if self.down:
            raise ApiError("STORE_UNAVAILABLE")
        return self

    def __exit__(self, *_exc):
        pass

    def execute(self, sql, params):
        assert "ad_runners" in sql
        return SimpleNamespace(fetchall=lambda: self.rows)


def runners(*kind_lists):
    """Rows as ``ad_runners`` returns them: kinds, version, started_at, last_seen_at."""
    return [(list(kinds), "1.0", None, None) for kinds in kind_lists]


NO_CODEX_RUNNER = Store(runners(["claude_code"], ["claude_code", "a2a"]))
CODEX_RUNNER = Store(runners(["claude_code"], ["claude_code", "codex"]))

#: The stores a gate may meet where no runner offers codex.
NONE_OFFERS = pytest.mark.parametrize(
    "store",
    [Store(down=True), Store(), NO_CODEX_RUNNER],
    ids=["store down", "no runner", "codex not offered"],
)


@NONE_OFFERS
@pytest.mark.parametrize("switch", ["1", "", None])
def test_a_codex_seat_is_refused_while_no_runner_offers_it_whatever_the_switch_says(
    monkeypatch, store, switch
):
    if switch is None:
        monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    else:
        monkeypatch.setenv("AD_ENABLE_CODEX", switch)
    monkeypatch.setattr(db, "connect", lambda: store)

    with pytest.raises(ApiError) as refused:
        debates._refuse_kinds([CODEX, HUMAN])

    assert refused.value.code == "NO_RUNNER_FOR_KIND" and refused.value.status == 503
    assert refused.value.details == {"kind": "codex"}
    debates._refuse_kinds([Seat(name="Bo", stance="support", kind="claude_code"), HUMAN])
    debates._refuse_kinds(None)


@pytest.mark.parametrize("switch", ["1", None])
def test_a_codex_seat_is_taken_while_a_live_runner_offers_the_kind(monkeypatch, switch):
    """The runner's canary printed REFUSED and its switch is set, or it would not offer the
    kind: that is the verdict the service reads (ruling F98)."""
    if switch is None:
        monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    else:
        monkeypatch.setenv("AD_ENABLE_CODEX", switch)
    monkeypatch.setattr(db, "connect", lambda: CODEX_RUNNER)

    debates._refuse_kinds([CODEX, HUMAN])  # taken: nothing is raised


@NONE_OFFERS
def test_nothing_but_the_store_is_asked_and_a_codex_seat_alone_reaches_it(monkeypatch, store):
    """The switch alone opens nothing (TRUTH-1), and a roster without a Codex seat costs no read."""
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    asked = []

    def connect():
        asked.append(1)
        return store

    monkeypatch.setattr(db, "connect", connect)
    debates._refuse_kinds([HUMAN, Seat(name="Bo", stance="support", kind="claude_code")])
    debates._refuse_kinds([])
    assert asked == []
    with pytest.raises(ApiError):
        debates._refuse_kinds([CODEX])
    assert asked == [1]


@pytest.mark.parametrize(
    ("store", "on", "switch"),
    [
        (Store(down=True), False, "1"),
        (Store(down=True), False, None),
        (NO_CODEX_RUNNER, False, "1"),
        (NO_CODEX_RUNNER, False, None),
        (CODEX_RUNNER, True, "1"),
        (CODEX_RUNNER, True, None),
    ],
    ids=["down, switch on", "down", "no codex runner, switch on", "no codex runner",
         "a codex runner, switch on", "a codex runner"],  # fmt: skip
)
def test_the_doctor_says_codex_is_on_only_while_a_live_runner_offers_it(
    monkeypatch, store, on, switch
):
    """TRUTH-1, CRITIC-2: the report never said the kind was on while the service refused its
    seats; since wave L row L.5 it says what the service does (ruling F98)."""
    if switch is None:
        monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    else:
        monkeypatch.setenv("AD_ENABLE_CODEX", switch)
    monkeypatch.setattr(db, "connect", lambda: store)
    monkeypatch.delenv("AD_SECRET_KEY", raising=False)

    runners = doctor.runners_status()

    assert runners.by_kind["codex"].enabled is on
    assert runners.by_kind["codex"].online == (1 if on else 0)
    assert runners.by_kind["claude_code"].enabled is True
    assert runners.by_kind["a2a"].enabled is False
