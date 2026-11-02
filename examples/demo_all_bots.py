"""Send one test message from each configured Feishu bot."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def main(argv=None) -> int:
    """Send test messages only after explicit confirmation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-send",
        action="store_true",
        help="authorize sending one test message from each configured bot",
    )
    args = parser.parse_args(argv)
    if not args.confirm_send:
        print("No message sent. Re-run with --confirm-send to authorize the test messages.")
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
    bot_configs = [
        (index, os.getenv(f"FEISHU_APP_ID_{index}"), os.getenv(f"FEISHU_APP_SECRET_{index}"))
        for index in range(1, 4)
    ]
    bot_configs = [
        (index, app_id, secret) for index, app_id, secret in bot_configs if app_id and secret
    ]
    if not chat_id or not bot_configs:
        missing = []
        if not chat_id:
            missing.append("FEISHU_GROUP_CHAT_ID")
        if not bot_configs:
            missing.append("FEISHU_APP_ID_n / FEISHU_APP_SECRET_n (n=1..3)")
        print(f"Missing required configuration: {', '.join(missing)}")
        return 2

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from agents_debate.providers.feishu_provider import FeishuBotProvider

    failed = 0
    for index, app_id, app_secret in bot_configs:
        bot = FeishuBotProvider(app_id=app_id, app_secret=app_secret)
        try:
            bot.send_message(
                chat_id=chat_id,
                content=f"This is an explicitly requested connectivity test from bot {index}.",
                msg_type="text",
            )
            print(f"Bot {index}: message sent.")
        except Exception as exc:
            failed += 1
            print(f"Bot {index}: send failed ({type(exc).__name__}).")

    if failed:
        print(f"{failed} of {len(bot_configs)} configured bot(s) failed.")
        return 1
    print(f"All {len(bot_configs)} configured bot(s) sent a message.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
