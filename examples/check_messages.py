#!/usr/bin/env python3
import os
import sys
import json
import time
import re
from pathlib import Path

# 直接读取 .env 文件
env_vars = {}
env_file = Path(__file__).parent.parent / ".env"
with open(env_file) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            env_vars[key] = value

app_id = env_vars.get('FEISHU_APP_ID_1')
app_secret = env_vars['FEISHU_APP_SECRET_1']
chat_id = env_vars['FEISHU_GROUP_CHAT_ID']

import requests

print("🔍 检查飞书群最新消息...")
print(f"群聊 ID: {chat_id}")
print()

# 获取 token
token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
token_response = requests.post(token_url, json={"app_id": app_id, "app_secret": app_secret}, timeout=10)
token_data = token_response.json()

if token_data.get("code") != 0:
    print(f"❌ Token 错误: {token_data}")
    sys.exit(1)

access_token = token_data.get("tenant_access_token")
print(f"✅ 获取到 token")

# 获取消息
messages_url = "https://open.feishu.cn/open-apis/im/v1/messages"
headers = {"Authorization": f"Bearer {access_token}"}
params = {
    "container_id_type": "chat",
    "container_id": chat_id,
    "page_size": 5
}

messages_response = requests.get(messages_url, headers=headers, params=params, timeout=10)
messages_data = messages_response.json()

if messages_data.get("code") != 0:
    print(f"❌ API 错误: {messages_data.get('msg')}")
    sys.exit(1)

items = messages_data.get("data", {}).get("items", [])
print(f"✅ 获取到 {len(items)} 条最新消息")
print()

# 显示最新消息
for i, msg in enumerate(items[-3:]):  # 最新3条，不反转
    msg_type = msg.get('msg_type')
    sender = msg.get('sender', {}).get('sender_id', 'unknown')
    create_time = msg.get('create_time')
    msg_id = msg.get('message_id')

    timestamp = time.strftime('%H:%M:%S', time.localtime(int(create_time)/1000))

    print(f"消息 {i+1}: [{timestamp}] 类型={msg_type}")
    print(f"  完整消息结构: {json.dumps(msg, indent=2, ensure_ascii=False)[:500]}...")

    if msg_type == 'text':
        body = msg.get('body', {})
        content_str = body.get('content', '')
        print(f"  原始内容: {content_str[:200]}")
        try:
            content_data = json.loads(content_str)
            text = content_data.get('text', '')
            print(f"  解析文本: {text[:100]}")

            # 检查 @mention
            mentions = re.findall(r'@(\w+|[一-鿿]+)', text)
            if mentions:
                print(f"  🎯 发现 @mention: {mentions}")
        except Exception as e:
            print(f"  解析错误: {e}")

    print()

print()
print("✅ 消息检查完成")
