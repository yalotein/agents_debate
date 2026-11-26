"""No runner offers Codex, so the service refuses its seat (R1 lenses:TRUTH-1, CRITIC-2).

There is no Codex read canary (D6, ruling F35): the runner refuses the kind, and no runner will
ever claim a debate that holds a Codex seat. The API used to accept the seat when
``AD_ENABLE_CODEX=1`` was set in the server's environment, and the debate then waited in the
queue until someone stopped it; the doctor said the kind was on. The variable is the in-process
``CodexProvider``'s own switch and opens nothing in the service.
"""

import pytest

from agents_debate import db
from agents_debate.errors import ApiError
from agents_debate.service import debates, doctor
from agents_debate.service.debates import Seat

CODEX = Seat(name="Cx", stance="support", kind="codex")
HUMAN = Seat(name="Ana", stance="oppose", kind="human")


@pytest.mark.parametrize("switch", ["1", "", None])
def test_a_codex_seat_is_refused_whatever_the_switch_says(monkeypatch, switch):
    if switch is None:
        monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    else:
        monkeypatch.setenv("AD_ENABLE_CODEX", switch)

    with pytest.raises(ApiError) as refused:
        debates._refuse_kinds([CODEX, HUMAN])

    assert refused.value.code == "NO_RUNNER_FOR_KIND" and refused.value.status == 503
    assert refused.value.details == {"kind": "codex"}
    debates._refuse_kinds([Seat(name="Bo", stance="support", kind="claude_code"), HUMAN])
    debates._refuse_kinds(None)


@pytest.mark.parametrize("switch", ["1", None])
def test_the_doctor_never_says_codex_is_on(monkeypatch, switch):
    def no_store():
        raise ApiError("STORE_UNAVAILABLE")

    monkeypatch.setattr(db, "connect", no_store)  # no store: no runner is seen
    monkeypatch.delenv("AD_SECRET_KEY", raising=False)
    if switch is None:
        monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    else:
        monkeypatch.setenv("AD_ENABLE_CODEX", switch)

    runners = doctor.runners_status()

    assert runners.by_kind["codex"].enabled is False
    assert runners.by_kind["claude_code"].enabled is True
