#!/usr/bin/env python3
"""
Test @mention detection with different message formats
"""

import re

def test_mention_detection():
    """Test various @mention formats"""
    print("=== @Mention Detection Test ===\n")

    # Different message formats to test
    test_messages = [
        "@反对者 你怎么看？",
        "周晓 @反对者 你先",
        "@支持者 请继续",
        "@Bot_1 继续",
        "@中立者 发表一下",
    ]

    # Pattern from the code
    text_at_pattern = r'@(支持者|反对者|中立者|Bot_\d+|[\w一-鿿]+)'

    display_to_internal = {
        "支持者": "Bot_1",
        "反对者": "Bot_2",
        "中立者": "Bot_3"
    }

    for msg in test_messages:
        print(f"Message: {msg}")
        matches = re.findall(text_at_pattern, msg)
        print(f"  Matches: {matches}")

        if matches:
            for match in matches:
                internal_name = display_to_internal.get(match, match)
                print(f"  → @{match} maps to {internal_name}")
        print()

if __name__ == "__main__":
    test_mention_detection()
