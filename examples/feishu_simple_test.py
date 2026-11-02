"""Send an explicitly confirmed Feishu test message."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def main(argv=None) -> int:
    """Send one group message only with the explicit --confirm-send flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-send",
        action="store_true",
        help="confirm that a test message will be sent to the configured group",
    )
    args = parser.parse_args(argv)

    if not args.confirm_send:
        print("No message sent. Re-run with --confirm-send to authorize one test message.")
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    required = ("FEISHU_APP_ID_1", "FEISHU_APP_SECRET_1", "FEISHU_GROUP_CHAT_ID")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        print(f"Missing required environment variables: {', '.join(missing)}")
        return 2

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from agents_debate.providers.feishu_provider import FeishuBotProvider

    bot = FeishuBotProvider(
        app_id=os.environ["FEISHU_APP_ID_1"], app_secret=os.environ["FEISHU_APP_SECRET_1"]
    )
    try:
        bot.send_message(
            chat_id=os.environ["FEISHU_GROUP_CHAT_ID"],
            content="Hello! This is an explicitly requested Feishu connectivity test.",
            msg_type="text",
        )
    except Exception as exc:
        print(f"Feishu send failed: {type(exc).__name__}")
        return 1

    print("Test message sent successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
