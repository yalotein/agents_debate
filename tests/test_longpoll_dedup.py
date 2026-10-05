"""Longpoll message dedup must evict the OLDEST ids.

The old trim did set(list(ids)[-500:]): a set iterates in hash order, so
the "last 500" were arbitrary and a just-processed message could be
evicted and processed again (duplicate interrupt).
"""

from agents_debate.providers.feishu_longpoll_client import FeishuLongPollClient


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


def test_duplicate_arriving_twice_is_processed_once(capsys):
    client = make_client()
    client._handle_message({"message_id": "dup"})
    # Second delivery must be dropped before any handler side effects:
    # after the first call the message was already marked, so the second
    # returns at the dedup guard. We observe it via the debug print the
    # first call produces (raw message keys) being absent the second time.
    client._handle_message({"message_id": "dup"})
    out = capsys.readouterr().out
    assert out.count("Raw message keys") <= 1
