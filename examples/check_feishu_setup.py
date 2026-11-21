"""Check Feishu App Setup

This script validates your Feishu app configuration and permissions.
"""

import argparse
import os

import requests
from dotenv import load_dotenv


def check_access_token(app_id, app_secret):
    """Check if we can get an access token"""
    token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    payload = {"app_id": app_id, "app_secret": app_secret}

    response = requests.post(token_url, json=payload)
    data = response.json()

    if data.get("code") == 0:
        return data.get("tenant_access_token")
    else:
        print(f"❌ Failed to get access token: {data.get('msg')}")
        return None


def check_permissions(access_token, app_id, chat_id=None):
    """Check if the app has required permissions"""
    if not chat_id:
        print("⚠️  No FEISHU_GROUP_CHAT_ID set, skipping message permission check")
        return True

    # Try to get message history
    msg_url = "https://open.feishu.cn/open-apis/im/v1/messages"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    params = {"container_id_type": "chat", "container_id": chat_id, "page_size": 1}

    response = requests.get(msg_url, headers=headers, params=params)
    data = response.json()

    if data.get("code") == 0:
        print("✅ Has im:message:group_msg permission (can read group messages)")
        return True
    elif data.get("code") == 230027:
        print("❌ Missing im:message:group_msg permission")
        print("   Please add this permission in Feishu developer console:")
        print(f"   https://open.feishu.cn/app/{app_id}/app/config/permission")
        return False
    else:
        print(f"⚠️  Unexpected error checking permissions: {data.get('msg')}")
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize Feishu setup API checks"
    )
    if not parser.parse_args(argv).confirm_live:
        print("No Feishu API request sent. Re-run with --confirm-live to authorize checks.")
        return 2

    load_dotenv()
    print("=" * 60)
    print("Feishu App Setup Checker")
    print("=" * 60)

    # Check environment variables
    print("\n📋 Checking environment variables...")

    app_id = os.getenv("FEISHU_APP_ID_1")
    app_secret = os.getenv("FEISHU_APP_SECRET_1")
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not app_id:
        print("❌ FEISHU_APP_ID_1 not set")
        return 2
    else:
        print(f"✅ FEISHU_APP_ID_1: {app_id}")

    if not app_secret:
        print("❌ FEISHU_APP_SECRET_1 not set")
        return 2
    else:
        print(f"✅ FEISHU_APP_SECRET_1: {'*' * 20}")

    if chat_id:
        print(f"✅ FEISHU_GROUP_CHAT_ID: {chat_id}")
    else:
        print(
            "⚠️  FEISHU_GROUP_CHAT_ID not set (required: the webhook refuses every message without it)"
        )

    # Check access token
    print("\n🔐 Checking access token...")
    access_token = check_access_token(app_id, app_secret)
    if not access_token:
        return 1
    print("✅ Can get access token")

    # Check permissions
    print("\n🔑 Checking permissions...")
    has_permissions = check_permissions(access_token, app_id, chat_id)

    # Summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)

    if has_permissions:
        print("✅ Your Feishu app is configured correctly for Long Polling mode!")
        print("\nYou can now run:")
        print("  python3 agents_debate/examples/feishu_debate.py longpoll")
    else:
        print("❌ Your Feishu app needs additional permissions")
        print("\nTo use Long Polling mode, add the 'im:message:group_msg' permission:")
        print(f"  https://open.feishu.cn/app/{app_id}/app/config/permission")
        print("\nFor Webhook mode, make sure you have:")
        print("  - im:message permission")
        print("  - im:message:group_at_msg permission")
    return 0 if has_permissions else 1


if __name__ == "__main__":
    raise SystemExit(main())
