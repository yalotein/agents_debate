"""``system.doctor`` reports the Feishu bridge (design 33 section 7.15, ruling 35 B10) by its channel
and its mode, and says nothing about the bridge's settings: the debate server never holds them
(design 50 section 3.3), so reading its own environment would only invite them into the report.
The Integrations page therefore rests its verdict on the sender bindings alone."""

from agents_debate.bridges import FEISHU
from agents_debate.service import doctor


def test_the_report_says_nothing_about_the_bridge_settings_whatever_this_process_holds(
    monkeypatch,
):
    value = "a-throwaway-value-nobody-may-see"
    for name in FEISHU:
        monkeypatch.setenv(name, value)
    status = doctor.bridge_status()
    assert status.model_dump() == {"channels": ["feishu"], "mode": "api_client"}
    assert value not in status.model_dump_json() and FEISHU[0] not in status.model_dump_json()
