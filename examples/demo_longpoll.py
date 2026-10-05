"""Test Feishu Long Poll Client

This script tests the long polling functionality without running a full debate.
"""

import os
import sys
import time
from dotenv import load_dotenv

load_dotenv()

from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient


def test_longpoll():
    """Test long poll client by monitoring a chat"""

    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        print("Please set it in your .env file")
        return

    # Bot 名称映射
    bot_name_mapping = {
        "Bot_1": "支持者",
        "Bot_2": "反对者",
        "Bot_3": "中立者"
    }

    # Create long poll client
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("Error: No Feishu bots configured for long poll")
        print("Please check your .env file for FEISHU_APP_ID_1, FEISHU_APP_SECRET_1, etc.")
        return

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


if __name__ == "__main__":
    test_longpoll()
