#!/usr/bin/env python3
"""Test Feishu @mention parsing after fix

This script tests the fix for the @mention parsing issue where the webhook
message structure was incorrectly parsed.
"""

import json
from agents_debate.providers.feishu_provider import FeishuBotProvider


def test_real_feishu_webhook_structure():
    """Test with real Feishu webhook structure

    Based on actual Feishu webhook event structure:
    {
        "type": "im.message.receive_v1",
        "event": {
            "message": {
                "message_id": "...",
                "message_type": "text",
                "content": "{\"text\":\"@支持者 请发表你的看法\"}",
                "mentions": [...],  // Optional, only for real user mentions
                "create_time": "..."
            },
            "sender": {...},
            "chat": {...}
        }
    }
    """
    print("=== Testing Real Feishu Webhook Structure ===\n")

    provider = FeishuBotProvider(
        app_id="test_app_id",
        app_secret="test_secret"
    )

    # Simulate a real Feishu webhook event
    mock_event = {
        "type": "im.message.receive_v1",
        "event": {
            "message": {
                "message_id": "om_1234567890",
                "message_type": "text",
                "content": json.dumps({"text": "@支持者 请发表你的看法"}),
                "create_time": "1715123456789"
            },
            "sender": {
                "sender_id": "ou_123456",
                "sender_type": "user"
            },
            "chat": {
                "chat_id": "oc_1234567890"
            }
        }
    }

    result = provider.receive_message(mock_event)

    print(f"✅ Message parsed successfully: {result is not None}")
    print(f"   Content: {result.get('content', '')[:50]}")
    print(f"   Message type: {result.get('message_type', '')}")
    print(f"   Mentions found: {len(result.get('mentions', []))}")

    mentions = result.get('mentions', [])
    if mentions:
        print(f"   Mentioned users: {[m.get('user_name') for m in mentions]}")
        if any(m.get('user_name') == '支持者' for m in mentions):
            print("   ✅ @支持者 was correctly parsed!")
        else:
            print("   ⚠️  @支持者 was NOT found in mentions")
    else:
        print("   ❌ No mentions parsed - this is the bug!")
        print(f"   Raw content field: {mock_event['event']['message'].get('content')}")

    return result


def test_webhook_with_official_mentions():
    """Test with official Feishu mentions field

    When a user @mentions a real Feishu user (not just text), the API
    includes a 'mentions' field in the message object.
    """
    print("\n=== Testing with Official Feishu Mentions Field ===\n")

    provider = FeishuBotProvider(
        app_id="test_app_id",
        app_secret="test_secret"
    )

    # Mock event with official mentions field
    mock_event = {
        "type": "im.message.receive_v1",
        "event": {
            "message": {
                "message_id": "om_1234567890",
                "message_type": "text",
                "content": json.dumps({"text": "Hello @Alice"}),
                "mentions": [
                    {
                        "id": "ou_123",
                        "name": "Alice",
                        "type": "user"
                    }
                ],
                "create_time": "1715123456789"
            },
            "sender": {
                "sender_id": "ou_789",
                "sender_type": "user"
            },
            "chat": {
                "chat_id": "oc_1234567890"
            }
        }
    }

    result = provider.receive_message(mock_event)

    print(f"✅ Message parsed successfully: {result is not None}")
    print(f"   Content: {result.get('content', '')[:50]}")
    print(f"   Mentions found: {len(result.get('mentions', []))}")

    mentions = result.get('mentions', [])
    if mentions:
        print(f"   Mentioned users: {[m.get('user_name') for m in mentions]}")
        if any(m.get('user_name') == 'Alice' for m in mentions):
            print("   ✅ @Alice was correctly parsed from official mentions field!")
        else:
            print("   ⚠️  @Alice was NOT found in mentions")
    else:
        print("   ❌ No mentions parsed from official mentions field!")

    return result


def test_multiple_mentions():
    """Test parsing multiple @mentions in one message"""
    print("\n=== Testing Multiple @Mentions ===\n")

    provider = FeishuBotProvider(
        app_id="test_app_id",
        app_secret="test_secret"
    )

    # Message with multiple text-based @mentions
    mock_event = {
        "type": "im.message.receive_v1",
        "event": {
            "message": {
                "message_id": "om_1234567890",
                "message_type": "text",
                "content": json.dumps({"text": "@支持者 @反对者 请两位都发表看法"}),
                "create_time": "1715123456789"
            },
            "sender": {
                "sender_id": "ou_123456",
                "sender_type": "user"
            },
            "chat": {
                "chat_id": "oc_1234567890"
            }
        }
    }

    result = provider.receive_message(mock_event)

    print(f"✅ Message parsed successfully: {result is not None}")
    print(f"   Content: {result.get('content', '')}")

    mentions = result.get('mentions', [])
    print(f"   Mentions found: {len(mentions)}")
    print(f"   Mentioned users: {[m.get('user_name') for m in mentions]}")

    expected = ['支持者', '反对者']
    found = [m.get('user_name') for m in mentions]
    success = all(name in found for name in expected)

    if success:
        print(f"   ✅ All expected mentions ({expected}) were parsed!")
    else:
        print(f"   ⚠️  Some mentions missing. Expected: {expected}, Found: {found}")

    return result


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("Feishu @Mention Parsing Test Suite (After Fix)")
    print("="*60 + "\n")

    test_real_feishu_webhook_structure()
    test_webhook_with_official_mentions()
    test_multiple_mentions()

    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    print("\nThe fix addresses the following issue:")
    print("- BEFORE: message.get('message', {}).get('message_type')")
    print("- AFTER:  message.get('message_type')")
    print("\nThis aligns with actual Feishu webhook structure where")
    print("'message' is the direct object, not nested under 'message.message'.")
    print("\n" + "="*60 + "\n")


if __name__ == "__main__":
    main()
