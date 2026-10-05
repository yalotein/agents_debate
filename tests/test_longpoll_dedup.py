"""Longpoll message dedup must evict the OLDEST ids.

The old trim did set(list(ids)[-500:]): a set iterates in hash order, so
the "last 500" were arbitrary and a just-processed message could be
evicted and processed again (duplicate interrupt).
"""

import logging

from agents_debate.providers.feishu_longpoll_client import FeishuLongPollClient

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
    # The raw-message debug line must come through logging at DEBUG (the
    # old print went to stdout); observing it via caplog also proves the
    # DEBATE_DEBUG=1 gate exposes the same output.
    with caplog.at_level(logging.DEBUG, logger=LONGPOLL_LOGGER):
        client._handle_message({"message_id": "dup"})
        # Second delivery must be dropped before any handler side effects:
        # after the first call the message was already marked, so the second
        # returns at the dedup guard and must not log the raw dump again.
        client._handle_message({"message_id": "dup"})
    assert caplog.text.count("Raw message keys") == 1
