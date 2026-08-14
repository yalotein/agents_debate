#!/usr/bin/env python3
"""简单的飞书@mention监控"""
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

# 获取token
token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
token_response = requests.post(token_url, json={"app_id": app_id, "app_secret": app_secret}, timeout=10)
access_token = token_response.json().get("tenant_access_token")

print("🔍 @mention监控已启动")
print(f"群聊: test_agents_debate")
print("请立即发送@消息，如：@反对者 test")
print()

last_msg_id = None

try:
    while True:
        # 获取消息
        headers = {"Authorization": f"Bearer {access_token}"}
        params = {"container_id_type": "chat", "container_id": chat_id, "page_size": 20}
        response = requests.get("https://open.feishu.cn/open-apis/im/v1/messages", headers=headers, params=params, timeout=10)
        items = response.json().get("data", {}).get("items", [])

        for msg in items:
            msg_id = msg.get('message_id')
            if msg_id == last_msg_id:
                continue

            if msg.get('msg_type') == 'text':
                content_str = msg.get('body', {}).get('content', '')
                try:
                    text = json.loads(content_str).get('text', '')
                    create_time = msg.get('create_time')
                    timestamp = time.strftime('%H:%M:%S', time.localtime(int(create_time)/1000))

                    mentions = re.findall(r'@(\w+|[一-鿿]+)', text)

                    if mentions:
                        print(f"🎯 [{timestamp}] @{mentions}: {text[:50]}...")
                    else:
                        print(f"📨 [{timestamp}]: {text[:50]}...")
                except:
                    pass

        if items:
            last_msg_id = items[-1].get('message_id')

        time.sleep(2)
except KeyboardInterrupt:
    print("\n⏹️ 停止")
