"""Test Feishu API to check message format"""

import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

# Get configuration
app_id = os.getenv("FEISHU_APP_ID_1")
app_secret = os.getenv("FEISHU_APP_SECRET_1")
chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

print(f"App ID: {app_id}")
print(f"Chat ID: {chat_id}")

# Get access token
token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
token_payload = {
    "app_id": app_id,
    "app_secret": app_secret
}

token_response = requests.post(token_url, json=token_payload)
token_data = token_response.json()

print(f"\nToken response: {token_data}")

if token_data.get("code") == 0:
    access_token = token_data.get("tenant_access_token")
    print(f"✓ Got access token")

    # Get message history
    msg_url = "https://open.feishu.cn/open-apis/im/v1/messages"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    params = {
        "container_id_type": "chat",
        "container_id": chat_id,
        "page_size": 5
    }

    msg_response = requests.get(msg_url, headers=headers, params=params)
    msg_data = msg_response.json()

    print(f"\nMessage API response code: {msg_data.get('code')}")
    print(f"Message API response msg: {msg_data.get('msg')}")

    if msg_data.get("code") == 0:
        messages = msg_data.get("data", {}).get("items", [])
        print(f"\n✓ Got {len(messages)} messages")

        if messages:
            print("\n=== First message structure ===")
            first_msg = messages[0]
            print(json.dumps(first_msg, indent=2, ensure_ascii=False))

            # Check message structure
            print(f"\nMessage keys: {list(first_msg.keys())}")
            print(f"msg_type: {first_msg.get('msg_type')}")

            # Try to parse content
            if first_msg.get('msg_type') == 'text':
                body = first_msg.get('body', {})
                print(f"\nBody type: {type(body)}")
                print(f"Body keys: {list(body.keys()) if isinstance(body, dict) else 'N/A'}")

                content = body.get('content', {})
                print(f"\nContent type: {type(content)}")
                if isinstance(content, str):
                    try:
                        content_parsed = json.loads(content)
                        print(f"Parsed content: {content_parsed}")
                    except:
                        print(f"Content (raw): {content}")
                elif isinstance(content, dict):
                    print(f"Content (dict): {content}")
    else:
        print(f"\n✗ API Error: {msg_data.get('msg')}")
        print(f"Full response: {json.dumps(msg_data, indent=2, ensure_ascii=False)}")
else:
    print(f"✗ Failed to get access token: {token_data.get('msg')}")
