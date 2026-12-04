"""The service takes a Codex seat only while a runner whose Codex read canary printed REFUSED
is live (wave L row L.5; I-082; rulings F35 and F98). Gate tier 2 only: a real store, a runner
as an operator starts it, and a fake ``codex`` on its PATH.

The runner offers ``codex`` only with ``AD_ENABLE_CODEX=1`` and when that canary printed REFUSED
on its host; the service, which holds no CLI login, reads that verdict from the kinds the live
runners publish. So with a CLI that cannot conclude the runner exits 1 and the seat is refused,
and with one whose debater cannot read outside its folder the runner offers the kind and the
seat is taken. A row stays seen for the doctor's window (60 s) after its runner stops, so each
test of this file ages the codex rows at its end: no later test of the run meets a codex runner
that is gone.
"""

import pytest

from agents_debate.errors import ApiError
from agents_debate.service import debates, doctor
from agents_debate.service.debates import Seat
from tests.runner.support import fake_cli, start_runner, wait_until
from tests.store.support import connect
from tests.test_codex_canary import fake_codex
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

CODEX = Seat(name="Cx", stance="support", kind="codex")


@pytest.fixture(autouse=True)
def no_codex_runner_outlives_its_test():
    yield
    with connect("owner") as conn:  # committed on exit: the throwaway superuser, not a role
        conn.execute(
            "UPDATE agents_debate.runners SET last_seen_at = now() - interval '1 day'"
            " WHERE 'codex' = ANY(kinds)"
        )


def test_a_runner_without_the_switch_offers_no_codex_though_its_canary_would_be_refused(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    bin_dir = fake_cli(tmp_path, seconds=0)  # Claude's, for the runner's other canary
    fake_codex(tmp_path, monkeypatch, "is_refused")
    log = tmp_path / "runner.log"

    off = start_runner(bin_dir, log, kinds="claude_code,codex")
    try:
        assert off.wait(timeout=120) == 2, log.read_text()
    finally:
        off.kill()

    assert "runner: error: Codex is not offered" in log.read_text()
    assert doctor.kind_offered("codex") is False


def test_the_service_reads_the_codex_canary_s_verdict_from_a_live_runner(tmp_path, monkeypatch):
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    bin_dir = fake_cli(tmp_path, seconds=0)
    log = tmp_path / "runner.log"

    fake_codex(tmp_path, monkeypatch, "not_logged_in")
    inconclusive = start_runner(bin_dir, log, kinds="claude_code,codex")
    try:
        assert inconclusive.wait(timeout=120) == 1, log.read_text()
    finally:
        inconclusive.kill()
    report = log.read_text()
    assert "INCONCLUSIVE" in report and "the read canary was not refused for codex" in report
    assert doctor.kind_offered("codex") is False
    with pytest.raises(ApiError) as refused:
        debates._refuse_kinds([CODEX])
    assert refused.value.code == "NO_RUNNER_FOR_KIND"

    # The host holds now (or the CLI was logged in): an operator starts a runner again.
    fake_codex(tmp_path, monkeypatch, "is_refused")
    runner = start_runner(bin_dir, log, kinds="claude_code,codex")
    try:
        wait_until(lambda: doctor.kind_offered("codex"), 120, "a live runner that offers codex")
        runners = doctor.runners_status()
        debates._refuse_kinds([CODEX])  # taken while the runner is live: its canary printed REFUSED
    finally:
        runner.terminate()
        runner.wait(timeout=60)
    assert runners.by_kind["codex"].enabled is True and runners.by_kind["codex"].online >= 1
