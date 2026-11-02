"""Inspect Feishu API connectivity without printing credentials or message text."""

import argparse
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv


def main(argv: list[str] | None = None) -> int:
    """Read a few message metadata fields after explicit execution."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true", help="Authorize Feishu API reads")
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        print("No Feishu API request sent. Re-run with --confirm-live to authorize reads.")
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    required = ("FEISHU_APP_ID_1", "FEISHU_APP_SECRET_1", "FEISHU_GROUP_CHAT_ID")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        print(f"Missing required environment variables: {', '.join(missing)}")
        return 2

    try:
        token_response = requests.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={
                "app_id": os.environ["FEISHU_APP_ID_1"],
                "app_secret": os.environ["FEISHU_APP_SECRET_1"],
            },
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
            params={
                "container_id_type": "chat",
                "container_id": os.environ["FEISHU_GROUP_CHAT_ID"],
                "page_size": 5,
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"Feishu API request failed: {type(exc).__name__}")
        return 1

    if payload.get("code") != 0:
        print(f"Feishu message request failed (code={payload.get('code')}).")
        return 1

    messages = payload.get("data", {}).get("items", [])
    print(f"Feishu API connected; fetched {len(messages)} messages.")
    for index, message in enumerate(messages[:3], start=1):
        body = message.get("body", {})
        content = body.get("content") if isinstance(body, dict) else None
        print(
            f"Message {index}: type={message.get('msg_type', 'unknown')}, "
            f"body_type={type(body).__name__}, content_type={type(content).__name__}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
