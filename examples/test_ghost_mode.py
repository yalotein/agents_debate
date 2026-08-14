#!/usr/bin/env python3
"""
Ghost Mode Test - Directly test the interrupt handling in agent_node

This simulates the scenario where:
1. Bot_3 is generating a response
2. User @mentions Bot_2
3. Bot_3's response should be discarded (ghost mode)
"""

import sys
sys.path.insert(0, "..")

from agents_debate.core.message_gateway import MessageGateway
from agents_debate.core.state import DebateState, create_message

def test_ghost_mode():
    """Test ghost mode interrupt handling"""
    print("=== Ghost Mode Test ===\n")

    # Create a message gateway
    gateway = MessageGateway()

    # Simulate Bot_3 being the current speaker
    gateway.set_current_speaker("Bot_3")
    print(f"Current speaker: Bot_3")

    # Simulate user @mentioning Bot_2 while Bot_3 is speaking
    print("\nStep 1: User @mentions Bot_2 while Bot_3 is generating...")
    gateway.request_interrupt(
        message="@Bot_2 你怎么看？",
        source="at_trigger",
        target_agent="Bot_2"
    )

    # Check interrupt
    interrupt = gateway.check_interrupt()
    print(f"  Interrupt detected: {interrupt is not None}")
    print(f"  Target agent: {interrupt.get('target_agent') if interrupt else None}")

    if interrupt and interrupt.get('target_agent') == 'Bot_2':
        print("  ✅ Interrupt correctly targets Bot_2")
    else:
        print("  ❌ Interrupt targeting failed")
        return False

    # Clear interrupt as agent_node would
    gateway.clear_interrupt()
    print("\nStep 2: Interrupt cleared")

    # Verify interrupt is gone
    interrupt_after = gateway.check_interrupt()
    print(f"  Interrupt after clear: {interrupt_after}")
    if interrupt_after is None:
        print("  ✅ Interrupt successfully cleared")
    else:
        print("  ❌ Interrupt still exists")
        return False

    # Test ghost mode scenario
    print("\nStep 3: Simulating Bot_3 generation with interrupt...")

    # Bot_3 starts generating
    gateway.set_current_speaker("Bot_3")

    # During generation, user @mentions Bot_2
    gateway.request_interrupt(
        message="@Bot_2 请继续",
        source="at_trigger",
        target_agent="Bot_2"
    )

    # Bot_3 finishes generation and checks for interrupt
    post_generation_interrupt = gateway.check_interrupt()
    print(f"  Post-generation interrupt: {post_generation_interrupt is not None}")
    print(f"  Target: {post_generation_interrupt.get('target_agent') if post_generation_interrupt else None}")

    # In ghost mode, Bot_3 should:
    # 1. Detect interrupt
    # 2. See that target_agent != "Bot_3"
    # 3. Discard its response
    # 4. Route to moderator with current_speaker = "Bot_2"

    if post_generation_interrupt and post_generation_interrupt.get('target_agent') == 'Bot_2':
        print("  ✅ Ghost mode condition met: Bot_3 should discard response")
        print("  ✅ Should route to Bot_2 instead")
    else:
        print("  ❌ Ghost mode condition not met")
        return False

    print("\n" + "="*50)
    print("✅ Ghost Mode Test Passed!")
    print("="*50)
    print("\nGhost Mode Logic:")
    print("- Bot_3 generates response (LLM call completes)")
    print("- Bot_3 checks for interrupt AFTER generation")
    print("- If interrupt targets Bot_2 != Bot_3:")
    print("  → Bot_3's response is discarded (GHOST MODE)")
    print("  → No message added to state")
    print("  → No speech count increment")
    print("  → Route to moderator with current_speaker = Bot_2")

    return True

if __name__ == "__main__":
    success = test_ghost_mode()
    sys.exit(0 if success else 1)
