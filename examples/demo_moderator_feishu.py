"""Quick test of moderator message to Feishu"""

import os
import sys
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv()

from agents_debate.nodes.moderator_node import ModeratorNode
from agents_debate.providers.feishu_provider import MultiFeishuBotManager

chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
bot_manager = MultiFeishuBotManager.from_env()

print(f"=== Test Moderator to Feishu ===")
print(f"Chat ID: {chat_id}")
print(f"Bots available: {len(bot_manager.get_all_bots())}")
print()

# Create moderator with Feishu support
moderator = ModeratorNode(
    llm_client=None,  # Not needed for message sending
    feishu_chat_id=chat_id,
    feishu_bot_manager=bot_manager
)

# Test message
test_message = """🎯 === Debate Test ===

📋 This is a moderator test message.

👥 Participants:
- ✅ Bot_1 (Proponent)
- ❌ Bot_2 (Opponent)
- ⚪ Bot_3 (Neutral)

💬 If you can see this message, the moderator can send messages to the Feishu group normally!"""

print("Sending moderator message to Feishu...")
moderator._send_to_feishu(test_message)
print("Done!")

print()
print("Please check in the Feishu group if you received the moderator's test message.")
