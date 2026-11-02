#!/usr/bin/env python3
"""Print a small, sanitized sample of recent Feishu group messages."""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv


def main(argv: list[str] | None = None) -> int:
    """Fetch a few recent messages after explicitly loading local config."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize reading group messages"
    )
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        print("No Feishu messages read. Re-run with --confirm-live to authorize this access.")
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")

    import os

    required = ("FEISHU_APP_ID_1", "FEISHU_APP_SECRET_1", "FEISHU_GROUP_CHAT_ID")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        print(f"Missing required environment variables: {', '.join(missing)}")
        return 2

    app_id = os.environ["FEISHU_APP_ID_1"]
    app_secret = os.environ["FEISHU_APP_SECRET_1"]
    chat_id = os.environ["FEISHU_GROUP_CHAT_ID"]

    try:
        token_response = requests.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": app_id, "app_secret": app_secret},
            timeout=10,
        )
        token_response.raise_for_status()
        token_data = token_response.json()
        if token_data.get("code") != 0:
            print(f"Feishu token request failed (code={token_data.get('code')}).")
            return 1

        access_token = token_data.get("tenant_access_token")
        if not access_token:
            print("Feishu token response did not contain an access token.")
            return 1

        response = requests.get(
            "https://open.feishu.cn/open-apis/im/v1/messages",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"container_id_type": "chat", "container_id": chat_id, "page_size": 5},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"Feishu request failed: {type(exc).__name__}")
        return 1

    if payload.get("code") != 0:
        print(f"Feishu message request failed (code={payload.get('code')}).")
        return 1

    items = payload.get("data", {}).get("items", [])
    print(f"Fetched {len(items)} recent messages; displaying up to three.")
    for index, message in enumerate(items[-3:], start=1):
        create_time = message.get("create_time")
        timestamp = (
            time.strftime("%H:%M:%S", time.localtime(int(create_time) / 1000))
            if create_time
            else "unknown time"
        )
        print(f"Message {index}: [{timestamp}] type={message.get('msg_type', 'unknown')}")
        if message.get("msg_type") != "text":
            continue

        content = message.get("body", {}).get("content", "")
        try:
            text = json.loads(content).get("text", "")
        except (json.JSONDecodeError, TypeError):
            text = str(content)
        print(f"  Text: {text[:200]}")
        mentions = re.findall(r"@(\w+|[一-鿿]+)", text)
        if mentions:
            print(f"  Mentions detected: {mentions}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
