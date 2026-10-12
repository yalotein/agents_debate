# Feishu Bot Message Reception Issue Diagnosis and Fix

## Problem Overview

**Symptom**: After @mentioning the bot in a Feishu group, the bot shows no response.

**Environment**:
- Feishu group bot (in "Group Bots" list, not a regular group member)
- Custom app (cli_ prefix)
- Python + requests calling Feishu API

## Diagnostic Process

### 1. Initial Check

```bash
# Check bot configuration
✅ Bot is custom app (cli_ prefix)
✅ Can see user messages (2 user messages)
❌ But cannot see recent @messages
```

### 2. Deep Diagnosis

Core problem discovered: **API returns severely stale message data**

```
Latest user message timestamp: 2026-07-31 08:30:55 (July 31)
But today is: 2026-08-12 (August 12)
Time gap: Over 12 days!
```

### 3. Root Cause Location

#### Problem 1: Missing Pagination Logic

**Location**: `agents_debate/providers/feishu_longpoll_client.py:85-124`

**Problematic code**:
```python
def _get_message_history(self, chat_id: str, start_time: Optional[str] = None) -> List[Dict]:
    # ...
    params = {
        "container_id_type": "chat",
        "container_id": chat_id,
        "page_size": 20  # Only fetch first page
    }
    # ...
    return data.get("data", {}).get("items", [])  # No pagination loop
```

**Impact**: Only returns at most 20 messages from the first page, while today's messages are on page 4 (about 150 messages later).

#### Problem 2: Wrong API Endpoint

**Error**: Used wrong API endpoint
- ❌ `https://open.feishu.cn/open-apis/im/v1/messages` (This is for getting messages)
- ✅ `https://open.feishu.cn/open-apis/message/v4/send` (This is for sending messages)

## Solution

### Fix 1: Add Pagination Logic

```python
def _get_message_history(self, chat_id: str, start_time: Optional[str] = None) -> List[Dict]:
    """Get message history from a chat with pagination"""
    all_messages = []
    page_token = None
    max_pages = 10  # Max 10 pages
    page_count = 0

    while page_count < max_pages:
        params = {
            "container_id_type": "chat",
            "container_id": chat_id,
            "page_size": 50  # Increase page size
        }

        if page_token:
            params["page_token"] = page_token

        response = requests.get(url, headers=headers, params=params)
        data = response.json()

        if data.get("code") != 0:
            break

        items = data.get("data", {}).get("items", [])
        if not items:
            break

        all_messages.extend(items)
        page_count += 1

        # Check if more pages exist
        has_more = data.get("data", {}).get("has_more", False)
        page_token = data.get("data", {}).get("page_token")

        if not has_more or not page_token:
            break

    return all_messages
```

### Fix 2: Correct Send Message API

```python
def send_message(self, chat_id: str, content: str) -> bool:
    """Send message to Feishu group"""
    # Get token
    token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    token_response = requests.post(token_url,
                                  json={"app_id": self.app_id, "app_secret": self.app_secret})
    access_token = token_response.json().get("tenant_access_token")

    # Use correct API endpoint
    send_url = "https://open.feishu.cn/open-apis/message/v4/send"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "msg_type": "text",
        "chat_id": chat_id,
        "content": {
            "text": content  # Note: content is an object, not a string
        }
    }

    response = requests.post(send_url, headers=headers, json=payload)
    return response.json().get("code") == 0
```

## Feishu Group Bot @Mention Mechanism

### Important Findings

Feishu group bot (in "Group Bots" list) @mention messages have special handling in API:

1. **User sees in group**: `@中立者 你好`
2. **Text returned by API**: `@_user_1 你好` (Feishu replaces bot name with @_user_1)
3. **mentions array**: Contains actual bot information

```json
{
  "msg_type": "text",
  "body": {
    "content": "{\"text\":\"@_user_1 你好\"}"
  },
  "mentions": [
    {
      "id": "ou_fc5b490c37f51591e1c5bf43a637c33a",
      "id_type": "open_id",
      "key": "@_user_1",
      "name": "中立者",
      "tenant_key": "128bbe8a454f5740"
    }
  ]
}
```

### Correct @Mention Detection Logic

```python
def handle_message(self, message: Dict[str, Any]):
    # Check mentions array at root level
    if "mentions" in message:
        for mention in message.get("mentions", []):
            name = mention.get("name", "")
            if name in ["支持者", "反对者", "中立者"]:
                # Found @bot
                print(f"Detected @{name}")
                # Process message...
```

## Quick Diagnosis Script

```python
#!/usr/bin/env python3
"""Quick diagnosis script for Feishu bot message issues"""

import requests
import json
import time
from pathlib import Path

# Read environment variables
env_vars = {}
env_file = Path(".env")
with open(env_file) as f:
    for line in f:
        if '=' in line and not line.startswith('#'):
            k, v = line.strip().split('=', 1)
            env_vars[k] = v

app_id = env_vars.get('FEISHU_APP_ID_1')
app_secret = env_vars.get('FEISHU_APP_SECRET_1')
chat_id = env_vars.get('FEISHU_GROUP_CHAT_ID')

# Get token
token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
token_response = requests.post(token_url, json={"app_id": app_id, "app_secret": app_secret})
access_token = token_response.json().get("tenant_access_token")

# Get latest messages
messages_url = "https://open.feishu.cn/open-apis/im/v1/messages"
headers = {"Authorization": f"Bearer {access_token}"}

# Paginated fetch
all_messages = []
params = {"container_id_type": "chat", "container_id": chat_id, "page_size": 50}
page_token = None

for page in range(5):  # 5 pages
    if page_token:
        params["page_token"] = page_token

    response = requests.get(messages_url, headers=headers, params=params)
    data = response.json()

    if data.get("code") != 0:
        print(f"API error: {data}")
        break

    items = data.get("data", {}).get("items", [])
    if not items:
        break

    all_messages.extend(items)

    # Check latest message timestamp
    latest = items[-1]
    ts = int(latest.get('create_time'))
    date = time.strftime('%Y-%m-%d', time.localtime(ts/1000))
    print(f"Page {page+1} latest message: {date}")

    has_more = data.get("data", {}).get("has_more", False)
    page_token = data.get("data", {}).get("page_token")

    if not has_more or not page_token:
        break

print(f"\nTotal messages fetched: {len(all_messages)}")

# Check today's messages
today = time.strftime('%Y-%m-%d', time.localtime())
today_messages = [m for m in all_messages if time.strftime('%Y-%m-%d', time.localtime(int(m.get('create_time'))/1000)) == today]

print(f"Today's messages: {len(today_messages)}")

# Check @mentions
at_messages = []
for msg in today_messages:
    if 'mentions' in msg:
        for mention in msg.get('mentions', []):
            if mention.get('name') in ['支持者', '反对者', '中立者']:
                at_messages.append(msg)
                break

print(f"Today's @bot messages: {len(at_messages)}")
```

## Summary

1. **Pagination issue**: Must implement complete pagination logic to fetch all historical messages
2. **API endpoints**: Sending and receiving messages use different API endpoints
3. **@mention mechanism**: Group bot @mention info is in `mentions` array, not in text
4. **Time lag**: If API returns stale message timestamps, check for missing pagination logic

## Related Files

- `/agents_debate/providers/feishu_longpoll_client.py` - Long polling client
- `/agents_debate/providers/feishu_provider.py` - Feishu Bot provider

## Verification Method

After fix, verify with:

```bash
cd /home/xiaozhou/Projects/agents_debate
python3 examples/check_messages.py
```

Should be able to see today's messages and correctly detect @bot messages.

Related: [[apps/agents_debate/docs/learning/common_pitfalls|common pitfalls]], [[apps/agents_debate/docs/plans/20260807_hitl_feishu_optimization|hitl-feishu optimization plan]], [[apps/agents_debate/docs/FEISHU_MENTION_GUIDE|Feishu @mention guide]]
