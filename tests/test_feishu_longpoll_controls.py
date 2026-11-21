"""Long-poll transport parity for Feishu debate controls."""

import json
import threading
import time

from agents_debate import commands
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.providers import feishu_longpoll_client as longpoll


def _message(message_id: str, text: str, mentions=None):
    payload = {"text": text}
    if mentions:
        payload["mentions"] = mentions
    return {
        "message_id": message_id,
        "msg_type": "text",
        "body": {"content": json.dumps(payload)},
        "sender": {"sender_type": "user", "id": "user-open-id"},
        "chat_id": "oc_test",
        "create_time": str(int(time.time() * 1000)),
    }


def test_longpoll_pause_resume_and_stop_control_the_shared_gateway(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(longpoll, "get_message_gateway", lambda: gateway)
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)
    client = longpoll.FeishuLongPollClient("cli-test", "synthetic")

    client._handle_message(_message("pause-1", "/pause"))
    assert not gateway.pause_event.is_set()

    resumed = threading.Event()
    worker = threading.Thread(
        target=lambda: (gateway.wait_if_paused(poll_seconds=0.01), resumed.set()), daemon=True
    )
    worker.start()
    assert not resumed.wait(0.05), "pause command did not hold the debate worker"

    client._handle_message(_message("resume-1", "/resume continue from the current point"))
    assert resumed.wait(1), "resume command did not release the debate worker"
    interrupt = gateway.check_and_clear_interrupt()
    assert interrupt is not None
    assert interrupt["message"] == "continue from the current point"

    client._handle_message(_message("pause-2", "/pause"))
    stopped = {}
    stop_worker = threading.Thread(
        target=lambda: stopped.setdefault("result", gateway.wait_if_paused(poll_seconds=0.01)),
        daemon=True,
    )
    stop_worker.start()
    assert stop_worker.is_alive()
    client._handle_message(_message("stop-1", "/stop"))
    stop_worker.join(timeout=1)
    assert not stop_worker.is_alive()
    assert stopped["result"] is True
    assert gateway.stop_requested is True


def test_longpoll_bare_resume_releases_pause_without_adding_interrupt(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(longpoll, "get_message_gateway", lambda: gateway)
    monkeypatch.setattr(commands, "get_message_gateway", lambda: gateway)
    client = longpoll.FeishuLongPollClient("cli-test", "synthetic")

    client._handle_message(_message("pause-no-message", "/pause"))
    client._handle_message(_message("resume-no-message", "/resume"))

    assert gateway.pause_event.is_set()
    assert gateway.check_interrupt() is None


def test_multi_bot_longpoll_dispatches_same_command_message_once(monkeypatch):
    manager = longpoll.MultiFeishuLongPollClient(
        [
            {"app_id": "cli-one", "app_secret": "synthetic-one"},
            {"app_id": "cli-two", "app_secret": "synthetic-two"},
        ]
    )
    gateway = MessageGateway()
    monkeypatch.setattr(longpoll, "get_message_gateway", lambda: gateway)
    dispatched = []
    monkeypatch.setattr(commands, "handle_command", lambda value: dispatched.append(value) or True)

    event = _message("same-command-id", "/resume continue once")
    workers = [
        threading.Thread(target=client._handle_message, args=(event,)) for client in manager.clients
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=1)

    assert all(not worker.is_alive() for worker in workers)
    assert dispatched == ["/resume continue once"]
    assert manager.clients[0].processed_message_ids is manager.clients[1].processed_message_ids


def test_multi_bot_longpoll_starts_only_one_shared_history_reader(monkeypatch):
    manager = longpoll.MultiFeishuLongPollClient(
        [
            {"app_id": "cli-one", "app_secret": "synthetic-one"},
            {"app_id": "cli-two", "app_secret": "synthetic-two"},
        ]
    )
    started = []

    class FakeThread:
        def __init__(self, *, target, args, daemon):
            self.target = target
            self.args = args

        def start(self):
            started.append(self.target)

    monkeypatch.setattr(longpoll.threading, "Thread", FakeThread)
    manager.start_polling_all("test-chat", poll_interval=1)

    assert started == [manager.clients[0].start_polling]
    assert len(manager.threads) == 1


def test_longpoll_mention_routes_to_the_mapped_live_agent(monkeypatch):
    gateway = MessageGateway()
    gateway.current_speaker = "Bot_1"
    monkeypatch.setattr(longpoll, "get_message_gateway", lambda: gateway)
    client = longpoll.FeishuLongPollClient(
        "cli-test",
        "synthetic",
        bot_name_mapping={"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"},
    )

    client._handle_message(
        _message(
            "mention-1",
            "Please address this point",
            [{"id": "bot-2-open-id", "name": "中立者"}],
        )
    )

    assert gateway.has_pending_messages("Bot_3")
    interrupt = gateway.check_and_clear_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == "Bot_3"


def test_longpoll_routes_actual_neutral_app_name_to_its_configured_slot(monkeypatch):
    gateway = MessageGateway()
    gateway.current_speaker = "Bot_1"
    monkeypatch.setattr(longpoll, "get_message_gateway", lambda: gateway)
    client = longpoll.FeishuLongPollClient(
        "cli-test",
        "synthetic",
        bot_name_mapping={"Bot_1": "反对者", "Bot_2": "中立者", "Bot_3": "支持者"},
    )

    client._handle_message(
        _message(
            "identity-aware-mention", "Please respond", [{"id": "neutral-id", "name": "中立者"}]
        )
    )

    interrupt = gateway.check_interrupt()
    assert interrupt is not None
    assert interrupt["target_agent"] == "Bot_2"
    assert gateway.has_pending_messages("Bot_2")
    assert not gateway.has_pending_messages("Bot_3")


def test_longpoll_ignores_other_chats_and_stale_messages_like_the_webhook(monkeypatch):
    gateway = MessageGateway()
    monkeypatch.setattr(longpoll, "get_message_gateway", lambda: gateway)
    client = longpoll.FeishuLongPollClient("cli-test", "synthetic")

    client._handle_message({**_message("other-chat", "steer"), "chat_id": "oc_other"})
    client._handle_message({**_message("replayed", "steer"), "create_time": "1000"})
    client._handle_message({**_message("no-time", "steer"), "create_time": None})
    assert gateway.check_interrupt() is None

    monkeypatch.delenv("FEISHU_GROUP_CHAT_ID")  # no configured group trusts no chat
    client._handle_message(_message("unconfigured", "steer"))
    assert gateway.check_interrupt() is None

    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")
    client._handle_message(_message("fresh", "steer"))
    assert gateway.check_interrupt()["message"] == "steer"
