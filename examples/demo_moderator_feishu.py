"""Send an explicitly confirmed moderator test message to Feishu."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

TEST_MESSAGE = """🎯 === Debate Test ===

This is a moderator connectivity test.

Participants:
- Bot_1 (Proponent)
- Bot_2 (Opponent)
- Bot_3 (Neutral)

If you can see this message, the moderator can send to this Feishu group."""


def main(argv=None) -> int:
    """Send the moderator test only after explicit confirmation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-send",
        action="store_true",
        help="authorize one moderator test message in the configured Feishu group",
    )
    args = parser.parse_args(argv)
    if not args.confirm_send:
        print("No message sent. Re-run with --confirm-send to authorize one test message.")
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    if not os.getenv("FEISHU_GROUP_CHAT_ID"):
        print("Missing required environment variable: FEISHU_GROUP_CHAT_ID")
        return 2

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from agents_debate.nodes.moderator_node import ModeratorNode
    from agents_debate.providers.feishu_provider import MultiFeishuBotManager

    try:
        bot_manager = MultiFeishuBotManager.from_env()
        if not bot_manager.get_all_bots():
            print("No Feishu bots are configured.")
            return 2

        moderator = ModeratorNode(
            llm_client=None,
            feishu_chat_id=os.environ["FEISHU_GROUP_CHAT_ID"],
            feishu_bot_manager=bot_manager,
        )
        moderator._send_to_feishu(TEST_MESSAGE)
    except Exception as exc:
        print(f"Moderator send failed ({type(exc).__name__}).")
        return 1

    print("Moderator test message sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
