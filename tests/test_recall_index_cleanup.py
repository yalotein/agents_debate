"""The teardown of the recall-index case (WS-3, the whole-system review of waves L to N).

``tests/service/test_recall_index_live.py`` runs on the owner's stack alone (opt-in, ``tier2``),
and its teardown is what stands between that stack and what the case leaves: a team, its debates
and their lines in memory. The teardown gave up at its first refused delete, and a live runner
that offers ``claude_code`` claims the case's debates within a second, so a stop left one
``running`` and its delete answered 409 (``agents_debate/service/control.py``, ``debates.py``):
the team was never archived. Its logic is read here on a stand-in API, with no service, no DSN
and no platform: a claimed debate that its runner ends a few polls after the stop, a refused
delete, a refused archive and a debate that never ends. The case itself, on the owner's stack,
is the owner's run.
"""

from types import SimpleNamespace

import pytest

from agents_debate.service.debate_schema import LIVE
from tests.service.test_recall_index_live import END_SECONDS, POLL_EVERY, clean_up

WHO = SimpleNamespace(user_id="u-1", token="ams_" + "x" * 43)
TEAM = "team_1"
FIRST, SECOND = "d-1", "d-2"


class Api:
    """What AD's face answers the teardown. A debate ends at its stop when no runner holds it
    (``control.stop``); one a runner claimed (``claimed``) stays live until its runner sees the
    stop, ``holds`` polls later, unless it is in ``never``. A delete of a live debate answers 409,
    as the service does, and so does a delete of a debate in ``refuse``."""

    def __init__(self, statuses, holds=0, claimed=(), never=(), refuse=()):
        self.statuses = dict(statuses)
        self.claimed, self.never, self.refuse = set(claimed), set(never), set(refuse)
        self.holds = {debate: holds for debate in self.claimed}
        self.asked = []

    def path(self, method, path):
        self.asked.append((method, path))

    def post(
        self, path, headers=None
    ):  # ``.../debates/{id}/stop``: the debate is the second last part
        self.path("POST", path)
        debate = path.rsplit("/", 2)[-2]
        if self.statuses[debate] in LIVE and debate not in self.claimed:
            self.statuses[debate] = "stopped"
        return SimpleNamespace(status_code=200, text="")

    def get(self, path, headers=None):
        self.path("GET", path)
        debate = path.rsplit("/", 1)[-1]
        if debate in self.claimed and self.statuses[debate] in LIVE:
            self.holds[debate] -= 1
            if self.holds[debate] < 0 and debate not in self.never:
                self.statuses[debate] = "stopped"
        return SimpleNamespace(json=lambda: {"status": self.statuses[debate]})

    def delete(self, path, headers=None):
        self.path("DELETE", path)
        debate = path.rsplit("/", 1)[-1]
        live = self.statuses[debate] in LIVE
        code = 409 if live or debate in self.refuse else 204
        return SimpleNamespace(status_code=code, text="" if code == 204 else f"refused {debate}")

    def asked_for(self, method):
        """The debates asked by ``method``, in order."""
        return [path.rsplit("/", 2 if method == "POST" else 1)[-2 if method == "POST" else -1]
                for asked, path in self.asked if asked == method]  # fmt: skip


class Clock:
    """A clock the stand-in's polls move: each sleep is ``POLL_EVERY``."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        assert seconds == POLL_EVERY
        self.now += seconds
        assert self.now < 10 * END_SECONDS, "the teardown waited past ten times its bound"  # fmt: skip


def run(api, made=(FIRST, SECOND), archive=lambda: None):
    clean_up(api, WHO, TEAM, list(made), archive, clock=(clock := Clock()), sleep=clock.sleep)


def test_a_debate_a_runner_claimed_is_waited_for_until_it_ends_then_deleted():
    """The stop is asked first; a claimed debate stays ``running`` until its runner ends it, four
    polls here, and the delete is asked only then, so it answers 204 and not 409. A queued debate
    no runner holds ends at its stop and is read once."""
    api = Api({FIRST: "running", SECOND: "queued"}, holds=3, claimed={FIRST})
    run(api)
    assert api.asked_for("POST") == [FIRST, SECOND]
    assert api.asked_for("GET") == [FIRST] * 4 + [SECOND]
    assert api.asked_for("DELETE") == [FIRST, SECOND]


def test_a_refused_delete_leaves_the_other_debate_deleted_and_the_team_archived_and_is_raised_alone():
    """What the case's teardown did not do: stop at the first non-204 and never archive the team."""
    archived = []
    api = Api({FIRST: "stopped", SECOND: "stopped"}, refuse={FIRST})
    with pytest.raises(AssertionError) as raised:
        run(api, archive=lambda: archived.append(TEAM))
    assert api.asked_for("DELETE") == [FIRST, SECOND]
    assert archived == [TEAM]
    text = str(raised.value)
    assert "refused d-1" in text and "d-2" not in text, text  # the one that was left behind


def test_a_refused_archive_is_raised_with_what_else_was_left_in_one_failure():
    def away():
        raise ConnectionError("the platform is away")

    api = Api({FIRST: "stopped", SECOND: "stopped"})
    with pytest.raises(AssertionError, match="the platform is away"):
        run(api, archive=away)
    assert api.asked_for("DELETE") == [FIRST, SECOND]

    api = Api({FIRST: "stopped", SECOND: "stopped"}, refuse={SECOND})
    with pytest.raises(AssertionError) as raised:
        run(api, archive=away)
    said = str(raised.value)
    assert (
        "refused d-2" in said and "the platform is away" in said and said.count("left behind") == 1
    )


def test_a_debate_that_never_ends_is_waited_for_to_its_bound_and_left_named():
    """A runner that holds a debate and never sees the stop: the wait ends at ``END_SECONDS``, the
    delete is not asked (it would answer 409), and the failure names the debate and its status."""
    api = Api({FIRST: "running", SECOND: "stopped"}, claimed={FIRST}, never={FIRST})
    with pytest.raises(AssertionError) as raised:
        run(api)
    text = str(raised.value)
    assert f"after {END_SECONDS} s the debate {FIRST} is still running" in text, text
    assert api.asked_for("DELETE") == [SECOND]
    polls = api.asked_for("GET").count(FIRST)
    assert (
        POLL_EVERY * (polls - 1) <= END_SECONDS < POLL_EVERY * polls
    )  # the last poll at the bound


def test_a_paused_debate_a_runner_holds_is_waited_for_as_a_running_one():
    assert LIVE == ("queued", "running", "paused")
    api = Api({FIRST: "paused", SECOND: "paused"}, holds=1, claimed={FIRST, SECOND})
    run(api)
    assert api.asked_for("GET") == [FIRST, FIRST, SECOND, SECOND]
    assert api.asked_for("DELETE") == [FIRST, SECOND]
