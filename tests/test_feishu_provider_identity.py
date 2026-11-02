"""Feishu bot identity lookup used to align role labels with app credentials."""

from agents_debate.providers import feishu_provider


class _Response:
    status_code = 200

    def raise_for_status(self):
        return None

    @staticmethod
    def json():
        return {"code": 0, "bot": {"app_name": "中立者"}}


def test_get_bot_display_name_uses_authenticated_bot_info(monkeypatch):
    bot = feishu_provider.FeishuBotProvider(app_id="cli-test", app_secret="synthetic")
    monkeypatch.setattr(bot, "_get_access_token", lambda: "synthetic-token")
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return _Response()

    monkeypatch.setattr(feishu_provider.requests, "get", fake_get)

    assert bot.get_bot_display_name() == "中立者"
    assert calls[0][0].endswith("/bot/v3/info")
    assert calls[0][1]["headers"]["Authorization"] == "Bearer synthetic-token"
    assert calls[0][1]["timeout"] == (5, 15)
