"""The sign-ins of a tier-2 run stay under agents_memory's limit for one address.

The platform lets one address make 50 anonymous requests a minute, and while 50 are in the
minute it refuses everything else from that address, a signed-in request too. A whole tier-2
run is one address (loopback) and a sign-in is anonymous. Wave K's web tests open nine sessions
for every round of looks, and a run came to hold 50 sign-ins in one minute: the keys page's
Check signed in as the 50th and the platform refused that session's first call.
``tier2.pace_sign_in`` holds a sign-in until the minute holds fewer. Here a clock and a sleep of
the test's own stand in for the minute, and each helper a sign-in goes through is held to pacing
it first.
"""

from __future__ import annotations

import json
import random
from types import SimpleNamespace

import pytest

from tests import tier2
from tests.service import support
from tests.tier2 import MINUTE, SIGN_INS_A_MINUTE, pace_sign_in

TICK = 2**-20  # a step of the clock in an exact binary fraction of a second: its sums stay exact


@pytest.fixture(autouse=True)
def no_sign_in_yet():
    tier2._sign_ins.clear()
    yield
    tier2._sign_ins.clear()


class Minute:
    """A clock the test moves itself, the sleeps asked of the pacer, and when each sign-in was."""

    def __init__(self) -> None:
        self.now, self.slept, self.times = 0.0, [], []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        assert len(self.slept) < 1000, "the pacer waits forever"
        self.slept.append(seconds)
        self.now += seconds

    def sign_in(self, after: float = 0.0) -> None:
        self.now += after
        pace_sign_in(clock=self.clock, sleep=self.sleep)
        self.times.append(self.now)


def test_sign_ins_under_the_limit_are_never_held():
    minute = Minute()
    for _ in range(SIGN_INS_A_MINUTE):
        minute.sign_in(after=0.5)
    assert minute.slept == []


def test_a_sign_in_over_the_limit_waits_for_the_oldest_to_leave_the_minute():
    minute = Minute()
    for _ in range(SIGN_INS_A_MINUTE):
        minute.sign_in(after=1.0)  # one a second: the first at 1.0, the last at 40.0
    minute.sign_in(after=10.0)  # at 50.0 the minute holds all forty
    assert minute.slept == [11.0]  # held until the first is a minute old
    minute.sign_in()  # at 61.0: thirty-nine of the first forty are left
    assert minute.slept == [11.0, 1.0]  # the second (at 2.0) leaves at 62.0


def test_a_sign_in_a_minute_later_is_not_held():
    minute = Minute()
    for _ in range(SIGN_INS_A_MINUTE):
        minute.sign_in()
    minute.sign_in(after=MINUTE)  # none of them is in the minute any more
    assert minute.slept == []


def test_a_clock_that_rounds_a_wait_a_hair_short_does_not_hold_the_pacer_again():
    minute = Minute()
    minute.sign_in(after=0.1)
    for _ in range(SIGN_INS_A_MINUTE - 1):  # forty in all, the first at 0.1
        minute.sign_in()
    minute.sign_in(after=16.2)  # at 16.3: 16.3 + (0.1 + 60 - 16.3) is a hair short of 60.1
    assert minute.slept == [43.8]  # what was waited for is out of the minute: no second wait


def test_whatever_the_pace_of_the_suite_a_minute_never_holds_more_than_the_limit():
    run = Minute()
    gaps = random.Random(7)  # a burst, a pause, another burst: the suite's own shapes
    for _ in range(300):
        run.sign_in(after=round(gaps.uniform(0, 2) / TICK) * TICK)
    held = [sum(end - MINUTE < at <= end for at in run.times) for end in run.times]
    assert max(held) == SIGN_INS_A_MINUTE  # a burst reaches the limit and never passes it
    assert len(run.times) == 300 and run.slept  # some were held, none was dropped


def test_a_person_is_signed_in_after_the_pacer(monkeypatch):
    done: list[str] = []

    def paced() -> None:
        done.append("pace")

    def account(*_args, **_want) -> SimpleNamespace:
        done.append("account")
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({"user_id": "u"}))

    def signed_in(*_args, **_want) -> tuple[int, dict]:
        done.append("sign in")
        return 200, {"access_token": "ams_new"}

    monkeypatch.setattr(support, "QA_DSN", "postgresql://ad_app@127.0.0.1:5432/agents_memory_qa")
    monkeypatch.setattr(support, "subprocess", SimpleNamespace(run=account))
    monkeypatch.setattr(support, "pace_sign_in", paced)
    monkeypatch.setattr(support, "forward", signed_in)
    assert support.person().token == "ams_new"
    assert done == ["account", "pace", "sign in"]


class Page:
    """What ``sign_in`` drives: its click on "Sign in" is the step that sends the request."""

    def __init__(self, done: list[str]) -> None:
        self.done = done

    def goto(self, where: str) -> None:
        pass

    def _control(self) -> SimpleNamespace:
        return SimpleNamespace(fill=lambda text: None, click=self._click)

    def _click(self) -> None:
        self.done.append("sign in")

    def get_by_label(self, label: str) -> SimpleNamespace:
        return self._control()

    def locator(self, what: str) -> SimpleNamespace:
        return self._control()

    def get_by_role(self, role: str, **want) -> SimpleNamespace:
        return self._control()


def test_a_token_and_a_browsers_sign_in_are_paced_first(monkeypatch):
    pytest.importorskip("playwright.sync_api")  # both helpers import it
    from tests.web import join_support
    from tests.web import test_shell_live as shell

    done: list[str] = []

    def paced() -> None:
        done.append("pace")

    def signed_in(*_args, **_want) -> tuple[int, dict]:
        done.append("sign in")
        return 200, {"access_token": "ams_new"}

    monkeypatch.setattr(shell, "PASSWORD", "throwaway")
    monkeypatch.setattr(shell, "pace_sign_in", paced)
    monkeypatch.setattr(join_support, "pace_sign_in", paced)
    monkeypatch.setattr(join_support, "forward", signed_in)
    shell.sign_in(Page(done), "http://127.0.0.1:8000", "a@example.test")
    old = support.Person("u", "a@example.test", "ams_old")
    assert join_support.token(old) == "ams_new"
    assert done == ["pace", "sign in", "pace", "sign in"]
