"""Simple Feishu bot test - @mention the bot in the group to make it reply"""
import os
import sys
sys.path.insert(0, '.')

from dotenv import load_dotenv
load_dotenv()

from agents_debate.providers.feishu_provider import FeishuBotProvider

chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

# Create Bot 1
bot = FeishuBotProvider(
    app_id=os.getenv("FEISHU_APP_ID_1"),
    app_secret=os.getenv("FEISHU_APP_SECRET_1")
)

# Send a simple message
try:
    result = bot.send_message(
        chat_id=chat_id,
        content="👋 Hello! I am Bot 1. If you can see this message, the bot has successfully connected to the group!\n\nPlease reply /start to begin a new debate.",
        msg_type="text"
    )
    print("✅ Message sent successfully!")
    print(f"Message ID: {result.get('data', {}).get('message_id')}")
except Exception as e:
    print(f"❌ Send failed: {e}")
