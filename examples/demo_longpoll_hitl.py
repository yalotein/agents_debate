#!/usr/bin/env python3
"""Test Feishu Long Poll mode for @mention detection

This uses long polling instead of webhook, which doesn't require a public server.
"""

import argparse
import os
import sys


def test_longpoll_mention_detection():
    """Test @mention detection using long poll mode"""

    print("=== Feishu Long Poll @Mention Test ===\n")

    # Check environment
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
    if not chat_id:
        print("❌ Error: FEISHU_GROUP_CHAT_ID not set in .env")
        print("   Please set it to your Feishu group chat ID")
        return 2

    print(f"✅ Group Chat ID: {chat_id}")

    # Check bot configs
    bot_count = sum(1 for i in range(1, 5) if os.getenv(f"FEISHU_APP_ID_{i}"))
    print(f"✅ Found {bot_count} Feishu bot(s) configured")

    if bot_count == 0:
        print("❌ No Feishu bots configured. Please set FEISHU_APP_ID_1, etc.")
        return 2

    # Bot name mapping
    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}
    print(f"✅ Bot name mapping: {bot_name_mapping}")

    print("\n=== Starting Long Poll Client ===\n")

    try:
        from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient

        # Create long poll client
        longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

        if not longpoll_client.clients:
            print("❌ Failed to initialize long poll clients")
            return 1

        print(f"✅ Initialized {len(longpoll_client.clients)} long poll client(s)")

        # Start polling
        print(f"\n⏳ Starting long poll for chat: {chat_id}")
        print("Polling interval: 3 seconds")
        print("\n📝 Instructions:")
        print("1. Go to your Feishu group")
        print("2. Send a message like: @支持者 你好")
        print("3. Watch for detection output below")
        print("\n⏸️  Press Ctrl+C to stop\n")

        print("─" * 50)
        print("Waiting for @mention events...")
        print("─" * 50 + "\n")

        # Start polling (this will block)
        longpoll_client.start_polling_all(chat_id=chat_id, poll_interval=3)

    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("   Make sure feishu_longpoll_client is available")
        return 1
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback

        traceback.print_exc()
        return 1


def main(argv=None):
    """Main entry point"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize Feishu long-poll activity"
    )
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        print(
            "No Feishu connection started. Re-run with --confirm-live to authorize live activity."
        )
        return 2

    from dotenv import load_dotenv

    load_dotenv()
    print("""
╔══════════════════════════════════════════════════════════════╗
║           Feishu Long Poll @Mention Test                    ║
╚══════════════════════════════════════════════════════════════╝

This test uses Long Poll mode to detect @mentions from Feishu.
Unlike webhook mode, this doesn't require a public server.

The client will:
1. Connect to Feishu servers
2. Poll for new messages every 3 seconds
3. Parse @mentions from received messages
4. Display detection results

""")

    try:
        result = test_longpoll_mention_detection()
    except KeyboardInterrupt:
        print("\n\n⏹️  Test stopped by user")
        return 0
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback

        traceback.print_exc()
        return 1
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
