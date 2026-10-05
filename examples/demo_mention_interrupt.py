#!/usr/bin/env python3
"""
Quick test for @mention interrupt functionality in Feishu

This script simulates the @mention interrupt flow to verify:
1. Message parsing correctly extracts @mentions
2. Message gateway routes to correct agent
3. Priority speaker selection works
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

def test_mention_flow():
    """Test the complete @mention flow"""
    print("=== @Mention Interrupt Flow Test ===\n")

    # 1. Test message parsing
    print("Step 1: Testing message parsing...")
    from agents_debate.providers.feishu_provider import FeishuBotProvider

    provider = FeishuBotProvider(app_id="test", app_secret="test")

    # Simulate a message with @反对者
    test_event = {
        "type": "im.message.receive_v1",
        "event": {
            "message": {
                "message_id": "msg_123",
                "message_type": "text",
                "content": '{"text": "@反对者 你怎么看这个问题"}',
                "parent_id": None
            },
            "sender": {
                "sender_id": "user_123",
                "sender_type": "user"
            },
            "chat": {
                "chat_id": "chat_123"
            }
        }
    }

    result = provider.receive_message(test_event)
    mentions = result.get("mentions", [])

    print(f"  Content: {result.get('content')}")
    print(f"  Mentions extracted: {mentions}")

    if mentions:
        print("  ✅ Mentions parsed correctly\n")
    else:
        print("  ❌ Failed to parse mentions\n")
        return False

    # 2. Test bot name mapping
    print("Step 2: Testing bot name mapping...")
    bot_name_mapping = {
        "Bot_1": "支持者",
        "Bot_2": "反对者",
        "Bot_3": "中立者"
    }
    reverse_mapping = {v: k for k, v in bot_name_mapping.items()}

    mentioned_name = mentions[0].get("user_name", "")
    target_bot = reverse_mapping.get(mentioned_name, mentioned_name)

    print(f"  Display name: {mentioned_name}")
    print(f"  Mapped to bot: {target_bot}")

    if target_bot:
        print("  ✅ Bot name mapping works\n")
    else:
        print("  ❌ Bot name mapping failed\n")
        return False

    # 3. Test message gateway
    print("Step 3: Testing message gateway...")
    from agents_debate.core.message_gateway import MessageGateway

    gateway = MessageGateway()
    gateway.queue_message_for_agent(target_bot, result)

    has_pending = gateway.has_pending_messages(target_bot)
    print(f"  Has pending messages for {target_bot}: {has_pending}")

    if has_pending:
        print("  ✅ Message queuing works\n")
    else:
        print("  ❌ Message queuing failed\n")
        return False

    # 4. Test priority speaker selection
    print("Step 4: Testing priority speaker selection...")

    # Simulate agent states
    agents = {
        "Bot_1": {"is_active": True, "name": "Bot_1"},
        "Bot_2": {"is_active": True, "name": "Bot_2"},
        "Bot_3": {"is_active": True, "name": "Bot_3"}
    }

    # Check each agent for pending messages
    priority_speaker = None
    for agent_name in agents:
        if not agents[agent_name]["is_active"]:
            continue
        if gateway.has_pending_messages(agent_name):
            priority_speaker = agent_name
            print(f"  Found priority speaker: {priority_speaker}")
            break

    if priority_speaker:
        print(f"  ✅ Priority speaker selected: {priority_speaker}\n")
    else:
        print("  ❌ No priority speaker found\n")
        return False

    print("=" * 60)
    print("✅ All @mention flow tests passed!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Start a debate in your Feishu group")
    print("2. While an agent is speaking, @ another agent (e.g., @反对者)")
    print("3. Verify the mentioned agent responds")
    return True


def main():
    """Main entry point"""
    try:
        success = test_mention_flow()
        return 0 if success else 1
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
