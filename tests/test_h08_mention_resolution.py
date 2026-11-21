"""H08 webhook mention-name resolution and safe routing."""

import json
import time

import pytest

pytest.importorskip("fastapi", reason="webhook mention routing needs fastapi")
from fastapi.testclient import TestClient

from agents_debate.core.message_gateway import MessageGateway
from agents_debate.providers.feishu_longpoll_client import FeishuLongPollClient
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.providers import feishu_longpoll_client
from agents_debate.server import webhook_server


@pytest.mark.parametrize(
    ("names", "expected_targets", "expected_interrupt_target"),
    [
        ([" Alice   Smith "], ["Bot_1"], "Bot_1"),
        (["中立者"], ["Bot_2"], "Bot_2"),
        ([" alice smith ", "中立者", "Alice Smith"], ["Bot_1", "Bot_2"], "Bot_1"),
        (["Unknown User"], [], None),
        ([" bOt_2 "], ["Bot_2"], "Bot_2"),
    ],
)
def test_webhook_resolves_known_names_and_never_routes_unknown_names(
    monkeypatch, names, expected_targets, expected_interrupt_target
):
    gateway = MessageGateway()
    monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
    manager = MultiFeishuBotManager(
        [{"app_id": "cli_test", "app_secret": "synthetic", "verification_token": "token"}]
    )
    bot = manager.get_bot("bot_0")
    assert bot is not None
    bot.receive_message = lambda _event: {
        "content": "please respond",
        "mentions": [{"user_name": name} for name in names],
        "sender_type": "user",
        "chat_id": "oc_test",
        "create_time": str(int(time.time() * 1000)),
    }
    client = TestClient(
        webhook_server.create_app(
            bot_manager=manager,
            bot_name_mapping={"Bot_1": "Alice Smith", "Bot_2": "中立者"},
            strict_bot_tokens=False,
        )
    )

    response = client.post(
        "/webhook/feishu/bot_0",
        json={
            "type": "im.message.receive_v1",
            "token": "token",
            "event": {"message": {"message_id": "h08-message"}},
        },
    )

    assert response.status_code == 200
    assert list(gateway.pending_messages) == expected_targets
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == expected_interrupt_target
    if expected_targets:
        assert all(gateway.has_pending_messages(name) for name in expected_targets)
    else:
        assert interrupt["message"] == "please respond"


@pytest.mark.parametrize(
    ("display_name", "target"), [("Alice Smith", "Bot_1"), ("中立者", "Bot_2")]
)
def test_raw_feishu_mention_payload_parses_and_routes_spaces_and_chinese(
    monkeypatch, display_name, target
):
    gateway = MessageGateway()
    monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
    manager = MultiFeishuBotManager(
        [{"app_id": "cli_raw", "app_secret": "synthetic", "verification_token": "token"}]
    )
    client = TestClient(
        webhook_server.create_app(
            bot_manager=manager,
            bot_name_mapping={"Bot_1": "Alice Smith", "Bot_2": "中立者"},
            strict_bot_tokens=False,
        )
    )
    response = client.post(
        "/webhook/feishu/bot_0",
        json={
            "type": "im.message.receive_v1",
            "token": "token",
            "event": {
                "sender": {"sender_id": {"open_id": "ou_user"}, "sender_type": "user"},
                "chat": {"chat_id": "oc_test"},
                "message": {
                    "message_id": f"raw-{target}",
                    "create_time": str(int(time.time() * 1000)),
                    "message_type": "text",
                    "content": json.dumps({"text": "please answer this"}),
                    "mentions": [{"id": "ou_mentioned", "key": "@_user_1", "name": display_name}],
                },
            },
        },
    )

    assert response.status_code == 200
    assert gateway.has_pending_messages(target)
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == target


def test_longpoll_rich_text_post_preserves_content_and_custom_target(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(feishu_longpoll_client, "get_message_gateway", lambda: gateway)
    client = FeishuLongPollClient(
        app_id="cli_rich_text",
        app_secret="synthetic",
        bot_name_mapping={"Researcher_Q": "研究员"},
    )

    client._handle_message(
        {
            "message_id": "rich-text-mention",
            "msg_type": "post",
            "body": {
                "content": json.dumps(
                    {
                        "title": "",
                        "content": [
                            [
                                {"tag": "text", "text": "请核实这个来源 "},
                                {"tag": "at", "user_id": "ou_researcher"},
                            ]
                        ],
                    },
                    ensure_ascii=False,
                )
            },
            "mentions": [{"id": "ou_researcher", "name": "研究员"}],
            "sender": {"sender_type": "user", "id": "ou_user"},
            "chat_id": "oc_synthetic",
        }
    )

    assert gateway.pending_messages["Researcher_Q"][0]["content"] == "请核实这个来源 @研究员"
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == "Researcher_Q"


def test_webhook_rich_text_post_preserves_content_and_custom_target(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(webhook_server, "get_message_gateway", lambda: gateway)
    manager = MultiFeishuBotManager(
        [{"app_id": "cli_post", "app_secret": "synthetic", "verification_token": "token"}]
    )
    client = TestClient(
        webhook_server.create_app(
            bot_manager=manager,
            bot_name_mapping={"Researcher_Q": "研究员"},
            strict_bot_tokens=False,
        )
    )
    response = client.post(
        "/webhook/feishu/bot_0",
        json={
            "type": "im.message.receive_v1",
            "token": "token",
            "event": {
                "sender": {
                    "sender_id": {"open_id": "ou_user"},
                    "sender_type": "user",
                },
                "chat": {"chat_id": "oc_test"},
                "message": {
                    "message_id": "post-rich-mention",
                    "create_time": str(int(time.time() * 1000)),
                    "message_type": "post",
                    "content": json.dumps(
                        {
                            "title": "",
                            "content": [
                                [
                                    {"tag": "text", "text": "请核实这个来源 "},
                                    {"tag": "at", "user_id": "ou_researcher"},
                                ]
                            ],
                        },
                        ensure_ascii=False,
                    ),
                    "mentions": [{"id": "ou_researcher", "name": "研究员"}],
                },
            },
        },
    )

    assert response.status_code == 200
    assert gateway.pending_messages["Researcher_Q"][0]["content"] == "请核实这个来源 @研究员"
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == "Researcher_Q"
