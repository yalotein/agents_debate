#!/usr/bin/env python3
"""Simple Feishu Long Poll Client for @mention detection

Run this script to monitor Feishu group for @mentions.
Press Ctrl+C to stop.
"""

import os
import sys
import time
import json
import re
from pathlib import Path

# Add project to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Load environment
env_file = project_root / ".env"
env_vars = {}
if env_file.exists():
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                env_vars[key] = value

# Get configuration
chat_id = env_vars.get('FEISHU_GROUP_CHAT_ID')
if not chat_id:
    print("❌ FEISHU_GROUP_CHAT_ID not found in .env")
    sys.exit(1)

bot_configs = []
for i in range(1, 5):
    app_id = env_vars.get(f'FEISHU_APP_ID_{i}')
    app_secret = env_vars.get(f'FEISHU_APP_SECRET_{i}')
    if app_id and app_secret:
        bot_configs.append({'app_id': app_id, 'app_secret': app_secret})

if not bot_configs:
    print("❌ No Feishu bot configs found")
    sys.exit(1)

print(f"✅ Loaded {len(bot_configs)} bot(s)")
print(f"📱 Monitoring chat: {chat_id}")

try:
    import requests
except ImportError:
    print("❌ requests not installed. Run: pip install requests")
    sys.exit(1)

class SimpleLongPollClient:
    def __init__(self, app_id, app_secret):
        self.app_id = app_id
        self.app_secret = app_secret
        self.access_token = None
        self.token_expires_at = 0

    def get_access_token(self):
        current_time = time.time()
        if self.access_token and current_time < self.token_expires_at:
            return self.access_token

        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        response = requests.post(url, json={"app_id": self.app_id, "app_secret": self.app_secret}, timeout=10)
        data = response.json()

        if data.get("code") != 0:
            raise Exception(f"Token failed: {data.get('msg')}")

        self.access_token = data.get("tenant_access_token")
        self.token_expires_at = current_time + data.get("expires_in", 7200) - 60
        return self.access_token

    def get_messages(self, last_time=None):
        token = self.get_access_token()
        url = "https://open.feishu.cn/open-apis/im/v1/messages"
        headers = {"Authorization": f"Bearer {token}"}
        params = {
            "container_id_type": "chat",
            "container_id": chat_id,
            "page_size": 20
        }
        if last_time:
            params["start_time"] = last_time

        response = requests.get(url, headers=headers, params=params, timeout=10)
        data = response.json()

        if data.get("code") != 0:
            print(f"❌ API error: {data.get('msg')}")
            return []

        return data.get("data", {}).get("items", [])

    def parse_mentions(self, text):
        # Match @支持者, @反对者, @中立者, etc.
        pattern = r'@(\w+|[一-鿿]+)'
        return re.findall(pattern, text)

# Initialize clients
clients = [SimpleLongPollClient(cfg['app_id'], cfg['app_secret']) for cfg in bot_configs]

print("🚀 Starting long poll...")
print("⏸️  Press Ctrl+C to stop")
print("─" * 50)

last_message_time = None
last_message_id = None
processed_messages = set()

try:
    while True:
        try:
            messages = clients[0].get_messages(last_message_time)

            if messages:
                new_messages = []
                for msg in messages:
                    msg_id = msg.get('message_id')
                    if msg_id and msg_id not in processed_messages:
                        processed_messages.add(msg_id)
                        new_messages.append(msg)

                if new_messages:
                    # Update last message time
                    last_message_time = new_messages[-1].get('create_time')

                    # Process new messages
                    for msg in reversed(new_messages):  # Oldest first
                        msg_type = msg.get('msg_type')
                        sender = msg.get('sender', {}).get('sender_id', 'unknown')
                        create_time = msg.get('create_time')

                        if msg_type == 'text':
                            body = msg.get('body', {})
                            content_str = body.get('content', '')
                            try:
                                content_data = json.loads(content_str)
                                text = content_data.get('text', '')
                            except:
                                text = content_str

                            mentions = clients[0].parse_mentions(text)

                            timestamp = time.strftime('%H:%M:%S', time.localtime(int(create_time)/1000))

                            if mentions:
                                print(f"🎯 [{timestamp}] @{mentions} | {text[:100]}")
                            else:
                                print(f"📨 [{timestamp}] {sender}: {text[:80]}")

        except Exception as e:
            print(f"❌ Error: {e}")

        time.sleep(3)  # Poll every 3 seconds

except KeyboardInterrupt:
    print("\n⏹️  Stopped")
