"""``system.doctor`` reports the Feishu bridge (design 33 section 7.15, ruling 35 B10): whether this
server's own environment holds each setting the bridge needs, presence only. The Integrations page
draws its checks from it, so no value may ever be in the report."""

from agents_debate.bridges import FEISHU
from agents_debate.service import doctor


def test_bridge_settings_are_reported_by_presence_only():
    env = {"FEISHU_APP_ID": "cli_throwaway", "FEISHU_APP_SECRET": "   ", "FEISHU_ENCRYPT_KEY": "k"}
    status = doctor.bridge_status(env)
    assert status.channels == ["feishu"] and status.mode == "api_client"
    assert [(setting.name, setting.set) for setting in status.settings] == [
        ("FEISHU_APP_ID", True),
        ("FEISHU_APP_SECRET", False),  # spaces only: missing, as the bridge counts it
        ("FEISHU_VERIFICATION_TOKEN", False),
        ("FEISHU_ENCRYPT_KEY", True),
        ("FEISHU_GROUP_CHAT_ID", False),
    ]
    assert [setting.name for setting in status.settings] == list(FEISHU)


def test_no_bridge_setting_value_is_ever_in_the_report():
    value = "a-throwaway-value-nobody-may-see"
    status = doctor.bridge_status({name: value for name in FEISHU})
    assert all(setting.set for setting in status.settings)
    assert value not in status.model_dump_json()
    assert value not in repr(status)


def test_bridge_settings_read_the_process_environment_by_default(monkeypatch):
    for name in FEISHU:
        monkeypatch.delenv(name, raising=False)
    assert not any(setting.set for setting in doctor.bridge_status().settings)
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_throwaway")
    assert [s.name for s in doctor.bridge_status().settings if s.set] == ["FEISHU_GROUP_CHAT_ID"]
