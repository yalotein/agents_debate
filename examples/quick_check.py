#!/usr/bin/env python3
"""快速检查飞书群最新消息"""
import os, json, requests, time, re
from pathlib import Path

env_file = Path("/home/xiaozhou/Projects/agents_debate/.env")
env_vars = {}
with open(env_file) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            env_vars[key] = value

app_id = env_vars.get('FEISHU_APP_ID_1')
app_secret = env_vars.get('FEISHU_APP_SECRET_1')
chat_id = env_vars.get('FEISHU_GROUP_CHAT_ID')

# 获取消息
token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
token_response = requests.post(token_url, json={"app_id": app_id, "app_secret": app_secret}, timeout=10)
access_token = token_response.json().get("tenant_access_token")

messages_url = "https://open.feishu.cn/open-apis/im/v1/messages"
headers = {"Authorization": f"Bearer {access_token}"}
params = {"container_id_type": "chat", "container_id": chat_id, "page_size": 10}

messages_response = requests.get(messages_url, headers=headers, params=params, timeout=10)
items = messages_response.json().get("data", {}).get("items", [])

# 显示最新3条文本消息
print("🔍 最新3条文本消息:")
text_count = 0
for msg in reversed(items):
    if msg.get('msg_type') == 'text':
        create_time = msg.get('create_time')
        timestamp = time.strftime('%H:%M:%S', time.localtime(int(create_time)/1000))

        body = msg.get('body', {})
        content_str = body.get('content', '')
        try:
            text = json.loads(content_str).get('text', '')
        except:
            text = content_str

        # 检查 @mention
        mentions = re.findall(r'@(\w+|[一-鿿]+)', text)
        if mentions:
            print(f"🎯 [{timestamp}] @{mentions}: {text[:60]}...")
        else:
            print(f"📨 [{timestamp}]: {text[:60]}...")

        text_count += 1
        if text_count >= 3:
            break
