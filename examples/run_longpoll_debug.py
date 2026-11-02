#!/usr/bin/env python3
"""Poll a Feishu group for recent text and @mentions until interrupted."""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv


class SimpleLongPollClient:
    """Small read-only Feishu message poller for local diagnostics."""

    def __init__(self, app_id: str, app_secret: str, chat_id: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self.chat_id = chat_id
        self.access_token = None
        self.token_expires_at = 0.0

    def get_access_token(self) -> str:
        now = time.time()
        if self.access_token and now < self.token_expires_at:
            return self.access_token

        response = requests.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": self.app_id, "app_secret": self.app_secret},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != 0 or not payload.get("tenant_access_token"):
            raise RuntimeError(f"token request failed (code={payload.get('code')})")

        self.access_token = payload["tenant_access_token"]
        self.token_expires_at = now + payload.get("expires_in", 7200) - 60
        return self.access_token

    def get_messages(self, start_time: str | None = None) -> list[dict]:
        params = {
            "container_id_type": "chat",
            "container_id": self.chat_id,
            "page_size": 20,
        }
        if start_time:
            params["start_time"] = start_time
        response = requests.get(
            "https://open.feishu.cn/open-apis/im/v1/messages",
            headers={"Authorization": f"Bearer {self.get_access_token()}"},
            params=params,
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != 0:
            raise RuntimeError(f"message request failed (code={payload.get('code')})")
        return payload.get("data", {}).get("items", [])

    @staticmethod
    def parse_mentions(text: str) -> list[str]:
        return re.findall(r"@(\w+|[一-鿿]+)", text)


def _message_text(message: dict) -> str:
    content = message.get("body", {}).get("content", "")
    try:
        return json.loads(content).get("text", "")
    except (json.JSONDecodeError, TypeError):
        return str(content)


def main(argv: list[str] | None = None) -> int:
    """Load local credentials and begin polling only when explicitly run."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live", action="store_true", help="Authorize polling the Feishu group"
    )
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        print("No Feishu polling started. Re-run with --confirm-live to authorize group reads.")
        return 2

    project_root = Path(__file__).resolve().parents[1]
    load_dotenv(project_root / ".env")
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
    app_id = os.getenv("FEISHU_APP_ID_1")
    app_secret = os.getenv("FEISHU_APP_SECRET_1")
    missing = [
        name
        for name, value in (
            ("FEISHU_GROUP_CHAT_ID", chat_id),
            ("FEISHU_APP_ID_1", app_id),
            ("FEISHU_APP_SECRET_1", app_secret),
        )
        if not value
    ]
    if missing:
        print(f"Missing required environment variables: {', '.join(missing)}")
        return 2

    client = SimpleLongPollClient(app_id, app_secret, chat_id)
    processed_ids: set[str] = set()
    last_message_time = None
    print("Feishu monitor started. Press Ctrl+C to stop; message text may be shown locally.")
    try:
        while True:
            try:
                messages = client.get_messages(last_message_time)
                for message in reversed(messages):
                    message_id = message.get("message_id")
                    if not message_id or message_id in processed_ids:
                        continue
                    processed_ids.add(message_id)
                    if len(processed_ids) > 5000:
                        processed_ids.clear()
                        processed_ids.add(message_id)

                    create_time = message.get("create_time")
                    if create_time:
                        last_message_time = create_time
                    if message.get("msg_type") != "text":
                        continue

                    text = _message_text(message)
                    timestamp = (
                        time.strftime("%H:%M:%S", time.localtime(int(create_time) / 1000))
                        if create_time
                        else "unknown time"
                    )
                    mentions = client.parse_mentions(text)
                    prefix = f"Mentions {mentions}: " if mentions else ""
                    print(f"[{timestamp}] {prefix}{text[:120]}")
            except (requests.RequestException, ValueError, RuntimeError) as exc:
                print(f"Feishu polling failed: {type(exc).__name__}")
            time.sleep(3)
    except KeyboardInterrupt:
        print("Feishu monitor stopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
