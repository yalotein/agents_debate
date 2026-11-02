"""Script to get Feishu group Chat ID"""

import argparse
import os
import sys

from dotenv import load_dotenv


def get_chat_id(argv: list[str] | None = None) -> int:
    """Get the list of groups the bot has joined via Feishu API"""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true", help="Authorize Feishu API reads")
    if not parser.parse_args(argv).confirm_live:
        print("No Feishu API request sent. Re-run with --confirm-live to authorize reads.")
        return 2

    load_dotenv()
    # Support direct execution from a source checkout without mutating importers.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    print("=" * 60)
    print("Get Feishu Group Chat ID")
    print("=" * 60)
    print()

    # Get access token
    app_id = os.getenv("FEISHU_APP_ID_1")
    app_secret = os.getenv("FEISHU_APP_SECRET_1")

    if not app_id or app_secret == "your_bot1_app_secret_here":
        print("❌ Please configure FEISHU_APP_ID_1 and FEISHU_APP_SECRET_1 in .env first")
        return 2

    try:
        import requests

        # Get tenant_access_token
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {"app_id": app_id, "app_secret": app_secret}
        resp = requests.post(url, json=payload)
        data = resp.json()

        if data.get("code") != 0:
            print(f"❌ Failed to get token: {data.get('msg')}")
            return

        token = data.get("tenant_access_token")

        # Get list of groups the bot has joined
        # Using API: Get list of groups the bot has joined
        url = "https://open.feishu.cn/open-apis/im/v1/chats"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        params = {"user_id_type": "open_id", "page_size": 50}

        resp = requests.get(url, headers=headers, params=params)
        data = resp.json()

        if data.get("code") != 0:
            print(f"❌ Failed to get group list: {data.get('msg')}")
            print()
            print("Possible reasons:")
            print("- Bot has not joined any group")
            print("- Bot does not have permission to get group list")
            return

        groups = data.get("data", {}).get("items", [])

        if not groups:
            print("❌ Bot has not joined any group chat")
            print()
            print("Please add this bot as a member to a Feishu group first")
            return

        print(f"✅ Found {len(groups)} group(s):")
        print()

        for i, group in enumerate(groups, 1):
            chat_id = group.get("chat_id")
            name = group.get("name") or group.get("description") or "Unnamed Group"
            chat_type = group.get("chat_type", "unknown")

            print(f"{i}. [{name}]")
            print(f"   Chat ID: {chat_id}")
            print(f"   Type: {chat_type}")
            print()

        print("=" * 60)
        print("Please copy the Chat ID displayed above to the GROUP_CHAT_ID in .env file")
        print("=" * 60)

    except ImportError:
        print("❌ Please install requests first: pip install requests")
        return 2
    except Exception as e:
        print(f"❌ An error occurred: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(get_chat_id())
