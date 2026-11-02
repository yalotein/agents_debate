#!/usr/bin/env python3
"""
测试用户直接发消息 @mention 中断功能

测试场景：
1. 启动辩论，等待 AI 开始发言
2. 用户在飞书群内 @提及某个 bot
3. 验证：当前 AI 中断，被 @ 的 bot 响应

已实现功能：
✅ 用户直接发消息 @mention 中断
❌ 用户引用回复中断（待实现）

测试时间：2026-08-13
"""

import os
import sys
import argparse
import time
import threading


def print_test_banner():
    """打印测试横幅"""
    print("\n" + "=" * 70)
    print("🧪 用户 @mention 中断测试")
    print("=" * 70)
    print("\n📝 测试说明：")
    print("   1. 本测试验证用户直接发消息 @mention 中断功能")
    print("   2. 待实现：用户引用回复中断")
    print("\n🎯 测试步骤：")
    print("   1. 启动辩论，等待 bot 开始发言")
    print("   2. 在飞书群内输入：@反对者 继续 或 @支持者 你怎么看")
    print("   3. 观察当前 bot 是否中断，被 @ 的 bot 是否响应")
    print("\n⏸️  按 Ctrl+C 停止测试\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Authorize Feishu polling, model calls, and posts",
    )
    if not parser.parse_args([] if argv is None else argv).confirm_live:
        print("No Feishu activity started. Re-run with --confirm-live to authorize live activity.")
        return 2

    # Keep imports and path mutation behind the explicit live-activity gate.
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.core.config import DebateConfig, TerminationConfig, AgentConfig, AIProvider
    from agents_debate.agents.feishu_agent import FeishuDebateAgent
    from agents_debate.providers.feishu_provider import MultiFeishuBotManager
    from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient
    from agents_debate.utils.llm import create_llm_client

    print_test_banner()

    # 获取配置
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
    if not chat_id:
        print("❌ 错误: 请设置 FEISHU_GROUP_CHAT_ID 环境变量")
        return 1

    topic = "AI will surpass human intelligence within 10 years"

    # Bot 名称映射
    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}

    # Stance 映射
    stance_mapping = {"Bot_1": "support", "Bot_2": "oppose", "Bot_3": "neutral"}

    # 创建 bot manager
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()

    if not bots:
        print("❌ 错误: 未找到飞书 bots，请检查环境变量")
        return 1

    print(f"✅ 找到 {len(bots)} 个飞书 bots")

    # 创建 LLM 客户端
    provider_name = os.getenv("AI_PROVIDER", "minimax")
    if provider_name == "minimax":
        llm_client = create_llm_client(provider=AIProvider.MINIMAX)
        print(f"✅ LLM ready: {provider_name}")
    else:
        print("❌ 暂只支持 minimax provider")
        return 1

    # 创建 agents
    print("\n🎭 创建 agents...")
    agents = []
    bot_ids = list(bots.keys())

    for i, bot_id in enumerate(bot_ids):
        bot = bots[bot_id]
        bot_name = f"Bot_{i+1}"
        stance = stance_mapping.get(bot_name, "neutral")
        role_name = bot_name_mapping.get(bot_name, bot_name)

        agent = FeishuDebateAgent(
            name=bot_name,
            feishu_provider=bot,
            chat_id=chat_id,
            llm_client=llm_client,
            stance=stance,
            role=f"{role_name} expert",
            post_speech_delay=3.0,
        )
        agents.append(agent)
        print(f"  ✓ {bot_name} = {role_name} ({stance})")

    # 启动 LongPoll 客户端
    print("\n📡 启动 LongPoll 客户端...")
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("❌ 未找到 longpoll 客户端")
        return 1

    print(f"✅ {len(longpoll_client.clients)} 个 longpoll 客户端就绪")

    # 启动轮询（1秒间隔，快速检测）
    poll_thread = threading.Thread(
        target=lambda: longpoll_client.start_polling_all(
            chat_id, poll_interval=1, ignore_history=False  # 1秒轮询间隔
        ),
        daemon=True,
    )
    poll_thread.start()
    print("✅ LongPoll 在后台运行 (轮询间隔: 1秒)")
    time.sleep(2)  # 等待轮询稳定

    # 配置辩论
    print("\n⚙️ 配置辩论...")
    agent_configs = [AgentConfig(name=a.name, stance=a.stance, role=a.role) for a in agents]

    config = DebateConfig(
        topic=topic,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=10),
        shuffle_speakers=True,
        ai_provider=AIProvider.MINIMAX,
    )

    # 创建 orchestrator
    orchestrator = DebateOrchestrator(
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager,
        bot_name_mapping=bot_name_mapping,
        post_speech_delay=3.0,
    )

    prebuilt_agents = {a.name: a for a in agents}
    orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

    # 运行测试
    print("\n" + "=" * 70)
    print("🎯 测试开始")
    print("=" * 70)
    print("\n📝 请在飞书群内操作：")
    print("   1. 等待任意 bot 开始发言")
    print("   2. 输入：@反对者 继续 或 @支持者 你怎么看")
    print("   3. 观察当前 bot 是否中断，被 @ 的 bot 是否响应")
    print("\n⏸️  按 Ctrl+C 停止测试\n")

    print("=" * 70)
    print("🎯 功能状态：")
    print("   ✅ 用户直接发消息 @mention 中断 - 已实现")
    print("   ❌ 用户引用回复中断 - 待实现")
    print("=" * 70)

    try:
        orchestrator.run_debate()

        print("\n" + "=" * 70)
        print("✅ 测试完成")
        print("=" * 70)
        return 0

    except KeyboardInterrupt:
        print("\n⏹️ 测试已停止")
        return 0
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
