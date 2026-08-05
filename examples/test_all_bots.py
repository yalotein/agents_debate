"""Test each Feishu bot individually"""

import os
import sys
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv()

from agents_debate.providers.feishu_provider import FeishuBotProvider

chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
print(f"Target chat_id: {chat_id}\n")

# Test each bot
for i in range(1, 4):  # Bot 1, 2, 3
    app_id = os.getenv(f"FEISHU_APP_ID_{i}")
    app_secret = os.getenv(f"FEISHU_APP_SECRET_{i}")

    if not app_id or not app_secret:
        print(f"⚠️ Bot {i}: Missing credentials, skipping")
        continue

    print(f"--- Testing Bot {i} ---")
    print(f"App ID: {app_id}")

    bot = FeishuBotProvider(app_id=app_id, app_secret=app_secret)

    try:
        result = bot.send_message(
            chat_id=chat_id,
            content=f"📢 I am Bot {i}, this is a test message. If you can see this message, my configuration is correct!",
            msg_type="text"
        )
        print(f"✅ Bot {i} sent successfully!")
        print(f"   Message ID: {result.get('data', {}).get('message_id')}")
    except Exception as e:
        print(f"❌ Bot {i} send failed: {e}")

    print()

print("\n=== Check Results ===")
print("Please check in the Feishu group if you received 3 test messages (from Bot 1, Bot 2, Bot 3)")
print("If any message is missing, the corresponding bot configuration has issues")
