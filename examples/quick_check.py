#!/usr/bin/env python3
"""快速检查飞书群最新的几条文本消息。"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv


def main(argv: list[str] | None = None) -> int:
    """Fetch recent group messages; credentials are read only on execution."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize reading group messages"
    )
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        print("未读取飞书消息。使用 --confirm-live 才会授权读取。")
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")

    import os

    required = ("FEISHU_APP_ID_1", "FEISHU_APP_SECRET_1", "FEISHU_GROUP_CHAT_ID")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        print(f"缺少必要环境变量：{', '.join(missing)}")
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
        token_payload = token_response.json()
        if token_payload.get("code") != 0:
            print(f"飞书 token 请求失败（code={token_payload.get('code')}）。")
            return 1
        access_token = token_payload.get("tenant_access_token")
        if not access_token:
            print("飞书响应中没有 access token。")
            return 1

        response = requests.get(
            "https://open.feishu.cn/open-apis/im/v1/messages",
            headers={"Authorization": f"Bearer {access_token}"},
            params={
                "container_id_type": "chat",
                "container_id": os.environ["FEISHU_GROUP_CHAT_ID"],
                "page_size": 10,
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"飞书请求失败：{type(exc).__name__}")
        return 1

    if payload.get("code") != 0:
        print(f"飞书消息请求失败（code={payload.get('code')}）。")
        return 1

    print("最近的文本消息：")
    count = 0
    for message in reversed(payload.get("data", {}).get("items", [])):
        if message.get("msg_type") != "text":
            continue

        content = message.get("body", {}).get("content", "")
        try:
            text = json.loads(content).get("text", "")
        except (json.JSONDecodeError, TypeError):
            text = str(content)
        create_time = message.get("create_time")
        timestamp = (
            time.strftime("%H:%M:%S", time.localtime(int(create_time) / 1000))
            if create_time
            else "unknown time"
        )
        mentions = re.findall(r"@(\w+|[一-鿿]+)", text)
        prefix = f"🎯 @{mentions} " if mentions else ""
        print(f"[{timestamp}] {prefix}{text[:120]}")
        count += 1
        if count == 3:
            break

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
