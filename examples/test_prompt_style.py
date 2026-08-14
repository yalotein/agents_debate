"""
测试 prompt 风格修改效果

验证修改后的 prompt 是否去除了辩论味，说话更自然。
"""

from agents_debate.prompts import (
    DEFAULT_SYSTEM_PROMPT,
    SUPPORT_SYSTEM_PROMPT,
    OPPOSE_SYSTEM_PROMPT,
    OPENING_PROMPT_TEMPLATE,
    RESPONDING_PROMPT_TEMPLATE
)
from agents_debate.prompts.persona_prompts import (
    PERSONA_SYSTEM_PROMPT,
    SPEAKING_PROMPT_TEMPLATE,
    RESPONDING_PROMPT_TEMPLATE as PERSONA_RESPONDING_PROMPT
)


def test_prompts():
    """测试 prompt 是否包含辩论术语"""

    # 应该不包含的辩论术语
    debate_terms = [
        "对方辩友",
        "反驳",
        "opponent",
        "rebuttal",
        "立场",  # 这个可能还在，检查上下文
        "辩论",  # 检查是否过度使用
    ]

    # 应该包含的自然表达
    natural_terms = [
        "讨论",
        "分享",
        "观点",
        "perspective",
        "discuss",
        "share",
    ]

    print("=" * 60)
    print("Prompt 风格测试")
    print("=" * 60)

    # 测试 DEFAULT_SYSTEM_PROMPT
    print("\n1. DEFAULT_SYSTEM_PROMPT:")
    print("-" * 40)
    print(DEFAULT_SYSTEM_PROMPT[:500] + "...")
    print("\n检查辩论术语:")
    for term in debate_terms:
        if term.lower() in DEFAULT_SYSTEM_PROMPT.lower():
            print(f"  ⚠️  包含: {term}")
        else:
            print(f"  ✅ 不包含: {term}")

    # 测试 SUPPORT_SYSTEM_PROMPT
    print("\n2. SUPPORT_SYSTEM_PROMPT:")
    print("-" * 40)
    print(SUPPORT_SYSTEM_PROMPT[:400] + "...")
    print("\n检查辩论术语:")
    for term in debate_terms:
        if term.lower() in SUPPORT_SYSTEM_PROMPT.lower():
            print(f"  ⚠️  包含: {term}")
        else:
            print(f"  ✅ 不包含: {term}")

    # 测试 OPPOSE_SYSTEM_PROMPT
    print("\n3. OPPOSE_SYSTEM_PROMPT:")
    print("-" * 40)
    print(OPPOSE_SYSTEM_PROMPT[:400] + "...")
    print("\n检查辩论术语:")
    for term in debate_terms:
        if term.lower() in OPPOSE_SYSTEM_PROMPT.lower():
            print(f"  ⚠️  包含: {term}")
        else:
            print(f"  ✅ 不包含: {term}")

    # 测试 OPENING_PROMPT_TEMPLATE
    print("\n4. OPENING_PROMPT_TEMPLATE (带参数):")
    print("-" * 40)
    example = OPENING_PROMPT_TEMPLATE.format(
        topic="AI 是否会超越人类",
        description="",
        stance="支持",
        role="技术专家"
    )
    print(example)
    print("\n检查辩论术语:")
    for term in debate_terms:
        if term.lower() in example.lower():
            print(f"  ⚠️  包含: {term}")
        else:
            print(f"  ✅ 不包含: {term}")

    # 检查长度限制是否已移除
    print("\n5. 检查长度限制:")
    print("-" * 40)
    length_terms = ["length", "Length", "字", "words"]
    all_prompts = [
        ("DEFAULT_SYSTEM_PROMPT", DEFAULT_SYSTEM_PROMPT),
        ("OPENING_PROMPT_TEMPLATE", OPENING_PROMPT_TEMPLATE),
        ("RESPONDING_PROMPT_TEMPLATE", RESPONDING_PROMPT_TEMPLATE),
        ("SPEAKING_PROMPT_TEMPLATE", SPEAKING_PROMPT_TEMPLATE),
    ]

    for name, prompt in all_prompts:
        has_length = any(term in prompt for term in length_terms)
        status = "⚠️  仍有长度限制" if has_length else "✅ 已移除长度限制"
        print(f"  {name}: {status}")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    test_prompts()
