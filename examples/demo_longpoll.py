"""Test Feishu Long Poll Client

This script tests the long polling functionality without running a full debate.
"""

import argparse
import os
from dotenv import load_dotenv


def test_longpoll(argv: list[str] | None = None) -> int:
    """Test long poll client by monitoring a chat"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize polling the Feishu group"
    )
    if not parser.parse_args(argv).confirm_live:
        print("No Feishu polling started. Re-run with --confirm-live to authorize group reads.")
        return 2

    load_dotenv()

    from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient

    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        print("Please set it in your .env file")
        return 2

    # Bot 名称映射
    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}

    # Create long poll client
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("Error: No Feishu bots configured for long poll")
        print("Please check your .env file for FEISHU_APP_ID_1, FEISHU_APP_SECRET_1, etc.")
        return 2

    print(f"✓ Initialized {len(longpoll_client.clients)} Feishu long poll clients")
    print(f"✓ Monitoring chat: {chat_id}")
    print("\nStarting long poll...")
    print("Send a message to the group to test!")
    print("Press Ctrl+C to stop\n")

    # Start polling in main thread
    try:
        # Just test the first client
        client = longpoll_client.clients[0]
        client.start_polling(chat_id, poll_interval=3)

    except KeyboardInterrupt:
        print("\n\nStopping...")
        client.stop()
        print("Stopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(test_longpoll())
