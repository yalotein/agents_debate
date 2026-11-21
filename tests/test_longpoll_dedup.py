"""Longpoll message dedup must evict the OLDEST ids.

The old trim did set(list(ids)[-500:]): a set iterates in hash order, so
the "last 500" were arbitrary and a just-processed message could be
evicted and processed again (duplicate interrupt).
"""

import logging
import json
import time

from agents_debate.providers.feishu_longpoll_client import (
    DEFAULT_BOT_NAME_MAPPING,
    FeishuLongPollClient,
)
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.providers import feishu_longpoll_client

LONGPOLL_LOGGER = "agents_debate.providers.feishu_longpoll_client"


def make_client():
    return FeishuLongPollClient(app_id="cli_x", app_secret="s")


def feed(client, n):
    for i in range(n):
        # Minimal shape: dedup marking happens before any parsing, and
        # later parse errors are swallowed by _handle_message itself.
        client._handle_message({"message_id": f"m{i}"})


def test_trim_keeps_the_most_recent_ids():
    client = make_client()
    feed(client, 1200)
    assert len(client.processed_message_ids) <= 1000
    for i in (1199, 1198, 1100):  # recent ids must survive the trim
        assert f"m{i}" in client.processed_message_ids, f"m{i} evicted"
    for i in (0, 1):  # oldest ids must go
        assert f"m{i}" not in client.processed_message_ids


def test_duplicate_arriving_twice_is_processed_once(caplog):
    client = make_client()
    # A privacy-safe event marker may be logged, but payloads are never logged.
    with caplog.at_level(logging.DEBUG, logger=LONGPOLL_LOGGER):
        client._handle_message({"message_id": "dup"})
        # Second delivery must be dropped before any handler side effects:
        # after the first call the message was already marked, so the second
        # returns at the dedup guard and must not log the raw dump again.
        client._handle_message({"message_id": "dup"})
    assert caplog.text.count("Received Feishu message") == 1


def test_poll_processes_history_oldest_first(monkeypatch):
    client = make_client()
    processed = []
    newest_first = [
        {"message_id": "newer", "create_time": "200"},
        {"message_id": "older", "create_time": "100"},
    ]
    monkeypatch.setattr(
        client, "_get_message_history", lambda _chat_id, _start_time=None: newest_first
    )

    def record(message):
        processed.append(message["message_id"])
        if len(processed) == 2:
            client.running = False

    monkeypatch.setattr(client, "_handle_message", record)
    monkeypatch.setattr(feishu_longpoll_client.time, "sleep", lambda _seconds: None)

    client.start_polling("chat-test", poll_interval=0, ignore_history=False)

    assert processed == ["older", "newer"]


def test_longpoll_ignores_bot_messages_to_prevent_feedback_loop(monkeypatch):
    delivered = []
    gateway = MessageGateway()
    monkeypatch.setattr(
        gateway,
        "request_interrupt",
        lambda message, *args, **kwargs: delivered.append(message),
    )
    monkeypatch.setattr(feishu_longpoll_client, "get_message_gateway", lambda: gateway)
    client = make_client()

    bot_message = {
        "message_id": "bot-echo",
        "msg_type": "text",
        "body": {"content": json.dumps({"text": "bot's own reply"})},
        "sender": {"sender_type": "app"},
    }
    user_message = {
        "message_id": "user-message",
        "msg_type": "text",
        "body": {"content": json.dumps({"text": "human follow-up"})},
        "sender": {"sender_type": "user"},
        "chat_id": "oc_test",
        "create_time": str(int(time.time() * 1000)),
    }

    client._handle_message(bot_message)
    assert delivered == []
    client._handle_message(user_message)
    assert delivered == ["human follow-up"]


def test_longpoll_routes_four_custom_bot_names_without_legacy_role_targets(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(feishu_longpoll_client, "get_message_gateway", lambda: gateway)
    client = FeishuLongPollClient(
        app_id="cli_custom",
        app_secret="synthetic",
        bot_name_mapping={
            "Advocate_X": "支持者",
            "Critic_Y": "反对者",
            "Neutral_Z": "中立者",
            "Analyst_Q": "研究员",
        },
    )

    client._handle_message(
        {
            "message_id": "custom-four-bot-mention",
            "msg_type": "text",
            "body": {"content": json.dumps({"text": "@支持者 and @研究员 please respond"})},
            "sender": {"sender_type": "user", "id": "ou_user"},
            "chat_id": "oc_test",
            "create_time": str(int(time.time() * 1000)),
        }
    )

    assert gateway.pending_messages.keys() == {"Advocate_X", "Analyst_Q"}
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == "Advocate_X"
    assert "Bot_1" not in gateway.pending_messages
    assert "Bot_3" not in gateway.pending_messages


def test_longpoll_default_fourth_bot_alias_routes_to_bot_four(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(feishu_longpoll_client, "get_message_gateway", lambda: gateway)
    client = FeishuLongPollClient(
        app_id="cli_default_fourth_bot",
        app_secret="synthetic",
        bot_name_mapping=DEFAULT_BOT_NAME_MAPPING,
    )

    client._handle_message(
        {
            "message_id": "default-fourth-bot-mention",
            "msg_type": "text",
            "body": {"content": json.dumps({"text": "@研究员 请核查这个观点"})},
            "sender": {"sender_type": "user", "id": "ou_user"},
            "chat_id": "oc_test",
            "create_time": str(int(time.time() * 1000)),
        }
    )

    assert gateway.pending_messages.keys() == {"Bot_4"}
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == "Bot_4"


def test_longpoll_does_not_route_unknown_name_as_an_agent(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(feishu_longpoll_client, "get_message_gateway", lambda: gateway)
    client = FeishuLongPollClient(
        app_id="cli_custom",
        app_secret="synthetic",
        bot_name_mapping={"Advocate_X": "支持者", "Analyst_Q": "研究员"},
    )

    client._handle_message(
        {
            "message_id": "unknown-mentioned-person",
            "msg_type": "text",
            "body": {"content": json.dumps({"text": "@不存在的人，请看一下"})},
            "sender": {"sender_type": "user", "id": "ou_user"},
            "chat_id": "oc_test",
            "create_time": str(int(time.time() * 1000)),
        }
    )

    assert gateway.pending_messages == {}
    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] is None
    assert interrupt["message"] == "@不存在的人，请看一下"
