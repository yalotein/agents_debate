"""Agent Debate Streamlit GUI

Multi-page layout:
- Home: configure topic, agents (customizable or default), and start debate
- Live: real-time message stream with auto-refresh + human intervention
- Result: debate outcome, summary, and export

Real-time updates use st.fragment(run_every=...) which keeps polling
independent of the main script's run cycle (a plain st.rerun() timer dies as
soon as the script finishes rendering, which is why auto-refresh never fired).
"""

import os
import sys
import json
import hmac
import secrets
import threading
import time
import uuid
from typing import Dict, Any, List, Literal, Optional, cast
from datetime import datetime

# Add parent directory to path to import agents_debate
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import streamlit as st
from dotenv import load_dotenv

from agents_debate.core.config import (
    MAX_INTERRUPT_CHARS,
    MAX_ROLE_CHARS,
    MAX_TOPIC_CHARS,
    SECRET_FIELDS,
    AgentConfig,
    DebateConfig,
    TerminationConfig,
)
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.providers.codex_provider import CodexProvider
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.prompts.provider_rules import (
    DEFAULT_PROVIDER_SYSTEM_RULES,
    get_default_provider_system_rules,
)
from gui.interventions import submit_gui_intervention
from gui.auth_identity import (
    bind_authenticated_memory_scope,
    memory_user_id_from_headers,
)

_ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")

# Page configuration
st.set_page_config(
    page_title="Agent Debate", page_icon="🗣️", layout="wide", initial_sidebar_state="expanded"
)

# --- UI chrome fixes -------------------------------------------------------
# 1) Hide the stock Deploy / Settings buttons (this app is self-hosted only:
#    it shells out to the local `claude` CLI and a local memory DB, so
#    Streamlit Community Cloud deployment is meaningless).
# 2) Suppress the stock "C" keyboard shortcut that opens the Clear-cache
#    dialog mid-text-selection (users hit it while Cmd/Ctrl+C copying debate
#    text). JS must go through components.html: st.markdown sanitizes
#    <script> and renders inside a sandboxed iframe.
st.markdown(
    """
    <style>
      [data-testid="stHeader"] [data-testid="stDeployButton"],
      [data-testid="stStatusWidget"],
      [data-testid="stAppDeployButton"] { display: none; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.html(
    """
    <script>
      const doc = window.parent.document;
      // 1) Kill the clear-cache dialog element itself if it ever appears.
      const style = doc.createElement('style');
      style.textContent = `
        [data-testid="stStatusWidget"], [data-testid="stAppDeployButton"],
        [data-testid="stDeployButton"] { display: none !important; }
        div[data-testid="stDialog"] { display: none !important; }
      `;
      doc.head.appendChild(style);
      // 2) Stop the bare 'c' keydown from reaching Streamlit's shortcut
      //    handler (capture phase on the real document).
      doc.addEventListener('keydown', function (e) {
        if (e.key.toLowerCase() !== 'c') return;
        const t = e.target;
        const inField = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA'
          || t.isContentEditable);
        if (!inField && !e.metaKey && !e.ctrlKey && !e.altKey) {
          e.stopImmediatePropagation();
        }
      }, true);
    </script>
    """,
    width=1,
    unsafe_allow_javascript=True,
)


# Language support
LANGUAGES = {
    "中文": {
        "app_title": "Agent Debate - 多智能体辩论平台",
        "home_welcome": "欢迎使用",
        "home_tagline": "让多个 AI 智能体围绕你的议题开题、交锋、形成结论——全程可干预。",
        "nav_configure": "开一场辩论",
        "nav_live": "辩论实况",
        "nav_result": "辩论结果",
        "nav_feishu": "飞书接入",
        "home_go_configure": "开始配置 →",
        "home_go_live": "查看实况 →",
        "home_go_result": "查看结果 →",
        "home_go_feishu": "查看飞书接入 →",
        "home_card_setup": "输入辩题、挑选智能体、设置轮数",
        "home_card_live_running": "辩论进行中，点击围观或插话",
        "home_card_live_idle": "当前没有进行中的辩论",
        "home_card_result": "已有 {n} 场辩论记录",
        "home_card_feishu": "把辩论搬进飞书群，@机器人即插话",
        "home_recent": "最近的辩论",
        "home_msgs": "条发言",
        "home_consensus": "轮间词汇重合",
        "round_overlap_label": "轮间词汇重合度",
        "round_overlap_help": "相邻完整轮次间辩手用词的 Jaccard 重合度，反映词汇重复/话题重叠，不代表观点一致或达成共识。",
        "round_overlap_unmeasured_help": "本场没有可测量的轮间词汇重合度（至少需要两个都有辩手发言的完整轮次）。",
        "feishu_title": "飞书群辩论接入",
        "feishu_subtitle": "让辩论智能体以多个飞书机器人的身份在群里开辩，群成员 @机器人 即可插话打断。",
        "feishu_status_header": "当前环境状态",
        "feishu_bots_ok": "✓ 已配置 {n} 个机器人",
        "feishu_bots_few": "仅配置 {n} 个机器人，多 Bot 辩论至少需要 2 个",
        "feishu_bots_missing": "未检测到任何机器人配置",
        "feishu_chat_ok": "✓ 已配置群聊 ID",
        "feishu_chat_missing": "未配置群聊 ID (FEISHU_GROUP_CHAT_ID)",
        "feishu_ready_label": "接入就绪",
        "feishu_ready_yes": "✓ 就绪",
        "feishu_ready_no": "未就绪",
        "feishu_steps_header": "五步接入",
        "feishu_steps_body": """1. **创建应用** — 到 [open.feishu.cn](https://open.feishu.cn/) 创建**自建应用**。每个辩论机器人需要一个独立应用（建议 2-4 个：正方 / 反方 / 中立 / 研究员）。
2. **开通权限** — 在应用的「权限管理」中开通 `im:message`（接收群消息）与 `im:message:send_as_bot`（以机器人身份发送）。若用长轮询模式还需 `im:message:group_msg`。
3. **发布应用** — 创建应用版本并发布，管理员审核通过后机器人才能进群。
4. **填写配置** — 把每个应用的 `App ID` / `App Secret` 写入项目根目录的 `.env`（`FEISHU_APP_ID_1` / `FEISHU_APP_SECRET_1`、`FEISHU_APP_ID_2` …），并填入 `FEISHU_GROUP_CHAT_ID`（群的 chat_id，可用 `examples/get_chat_id.py` 获取）。改完重启本应用。
5. **开始群辩** — 运行 `python examples/feishu_debate.py`，机器人就会在群里开辩。群成员 **@机器人名** 即可让对应智能体插话回应。""",
        "feishu_vars_header": "环境变量一览",
        "feishu_vars_body": """| 变量 | 说明 |
|---|---|
| `FEISHU_APP_ID_1..4` | 各机器人的应用 App ID |
| `FEISHU_APP_SECRET_1..4` | 各机器人的应用 Secret |
| `FEISHU_ENCRYPT_KEY_1..4` | 事件订阅加密密钥（可选） |
| `FEISHU_VERIFICATION_TOKEN_1..4` | 事件订阅验证令牌（可选） |
| `FEISHU_GROUP_CHAT_ID` | 辩论所在飞书群的 chat_id |""",
        "feishu_docs_hint": "📖 图文完整教程（含每一步的飞书后台截图标注）：[docs/feishu_setup_guide.md](https://github.com/yalotein/agents_debate/blob/main/docs/feishu_setup_guide.md) · @mention 打断机制见 [FEISHU_MENTION_GUIDE.md](https://github.com/yalotein/agents_debate/blob/main/docs/FEISHU_MENTION_GUIDE.md)",
        "config_section": "⚙️ 辩论配置",
        "topic_label": "辩题",
        "topic_help": "用一句话写出你想讨论的问题；越具体，越容易围绕依据展开讨论。补充背景可写在下方。",
        "topic_too_long": "辩题不能超过 {max_chars} 个字符",
        "decision_brief_label": "讨论背景与目标（所有 Agent 可见）",
        "decision_brief_help": "补充为什么讨论、已知背景、讨论范围或限制，以及希望重点回答什么。如果你要做决定，也请写出要做的决定和最看重的标准。内容会传给所有 Agent 并保存在辩论记录中；群开场消息最多展示前 2,000 字。可自由填写，也可留空。",
        "decision_brief_placeholder": "讨论目的：……\n已知背景或资料：……\n讨论范围或限制：……\n希望重点回答：……\n希望结果包含：……",
        "decision_brief_example_title": "示例：怎样补充讨论背景",
        "decision_brief_example_body": "**辩题：** 团队是否应把某个新工具用于代码审查？\n\n**讨论背景：** 目前代码审查主要由工程师手动完成，团队想了解新工具可能带来的收益和风险。\n\n**讨论范围：** 重点比较审查质量、误报、数据权限和维护成本；暂不讨论采购决定。\n\n**希望结果包含：** 支持与反对的主要依据、尚不确定的事项，以及一个低风险的验证办法。\n\n这是可修改的示例。请只填写你愿意发送给辩手并保存在辩论记录中的信息。",
        "decision_brief_privacy": "隐私提示：辩题、背景和发言会发送给本机配置的 CLI 模型，并保存在服务器辩论记录中。开启联网检索时，Agent 也可能把检索词发送给搜索服务。请勿填写不适合外发或保存的敏感信息。",
        "speech_count_hint": "本场最多约 {n} 次 Agent 发言（{agents} 位参与者 × {rounds} 轮）；提前结束会减少发言次数。实际耗时取决于模型响应和检索速度。",
        "result_how_to_read": "先看下面的结论，再按需查看发言记录和引用来源。结论是模型生成的分析，不代表已核实的事实；请重点检查证据、适用条件和仍未解决的问题。",
        "result_brief_label": "本场决策背景",
        "result_roles_label": "参与者与分析视角",
        "live_controls_help": "暂停会等当前发言完成后暂停；继续会恢复；停止会终止当前发言并保存已完成内容。插话可让 Agent 优先回应你的问题。",
        "duplicate_agent_names": "智能体名称必须唯一（不区分大小写）",
        "max_rounds_label": "最大轮数",
        "max_rounds_help": "辩论的最大轮数（1-20）",
        "shuffle_speakers_label": "每轮随机发言顺序",
        "shuffle_speakers_help": "随机调整每轮智能体发言顺序，减少顺序偏差",
        "early_termination_label": "允许提前终止",
        "early_termination_help": "达到轮间词汇重合阈值，或流控模型判断适合结束时，提前终止辩论。词汇重合不等于观点一致。",
        "agent_mode_label": "智能体设置",
        "agent_mode_default": "默认（3 个：支持 / 反对 / 中立）",
        "agent_mode_custom": "自定义",
        "agent_count_label": "智能体数量",
        "agent_count_help": "参与辩论的智能体数量（2-6）",
        "agent_name_label": "名称",
        "agent_stance_label": "立场",
        "stance_support": "支持",
        "stance_oppose": "反对",
        "stance_neutral": "中立",
        "agent_desc_label": "角色 / 专业视角（作为 persona 提供给 Agent）",
        "start_button": "🚀 开始辩论",
        "stop_button": "⏹️ 停止辩论",
        "pause_button": "⏸️ 暂停",
        "resume_button": "▶️ 继续",
        "running": "运行中",
        "paused": "已暂停",
        "stopped": "已停止",
        "not_started": "未开始",
        "finished": "已完成",
        "stopping": "正在停止…",
        "paused_hint": "辩论已暂停：当前 agent 完成本次发言后，下一位将不再开始，直到你点「继续」。",
        "stopping_hint": "正在停止：已终止当前 agent 的发言，稍候状态会变为已完成。",
        "speaking_ellipsis": "正在思考…",
        "interrupt_switch": "⛔ {cut} 的发言被打断，{next} 正在回应你的消息…",
        "interrupt_next": "⛔ 已打断，{next} 正在回应你的消息…",
        "interrupt_broadcast": "📨 已发送打断消息，下一位发言的 agent 会先回应你。",
        "pending_mention": "📬 有你的 @ 消息待处理，{agent} 将优先发言。",
        "settings_section": "高级设置",
        "model_label": "CLI 模型",
        "timeout_label": "单次发言超时（秒）",
        "cli_unavailable": "{provider} 不可用，请确认服务器已安装并登录",
        "cli_available": "✓ {provider} 可用，可以开始辩论",
        "debater_provider": "辩手 CLI",
        "codex_research_note": "网页搜索使用 Codex CLI 的联网搜索工具；只读沙箱仍限制文件写入。",
        "timing_estimate": "⏱️ 时间预估：每次发言约 1–5 分钟，整场辩论通常需要 15–60 分钟。",
        "memory_semantic_scope_warning": "已配置 agents_memory。网页端关闭目前仅支持 tenant 范围的语义索引。未配置可信身份请求头和服务端身份密钥时，网页端为单用户模式，使用配置的 tenant 和 user。配置后，网页端将按受信任登录代理提供的用户身份隔离记忆，身份缺失时不会启动带记忆的辩论。",
        "persona_hint": "角色可以代表不同专业视角。写清它要分析什么、重点检查什么；尽量不要在角色描述里预先规定结论。",
        "agent_rules_section": "固定规则（此辩手）",
        "agent_rules_input": "System Prompt 固定规则",
        "agent_rules_help": "每位辩手初始使用与当前默认 prompt 完全相同的规则文本，但各自独立保存；修改这里只影响当前辩手。清空后恢复当前默认规则。姓名、角色、立场会继续由上方配置自动注入，讨论历史按轮次动态传入。",
        "search_status_disabled": "未启用联网搜索",
        "search_status_unknown": "无法确认本次是否实际调用了搜索工具",
        "search_status_failed": "观察到搜索调用，但搜索失败",
        "search_status_empty": "观察到搜索调用，但没有返回来源链接",
        "search_status_sources": "观察到搜索调用，返回 {count} 个来源链接",
        "search_panel_header": "🔎 搜索记录",
        "search_results_label": "搜索工具返回的来源（不代表已引用或支持论点）",
        "flow_llm_section": "流控 LLM（提前终止判断 + 最终总结）",
        "flow_llm_hint": "辩论 Agent 由上方选择的 CLI 驱动，不使用此配置。此处的 LLM 仅用于评估讨论是否适合提前结束；其终止判断与界面显示的轮间词汇重合度是不同指标。不配置则使用内置规则。最终结论由裁判在上方选择的 CLI 上生成。",
        "flow_llm_provider": "供应商",
        "flow_llm_model": "模型",
        "flow_llm_key": "API Key",
        "flow_llm_key_help": "也可通过环境变量 {PROVIDER}_API_KEY 或 MODERATOR_LLM_API_KEY 提供",
        "enable_research_label": "允许 Agent 联网检索",
        "web_tools_note": "开启后会向 CLI 提供联网搜索工具，并要求 Agent 检索事实性主张；模型可能漏调工具或遇到搜索失败，因此不保证每轮都有成功的搜索记录。找到或引用链接也不代表来源支持该主张。关闭后会禁用搜索工具，并要求 Agent 不要声称检索或核验过。",
        "live_title": "实况",
        "status_label": "状态",
        "current_round_label": "当前轮数",
        "current_stage_label": "当前阶段",
        "message_stage_round": "阶段：{stage} · 第 {round} 轮",
        "stage_init": "初始化",
        "stage_opening": "开篇陈述",
        "stage_rebuttal": "反驳",
        "stage_counter": "回应",
        "stage_additional": "补充论证",
        "stage_closing": "总结陈词",
        "stage_concluded": "已结束",
        "messages_label": "辩论消息",
        "no_messages_running": "🔄 辩论进行中，等待第一个发言……",
        "no_messages": "💭 暂无消息。回到「配置」页开始一场辩论。",
        "intervention_label": "💬 人为干预",
        "intervention_inactive": "💬 人为干预：辩论未在运行。开始一场辩论后即可在此插话或打断。",
        "intervention_input": "输入 @Agent名 或直接输入消息打断辩论：",
        "intervention_send": "发送",
        "intervention_rejected": "消息过长或辩论已停止，未发送。",
        "intervention_tip": "以 @Agent名 开头可指定某个 Agent 回应，否则广播给所有 Agent。",
        "agent_not_found": "未找到 Agent '{name}'。可用：{available}",
        "sent_toast": "✅ 已发送！{target}",
        "broadcast": "广播给所有 Agent",
        "to_agent": "→ @{name}",
        "result_title": "结果",
        "no_history": "还没有已完成的辩论。开始一场辩论后，结果会显示在这里。",
        "archive_select_hint": "上方有已保存的辩论记录。请展开“历史辩论”，选择一场并点击“查看”恢复结果。",
        "archive_label": "历史辩论",
        "archive_pick": "选择一场历史辩论",
        "archive_load": "查看",
        "archive_empty": "outputs/ 目录下暂无历史辩论记录。",
        "archive_skipped": "有 {n} 条归档无法读取（格式损坏或不受支持）；其他归档仍可查看。",
        "transcript_label": "📝 完整记录",
        "result_sources_label": "📚 引用来源",
        "result_sources_empty": "本场辩论没有提取到引用来源。",
        "source_url_responded": "URL 响应正常（非事实核验）",
        "source_format_only": "仅格式检查（未访问）",
        "source_malformed": "格式无效",
        "source_panel_header": "📚 来源（{count}）— 🟢 URL 响应正常（非事实核验）：{verified_count} · 🟡 仅格式检查（未访问）· 🔴 格式无效",
        "success_banner": "✅ 辩论已完成",
        "archive_completed_status": "已完成",
        "archive_aborted_status": "已中止（部分记录）",
        "archive_error_status": "运行失败（部分记录）",
        "archive_unknown_status": "状态未知",
        "failed_banner": "❌ 辩论失败",
        "summary_label": "📊 总结",
        "conclusion_label": "🎯 结论",
        "memory_recall_label": "🧠 记忆回溯（agents_memory）",
        "memory_recall_active": "记忆回溯已启用 — 调查编号 {inv}；下方为注入给智能体的记忆上下文。",
        "export_button": "💾 导出 JSON",
        "export_ok": "已导出到 {path}",
        "archive_save_failed": "辩论已完成，但结果归档失败。请检查磁盘空间和 outputs 目录权限，修复后可在结果页重试导出。",
        "debate_setup_failed": "无法启动辩论。请检查配置、CLI 登录状态和流控模型配置后重试。",
        "proxy_identity_missing": "可信登录代理身份缺失或无效；辩论未启动。",
        "memory_identity_missing": "共享记忆需要可信登录代理身份。辩论未启动；请配置可信身份请求头和密钥。",
        "debate_error": "辩论失败，敏感异常详情已省略。请检查配置、供应商状态后重试。",
        "archive_load_failed": "无法读取这条归档；它可能已损坏或格式不受支持。",
        "archive_export_failed": "无法导出辩论归档。请检查磁盘空间和 outputs 目录权限。",
        "backend_running": "后台辩论进行中，已自动跳到实况页……",
        "runtime_unavailable": "此辩论不属于当前浏览器会话，无法查看或控制。请返回主页或配置页面。",
    },
    "English": {
        "app_title": "Agent Debate - Multi-Agent Debate Platform",
        "home_welcome": "Welcome to",
        "home_tagline": "Watch multiple AI agents argue and rebut over your topic, with human interrupts all the way.",
        "nav_configure": "New debate",
        "nav_live": "Live",
        "nav_result": "Results",
        "nav_feishu": "Feishu",
        "home_go_configure": "Configure debate →",
        "home_go_live": "Open live debate →",
        "home_go_result": "View results →",
        "home_go_feishu": "Set up Feishu →",
        "home_card_setup": "Pick a topic, agents, and rounds",
        "home_card_live_running": "Debate in progress — watch or jump in",
        "home_card_live_idle": "No debate running right now",
        "home_card_result": "{n} archived debates",
        "home_card_feishu": "Run debates in a Feishu group; @bot to intervene",
        "home_recent": "Recent debates",
        "home_msgs": "msgs",
        "home_consensus": "round overlap",
        "round_overlap_label": "Round vocabulary overlap",
        "round_overlap_help": "Jaccard overlap of debater vocabulary across adjacent complete rounds. It reflects repeated wording/topic overlap, not agreement or consensus.",
        "round_overlap_unmeasured_help": "No round-vocabulary overlap could be measured (at least two complete rounds with debater speech are required).",
        "feishu_title": "Feishu Group Integration",
        "feishu_subtitle": "Debate agents run as multiple Feishu bots in a group chat; members @ a bot to make that agent respond.",
        "feishu_status_header": "Current environment",
        "feishu_bots_ok": "✓ {n} bots configured",
        "feishu_bots_few": "Only {n} bot configured — multi-bot debates need at least 2",
        "feishu_bots_missing": "No bot configuration detected",
        "feishu_chat_ok": "✓ Group chat ID configured",
        "feishu_chat_missing": "Group chat ID missing (FEISHU_GROUP_CHAT_ID)",
        "feishu_ready_label": "Integration status",
        "feishu_ready_yes": "✓ Ready",
        "feishu_ready_no": "Not ready",
        "feishu_steps_header": "Five-step setup",
        "feishu_steps_body": """1. **Create apps** — On [open.feishu.cn](https://open.feishu.cn/) create **custom apps**. Each debate bot needs its own app (2-4 recommended: pro / con / neutral / researcher).
2. **Grant scopes** — In each app's Permissions page enable `im:message` (receive group messages) and `im:message:send_as_bot` (send as bot). Long-polling mode also needs `im:message:group_msg`.
3. **Publish** — Create a version and publish; the bot can join groups after admin approval.
4. **Fill config** — Put each app's `App ID` / `App Secret` into `.env` (`FEISHU_APP_ID_1` / `FEISHU_APP_SECRET_1`, `FEISHU_APP_ID_2` ...), plus `FEISHU_GROUP_CHAT_ID` (get it via `examples/get_chat_id.py`). Restart this app afterwards.
5. **Debate in the group** — Run `python examples/feishu_debate.py`. Group members **@ a bot's name** to make that agent respond mid-debate.""",
        "feishu_vars_header": "Environment variables",
        "feishu_vars_body": """| Variable | Meaning |
|---|---|
| `FEISHU_APP_ID_1..4` | App ID per bot |
| `FEISHU_APP_SECRET_1..4` | App Secret per bot |
| `FEISHU_ENCRYPT_KEY_1..4` | Event subscription encrypt key (optional) |
| `FEISHU_VERIFICATION_TOKEN_1..4` | Event subscription verification token (optional) |
| `FEISHU_GROUP_CHAT_ID` | chat_id of the debate group |""",
        "feishu_docs_hint": "📖 Full illustrated guide (a screenshot for every step): [docs/feishu_setup_guide.md](https://github.com/yalotein/agents_debate/blob/main/docs/feishu_setup_guide.md) · @mention interrupt mechanics in [FEISHU_MENTION_GUIDE.md](https://github.com/yalotein/agents_debate/blob/main/docs/FEISHU_MENTION_GUIDE.md)",
        "config_section": "⚙️ Debate Configuration",
        "topic_label": "Topic",
        "topic_help": "State the question you want to discuss in one sentence. A specific question makes evidence easier to compare; add context below.",
        "topic_too_long": "Topic must be no longer than {max_chars} characters",
        "decision_brief_label": "Discussion Context and Goal (visible to every agent)",
        "decision_brief_help": "Explain why you are discussing this, what is already known, the scope or constraints, and what you want answered. If you need to make a decision, state it and the criteria that matter most. This text is sent to every agent and saved in the debate archive; the group opening message shows at most the first 2,000 characters. Optional; free-form text is fine.",
        "decision_brief_placeholder": "Purpose of this discussion: ...\nKnown context or materials: ...\nScope or constraints: ...\nWhat I want answered: ...\nWhat I want the result to include: ...",
        "decision_brief_example_title": "Example: Adding useful discussion context",
        "decision_brief_example_body": "**Topic:** Should our team use a new tool for code review?\n\n**Context:** Engineers currently review code manually. The team wants to understand the possible benefits and risks of a new tool.\n\n**Scope:** Compare review quality, false positives, data access, and maintenance cost; do not decide whether to purchase it.\n\n**Requested result:** Main supporting and opposing evidence, unresolved questions, and a low-risk way to evaluate it.\n\nThis is an editable example. Enter only information you are comfortable sending to the agents and saving in the debate archive.",
        "decision_brief_privacy": "Privacy: the topic, brief, and debate messages are sent to the locally configured CLI model and saved in the server's debate archive. With web research enabled, agents may also send search queries to the search service. Do not enter sensitive information that should not be sent or stored.",
        "speech_count_hint": "Up to about {n} agent speeches ({agents} participants × {rounds} rounds); early stopping can reduce this. Actual time depends on model and search response speed.",
        "result_how_to_read": "Start with the conclusion, then review the transcript and cited sources as needed. The conclusion is model-generated analysis, not verified fact; check the evidence, conditions, and unresolved questions.",
        "result_brief_label": "Decision context for this debate",
        "result_roles_label": "Participants and perspectives",
        "live_controls_help": "Pause waits for the current speech to finish; Resume continues; Stop ends the current speech and saves completed content. An intervention asks an agent to respond with priority.",
        "duplicate_agent_names": "Agent names must be unique (case-insensitive)",
        "max_rounds_label": "Max Rounds",
        "max_rounds_help": "Maximum number of debate rounds (1-20)",
        "shuffle_speakers_label": "Shuffle speaker order each round",
        "shuffle_speakers_help": "Randomize the speaker order each round to reduce order bias",
        "early_termination_label": "Allow early termination",
        "early_termination_help": "End early when the round-overlap threshold is reached or the flow-control model judges discussion should stop. Vocabulary overlap is not agreement.",
        "agent_mode_label": "Agent Setup",
        "agent_mode_default": "Default (3 agents: Support / Oppose / Neutral)",
        "agent_mode_custom": "Custom",
        "agent_count_label": "Agent Count",
        "agent_count_help": "Number of agents in the debate (2-6)",
        "agent_name_label": "Name",
        "agent_stance_label": "Stance",
        "stance_support": "Support",
        "stance_oppose": "Oppose",
        "stance_neutral": "Neutral",
        "agent_desc_label": "Role / expertise perspective (passed to the agent as persona)",
        "start_button": "🚀 Start Debate",
        "stop_button": "⏹️ Stop Debate",
        "pause_button": "⏸️ Pause",
        "resume_button": "▶️ Resume",
        "running": "Running",
        "paused": "Paused",
        "stopped": "Stopped",
        "not_started": "Not Started",
        "finished": "Finished",
        "stopping": "Stopping…",
        "paused_hint": "Debate paused: the current agent finishes this speech, then no one starts again until you click Resume.",
        "stopping_hint": "Stopping: the in-flight speech has been aborted; status will flip to Finished shortly.",
        "speaking_ellipsis": "is thinking…",
        "interrupt_switch": "⛔ {cut}'s speech was interrupted; {next} is responding to your message...",
        "interrupt_next": "⛔ Interrupted; {next} is responding to your message...",
        "interrupt_broadcast": "📨 Interrupt sent; the next agent to speak will address it first.",
        "pending_mention": "📬 Your @ message is queued; {agent} will speak next with priority.",
        "settings_section": "Advanced Settings",
        "model_label": "CLI Model",
        "timeout_label": "Speech Timeout (seconds)",
        "cli_unavailable": "{provider} is not available. Make sure it is installed and logged in on the server.",
        "cli_available": "✓ {provider} is available — ready to debate",
        "debater_provider": "Debater CLI",
        "codex_research_note": "Web research uses Codex CLI's live search tool; the read-only sandbox still restricts file writes.",
        "timing_estimate": "⏱️ Timing: each speech takes roughly 1-5 minutes; a full debate typically runs 15-60 minutes.",
        "memory_semantic_scope_warning": "agents_memory is configured. The web app disables the current tenant-only semantic index. Without a trusted identity header and server-side identity secret it is single-user and uses the configured tenant and user. With them, it scopes memory by the authenticated identity supplied by a trusted login proxy, and debates that request memory will not start if identity is missing.",
        "persona_hint": "Roles provide different areas of expertise. Say what each role should analyze and check; avoid telling it what conclusion to reach in advance.",
        "agent_rules_section": "Fixed rules (this debater)",
        "agent_rules_input": "Fixed System Prompt Rules",
        "agent_rules_help": "Each debater starts with the exact fixed-rule text used by the current default prompt, stored independently. Editing this field affects only this debater. Clear it to restore the current default rules. Name, role, and stance are still injected from the fields above; discussion history is supplied dynamically each round.",
        "search_status_disabled": "Web search is disabled",
        "search_status_unknown": "Unable to confirm whether the search tool was called this turn",
        "search_status_failed": "A search call was observed, but it failed",
        "search_status_empty": "A search call was observed, but returned no source links",
        "search_status_sources": "Search call observed; {count} source links returned",
        "search_panel_header": "🔎 Search activity",
        "search_results_label": "Sources returned by search (not necessarily cited or supportive of a claim)",
        "flow_llm_section": "Flow-control LLM (early-stop judgment + final summary)",
        "flow_llm_hint": "Debate agents use the CLI selected above and never use this. This LLM only assesses whether discussion should stop early; its termination judgment is separate from the displayed round-vocabulary-overlap metric. Without it, built-in heuristics are used. The judge writes the final conclusion on the CLI selected above.",
        "flow_llm_provider": "Provider",
        "flow_llm_model": "Model",
        "flow_llm_key": "API Key",
        "flow_llm_key_help": "Can also come from the {PROVIDER}_API_KEY or MODERATOR_LLM_API_KEY env vars",
        "enable_research_label": "Allow Web Research",
        "web_tools_note": "When on, the CLI search tool is enabled and agents are instructed to search for factual claims. A model may skip a tool call or search may fail, so this does not guarantee a successful search in every turn. A link alone does not show that its source supports the claim. When off, the search tool is disabled and agents are told not to claim they searched or verified sources.",
        "live_title": "Live",
        "status_label": "Status",
        "current_round_label": "Current Round",
        "current_stage_label": "Current Stage",
        "message_stage_round": "{stage} · Round {round}",
        "stage_init": "Initializing",
        "stage_opening": "Opening",
        "stage_rebuttal": "Rebuttal",
        "stage_counter": "Counterargument",
        "stage_additional": "Additional arguments",
        "stage_closing": "Closing",
        "stage_concluded": "Concluded",
        "messages_label": "Debate Messages",
        "no_messages_running": "🔄 Debate in progress, waiting for the first speech...",
        "no_messages": "💭 No messages yet. Start a debate from the Configure page.",
        "intervention_label": "💬 Human Intervention",
        "intervention_inactive": "💬 Human intervention: no debate is running. Start one to chat in or interrupt.",
        "intervention_input": "Type @AgentName or a message to interrupt the debate:",
        "intervention_send": "Send",
        "intervention_rejected": "Message is too long or the debate has stopped; it was not sent.",
        "intervention_tip": "Start with @AgentName to target one agent, or send a broadcast to all.",
        "agent_not_found": "Agent '{name}' not found. Available: {available}",
        "sent_toast": "✅ Sent! {target}",
        "broadcast": "Broadcast to all agents",
        "to_agent": "→ @{name}",
        "result_title": "Result",
        "no_history": "No finished debate yet. Start one from the Configure page.",
        "archive_select_hint": "A saved debate is available above. Expand Past debates, select it, and choose Load to restore its result.",
        "archive_label": "Past debates",
        "archive_pick": "Pick a past debate",
        "archive_load": "Load",
        "archive_empty": "No archived debates in outputs/ yet.",
        "archive_skipped": "Skipped {n} unreadable or unsupported archive(s); other archives remain available.",
        "transcript_label": "📝 Full transcript",
        "result_sources_label": "📚 Cited sources",
        "result_sources_empty": "No cited sources were extracted for this debate.",
        "source_url_responded": "URL responded (not fact-checked)",
        "source_format_only": "Format checked only (not fetched)",
        "source_malformed": "Malformed locator",
        "source_panel_header": "📚 Sources ({count}) — 🟢 URL responded (not fact-checked): {verified_count} · 🟡 format checked only (not fetched) · 🔴 malformed locator",
        "success_banner": "✅ Debate finished",
        "archive_completed_status": "Completed",
        "archive_aborted_status": "Aborted (partial record)",
        "archive_error_status": "Failed (partial record)",
        "archive_unknown_status": "Unknown status",
        "failed_banner": "❌ Debate failed",
        "summary_label": "📊 Summary",
        "conclusion_label": "🎯 Conclusion",
        "memory_recall_label": "🧠 Memory recall (agents_memory)",
        "memory_recall_active": "Memory recall active — investigation {inv}; the memory-backed context injected into agents is shown below.",
        "export_button": "💾 Export JSON",
        "export_ok": "Exported to {path}",
        "archive_save_failed": "Debate finished, but its archive could not be saved. Check disk space and outputs-directory permissions, then retry export from Results.",
        "debate_setup_failed": "Unable to start the debate. Check configuration, CLI login status, and flow-control model settings, then retry.",
        "proxy_identity_missing": "The trusted login proxy identity is missing or invalid; debate was not started.",
        "memory_identity_missing": "Shared memory requires a trusted authenticated proxy identity. The debate was not started; configure the trusted identity header and secret.",
        "debate_error": "Debate failed; sensitive exception details were omitted. Check configuration and provider status, then retry.",
        "archive_load_failed": "This archive could not be loaded; it may be corrupt or use an unsupported format.",
        "archive_export_failed": "Could not export the debate archive. Check disk space and outputs-directory permissions.",
        "backend_running": "Debate running in background — jumping to Live page...",
        "runtime_unavailable": "This debate is not available to the current browser session. Return to Home or Configure to continue.",
    },
}

# Default agent presets (used in default mode)
AgentStance = Literal["support", "oppose", "neutral"]

DEFAULT_AGENTS = {
    "中文": [
        {"name": "Agent_1", "stance": "support", "role": "倾向支持：从认可的视角分享观点和依据"},
        {
            "name": "Agent_2",
            "stance": "oppose",
            "role": "倾向质疑：提出疑虑和不同看法，指出潜在问题",
        },
        {
            "name": "Agent_3",
            "stance": "neutral",
            "role": "中立视角：客观分析各方观点，补充被忽略的角度",
        },
    ],
    "English": [
        {
            "name": "Agent_1",
            "stance": "support",
            "role": "Lean supportive: shares views and evidence from an appreciative angle",
        },
        {
            "name": "Agent_2",
            "stance": "oppose",
            "role": "Lean skeptical: raises doubts and concerns, points out potential issues",
        },
        {
            "name": "Agent_3",
            "stance": "neutral",
            "role": "Neutral: weighs all views objectively, adds overlooked angles",
        },
    ],
}


def get_text(lang_code: str, key: str) -> str:
    """Get localized text"""
    return LANGUAGES[lang_code].get(key, key)


# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------


def _current_session_id() -> Optional[str]:
    """Current Streamlit server session id.

    A full browser refresh may create a new Streamlit session id. It is useful
    for distinguishing concurrently connected sessions, but is not a durable
    browser identity. Returns None outside a script run (tests, bare import).
    """
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import (
            get_script_run_ctx,
        )

        return getattr(get_script_run_ctx(), "session_id", None)
    except Exception:
        return None


def _browser_locale() -> Optional[str]:
    """Locale the browser reports (Accept-Language derived), or None.

    Never raises: outside a script run (tests, bare import) streamlit
    refuses to serve st.context, and the language default must stay
    derivable there too.
    """
    try:
        locale = st.context.locale
        return locale if isinstance(locale, str) else None
    except Exception:
        return None


def _gui_archive_dir():
    """Return the archive directory for the authenticated GUI principal."""
    from agents_debate.utils.export import get_outputs_dir

    root = get_outputs_dir()
    proxy_identity_configured = bool(
        os.getenv("AGENTS_DEBATE_TRUSTED_USER_HEADER", "").strip()
        or os.getenv("AGENTS_DEBATE_USER_ID_SECRET", "").strip()
    )
    if not proxy_identity_configured:
        return root

    principal_id = st.session_state.get("authenticated_principal_id")
    if not principal_id:
        return None
    scoped = root / "users" / principal_id
    scoped.mkdir(mode=0o700, parents=True, exist_ok=True)
    return scoped


def _default_language(locale: Optional[str]) -> str:
    """Map a browser locale onto the GUI languages, defaulting to Chinese.

    Chinese for zh*, English for en*, the old hard-coded default (Chinese)
    for anything else or nothing — a first-visit default only; the sidebar
    selector still wins afterwards.
    """
    normalized = (locale or "").lower()
    if normalized.startswith("zh"):
        return "中文"
    if normalized.startswith("en"):
        return "English"
    return "中文"


def restored_max_rounds(runtime_store: Dict[str, Any], fallback: int) -> int:
    """Return the configured round limit retained with a live server run."""
    value = runtime_store.get("max_rounds", fallback)
    return value if isinstance(value, int) and value > 0 else fallback


def restore_completed_runtime_session(session_state, runtime: Dict[str, Any]) -> bool:
    """Restore a finished server-side run into a fresh Streamlit session."""
    runner = runtime.get("runner")
    if runner is None or runner.status not in ("finished", "error"):
        return False

    session_state.debate_running = False
    session_state.debate_paused = False
    session_state.debate_finished = True
    session_state.debate_result = runner.result

    if runner.status == "finished":
        result = runner.result or {}
        final_state = result.get("state") or {}
        gateway = getattr(runtime.get("orchestrator"), "message_gateway", None)
        archive_path, archive_error = persist_runtime_archive(runtime, final_state, gateway)
        if archive_path:
            session_state.last_export_path = archive_path
        session_state.archive_save_error = archive_error
        session_state.max_rounds = restored_max_rounds(runtime, session_state.max_rounds)
        session_state.debate_messages = (
            final_state.get("messages", []) or session_state.debate_messages
        )
        session_state.current_round = final_state.get("current_round", session_state.current_round)
        stage = final_state.get("current_stage", session_state.current_stage)
        session_state.current_stage = getattr(stage, "value", stage)

    return True


def persist_runtime_archive(
    runtime: Dict[str, Any], final_state: Dict[str, Any], gateway=None, aborted: bool = False
):
    """Persist a finished or crashed run once, including when a refreshed session restores it."""
    lock = get_runtime_store()["lock"]
    with lock:
        if runtime.get("archive_save_attempted"):
            return runtime.get("archive_path"), bool(runtime.get("archive_save_error"))
        runtime["archive_save_attempted"] = True
        try:
            from agents_debate.utils.export import DebateExporter, debate_state_is_aborted

            aborted = (
                aborted
                or debate_state_is_aborted(final_state)
                or bool(gateway and gateway.check_stop())
            )
            runtime["archive_path"] = DebateExporter.export_to_json(
                final_state,
                aborted=aborted,
                output_dir=runtime.get("archive_output_dir"),
            )
            runtime["archive_save_error"] = False
        except Exception:
            runtime["archive_save_error"] = True
        return runtime.get("archive_path"), bool(runtime.get("archive_save_error"))


def select_runtime_for_session(
    runs: Dict[str, Dict[str, Any]],
    current_session_id: Optional[str],
    preferred_key: Optional[str] = None,
    run_id: Optional[str] = None,
    authenticated_principal_id: Optional[str] = None,
    owner_token: Optional[str] = None,
) -> tuple[Optional[str], Optional[Dict[str, Any]]]:
    """Select a runtime owned by this session or trusted authenticated user.

    A run id is only a locator. When a runtime has a trusted proxy principal,
    the current request must have the same principal; otherwise a local run
    belongs to its originating Streamlit session or to whoever holds its
    unguessable owner token (kept in the URL so a refresh reattaches).
    """

    def owned_by_current_request(runtime: Dict[str, Any]) -> bool:
        owner_principal = runtime.get("owner_principal_id")
        if owner_principal:
            return bool(
                authenticated_principal_id
                and hmac.compare_digest(owner_principal, authenticated_principal_id)
            )
        if current_session_id and runtime.get("owner_session_id") == current_session_id:
            return True
        expected_token = runtime.get("owner_token")
        return bool(
            owner_token and expected_token and hmac.compare_digest(expected_token, owner_token)
        )

    if run_id:
        for run_key, runtime in runs.items():
            if runtime.get("run_id") == run_id and owned_by_current_request(runtime):
                return run_key, runtime
    key = preferred_key or current_session_id
    if key and key in runs:
        runtime = runs[key]
        if owned_by_current_request(runtime):
            return key, runtime
    return None, None


def prune_completed_runtimes(runs: Dict[str, Dict[str, Any]], keep: int = 20) -> None:
    """Bound retained graph/provider objects while preserving recent refreshes."""
    completed = sorted(
        (
            (key, runtime)
            for key, runtime in runs.items()
            if runtime.get("runner") is not None and runtime["runner"].status != "running"
        ),
        key=lambda item: item[1].get("started_at", 0),
    )
    for key, _runtime in completed[: max(0, len(completed) - keep)]:
        runs.pop(key, None)


def initialize_session_state():
    """Initialize Streamlit session state"""
    defaults = {
        # First visit: default from the browser locale (falls back to Chinese)
        "language": _default_language(_browser_locale()),
        "debate_running": False,
        "debate_paused": False,
        "debate_finished": False,
        "archive_save_error": False,
        "debate_messages": [],
        "current_round": 0,
        "current_stage": "init",
        "max_rounds": 5,
        "debate_result": None,
        "debate_runner": None,
        "debate_thread_cfg": None,
        "debate_stopping": False,
        "current_speaker": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    st.session_state.gui_session_id = (
        _current_session_id() or st.session_state.get("gui_session_id") or str(uuid.uuid4())
    )
    try:
        request_headers = st.context.headers
    except Exception:
        request_headers = {}
    had_previous_principal = "authenticated_principal_id" in st.session_state
    previous_principal = st.session_state.get("authenticated_principal_id")
    authenticated_principal_id = memory_user_id_from_headers(
        request_headers,
        header_name=os.getenv("AGENTS_DEBATE_TRUSTED_USER_HEADER", ""),
        secret=os.getenv("AGENTS_DEBATE_USER_ID_SECRET", ""),
    )
    if had_previous_principal and previous_principal != authenticated_principal_id:
        reset_debate_state()
        st.session_state._runtime_key = None
        st.session_state._debate_run_id = None
        st.session_state._debate_owner_token = None
    st.session_state.authenticated_principal_id = authenticated_principal_id

    # Runtime objects (orchestrator / runner / gateway) live in a SERVER-level
    # store, not session_state: st.session_state dies when the browser tab
    # refreshes, but the debate thread keeps running server-side. Without
    # this, a refresh mid-debate orphaned the runner (panel vanished, stream
    # froze) while the debate burned tokens in the background.
    runtime_registry = get_runtime_store()
    try:
        query_run_id = st.query_params.get("debate")
        query_owner_token = st.query_params.get("owner")
    except Exception:
        query_run_id = query_owner_token = None
    with runtime_registry["lock"]:
        runtime_key, runtime = select_runtime_for_session(
            runtime_registry["runs"],
            st.session_state.gui_session_id,
            st.session_state.get("_runtime_key"),
            query_run_id,
            st.session_state.authenticated_principal_id,
            query_owner_token or st.session_state.get("_debate_owner_token"),
        )
    st.session_state._runtime_unavailable = bool(query_run_id and runtime is None)
    if runtime is not None and runtime_key != st.session_state.gui_session_id:
        st.session_state._runtime_key = runtime_key

    if runtime is not None and runtime.get("orchestrator") is not None:
        st.session_state.orchestrator = runtime["orchestrator"]
        st.session_state.debate_runner = runtime["runner"]
        st.session_state.debate_thread_cfg = runtime["thread_cfg"]
        st.session_state._debate_run_id = runtime.get("run_id")
        st.session_state._debate_owner_token = runtime.get("owner_token")
        st.session_state.message_gateway = runtime["orchestrator"].message_gateway
        runner = runtime["runner"]
        still_running = runner is not None and runner.status == "running"
        if still_running:
            # A debate is alive server-side: reattach the UI to it. Only the
            # session that started it keeps control; other sessions spectate.
            st.session_state.debate_running = True
            st.session_state.max_rounds = restored_max_rounds(runtime, st.session_state.max_rounds)
        elif runner is not None and runner.status in ("finished", "error"):
            # Finished while the tab was away: restore the result and its
            # transcript/round metrics into this fresh browser session.
            if not st.session_state.debate_finished:
                restore_completed_runtime_session(st.session_state, runtime)
    else:
        st.session_state.orchestrator = None
        st.session_state.message_gateway = MessageGateway()


@st.cache_resource
def get_runtime_store():
    """Thread-safe registry of independent server-side debate runtimes."""
    return {"runs": {}, "lock": threading.RLock()}


class DebateRunner:
    """Thread-safe bridge between the debate worker thread and the UI thread.

    Background threads have no ScriptRunContext, so writes to st.session_state
    from the worker go to a global mock object and are never seen by the UI.
    The worker therefore reports progress/completion through this plain object,
    and the UI thread polls the LangGraph checkpoint for live messages
    (see sync_debate_messages).
    """

    def __init__(self):
        self.status = "running"  # "running" | "finished" | "error"
        self.result = None
        self.error = None
        self.final_synced = False


def reset_debate_state():
    """Reset debate state"""
    st.session_state.debate_running = False
    st.session_state.debate_paused = False
    st.session_state.debate_finished = False
    st.session_state.debate_messages = []
    st.session_state.current_round = 0
    st.session_state.current_stage = "init"
    st.session_state.debate_result = None
    st.session_state.debate_runner = None
    st.session_state.debate_thread_cfg = None
    st.session_state._finish_rerun_sent = False
    st.session_state.debate_stopping = False
    st.session_state.current_speaker = None
    st.session_state.orchestrator = None

    # Never clear another browser's live run. A new debate receives its own
    # gateway and registry entry; completed entries remain reattachable.
    st.session_state.message_gateway = MessageGateway()


# ---------------------------------------------------------------------------
# Debate control
# ---------------------------------------------------------------------------


def start_debate(
    config: DebateConfig,
    provider_config: Optional[dict] = None,
    provider_type: str = "claude_code",
) -> bool:
    """Start a debate using the selected local CLI ProviderAgent."""
    try:
        headers = st.context.headers
    except Exception:
        headers = {}
    proxy_identity_configured = bool(
        os.getenv("AGENTS_DEBATE_TRUSTED_USER_HEADER", "").strip()
        or os.getenv("AGENTS_DEBATE_USER_ID_SECRET", "").strip()
    )
    if proxy_identity_configured and not st.session_state.get("authenticated_principal_id"):
        st.error(get_text(st.session_state.get("language", "中文"), "proxy_identity_missing"))
        return False
    if not bind_authenticated_memory_scope(
        config,
        headers,
        trusted_header=os.getenv("AGENTS_DEBATE_TRUSTED_USER_HEADER", ""),
        identity_secret=os.getenv("AGENTS_DEBATE_USER_ID_SECRET", ""),
        memory_dsn_configured=bool(os.getenv("AGENTS_MEMORY_DSN", "").strip()),
    ):
        st.error(get_text(st.session_state.get("language", "中文"), "memory_identity_missing"))
        return False

    runtime_registry = get_runtime_store()
    session_id = st.session_state.gui_session_id
    with runtime_registry["lock"]:
        own_runtime = runtime_registry["runs"].get(session_id)
        if (
            own_runtime
            and own_runtime.get("runner") is not None
            and own_runtime["runner"].status == "running"
        ):
            st.info(get_text(st.session_state.get("language", "中文"), "backend_running"))
            return False
    reset_debate_state()

    config.provider_config = provider_config or {}

    orchestrator = DebateOrchestrator(
        use_provider_agent=True,
        provider_type=provider_type,
        message_gateway=MessageGateway(),
    )

    try:
        orchestrator.setup(config)
        st.session_state.orchestrator = orchestrator
        st.session_state.message_gateway = orchestrator.message_gateway
        run_id = uuid.uuid4().hex
        owner_token = secrets.token_urlsafe(32)
        st.session_state._runtime_key = session_id
        st.session_state._debate_run_id = run_id
        st.session_state._debate_owner_token = owner_token
        archive_dir = _gui_archive_dir()
        with runtime_registry["lock"]:
            prune_completed_runtimes(runtime_registry["runs"])
            runtime_registry["runs"][session_id] = {
                "orchestrator": orchestrator,
                "runner": None,
                "thread_cfg": None,
                "owner_session_id": session_id,
                "owner_principal_id": st.session_state.get("authenticated_principal_id"),
                "archive_output_dir": str(archive_dir) if archive_dir is not None else None,
                "run_id": run_id,
                "owner_token": owner_token,
                "max_rounds": config.termination.max_rounds,
                "started_at": time.monotonic(),
            }
        try:
            # Streamlit assigns a new session id after a full reload. The
            # run id selects this debate; the owner token keeps control.
            st.query_params["debate"] = run_id
            st.query_params["owner"] = owner_token
        except Exception:
            pass
        st.session_state.debate_running = True
        st.session_state.max_rounds = config.termination.max_rounds
        return True
    except Exception:
        st.error(get_text(st.session_state.get("language", "中文"), "debate_setup_failed"))
        return False


def memory_recall_info(orchestrator) -> Dict[str, Any]:
    """Snapshot of the memory recall a debate used, for the result page.

    Empty dict when memory was disabled (the result-page expander is hidden).
    """
    client = getattr(orchestrator, "memory_client", None)
    if not (client and getattr(client, "enabled", False)):
        return {}
    return {
        "enabled": True,
        "investigation_id": getattr(client, "investigation_id", None),
        "context_used": getattr(client, "last_memory_summary", "") or "",
    }


def finalize_worker_after_exception(orchestrator, thread_cfg, error: str, runtime=None):
    """Map a worker-thread exception onto the runner's terminal state.

    The stop button kills the in-flight CLI subprocess, and the graph can
    unwind with an exception even though the user asked for a normal stop
    (e.g. the kill races a node that was not checking stop). A
    stop-requested exception is finished-on-stop — partial state from the
    checkpoint, success=True, so the UI shows the finished banner — while
    anything else is a real crash.

    Returns (status, result, error): status "finished" or "error"; result is
    the debate_result dict for finished, else None; error is None for
    finished, else a fixed sanitized failure message. A real crash still
    archives the checkpoint's partial transcript as aborted into *runtime*.
    """
    gateway = getattr(orchestrator, "message_gateway", None)
    stop_requested = False
    if gateway is not None:
        try:
            stop_requested = bool(gateway.check_stop())
        except Exception:
            stop_requested = False

    if not stop_requested:
        if runtime is not None:
            try:
                partial = getattr(orchestrator.graph.get_state(thread_cfg), "values", None) or {}
            except Exception:
                partial = {}
            if partial.get("messages"):
                persist_runtime_archive(runtime, partial, gateway, aborted=True)
        return "error", None, "Debate run failed; exception details omitted"

    final_state: Dict[str, Any] = {}
    try:
        snap = orchestrator.graph.get_state(thread_cfg)
        final_state = getattr(snap, "values", None) or {}
    except Exception:
        final_state = {}
    # These read state["agents"]/state["topic"] and raise on the empty
    # fallback state; finalize itself must never raise, or the worker thread
    # dies with the runner stuck on "running".
    try:
        conclusion = orchestrator._extract_conclusion(final_state)
    except Exception:
        conclusion = "(Failed to generate conclusion)"
    try:
        summary = orchestrator._create_summary(final_state)
    except Exception:
        summary = {}
    result = {
        "success": True,
        "state": final_state,
        "conclusion": conclusion,
        "summary": summary,
        "memory": memory_recall_info(orchestrator),
    }
    return "finished", result, None


def run_debate_thread(config: DebateConfig):
    """Run debate in a background thread.

    The worker NEVER touches st.session_state (background threads have no
    ScriptRunContext, so such writes land in a mock object invisible to the
    UI). It reports through the shared DebateRunner instead; the UI thread
    picks up messages/rounds via sync_debate_messages() and the final result
    via runner.status.
    """
    runner = DebateRunner()
    st.session_state.debate_runner = runner
    orchestrator = st.session_state.orchestrator
    # The orchestrator owns the thread id, so the UI polls the checkpoint this
    # run actually writes to.
    thread_cfg = orchestrator.thread_config()
    # Mirror into the server-level store so a browser refresh can reattach.
    # This session owns the debate: others that open mid-debate spectate.
    runtime_key = st.session_state.gui_session_id
    st.session_state._runtime_key = runtime_key
    archive_dir = _gui_archive_dir()
    runtime_registry = get_runtime_store()
    with runtime_registry["lock"]:
        prune_completed_runtimes(runtime_registry["runs"])
        runtime = runtime_registry["runs"][runtime_key] = {
            "orchestrator": orchestrator,
            "runner": runner,
            "thread_cfg": thread_cfg,
            "owner_session_id": runtime_key,
            "owner_principal_id": st.session_state.get("authenticated_principal_id"),
            "archive_output_dir": str(archive_dir) if archive_dir is not None else None,
            "run_id": st.session_state.get("_debate_run_id"),
            "owner_token": st.session_state.get("_debate_owner_token"),
            "max_rounds": st.session_state.max_rounds,
            "started_at": time.monotonic(),
        }

    def debate_worker():
        try:
            from agents_debate.core.state import create_initial_state

            initial_state = create_initial_state(
                topic=config.topic,
                agents=[agent.model_dump() for agent in config.agents],
                config=config.model_dump(exclude=SECRET_FIELDS),
            )
            initial_state["config"]["termination"] = config.termination.model_dump()

            # The transcript and conclusion are rendered in the browser. Do
            # not echo private debate text into shared Streamlit service logs.
            from agents_debate.utils.display import suppress_debate_content_output

            with suppress_debate_content_output():
                orchestrator.graph.invoke(initial_state, config=thread_cfg)

            snap = orchestrator.graph.get_state(thread_cfg)
            final_state = snap.values or {}
            runner.result = {
                "success": True,
                "state": final_state,
                "conclusion": orchestrator._extract_conclusion(final_state),
                "summary": orchestrator._create_summary(final_state),
                "memory": memory_recall_info(orchestrator),
            }
            runner.status = "finished"
        except Exception as e:
            status, result, err = finalize_worker_after_exception(
                orchestrator, thread_cfg, str(e), runtime
            )
            runner.status = status
            if result is not None:
                runner.result = result
            runner.error = err

    st.session_state.debate_thread_cfg = thread_cfg
    thread = threading.Thread(target=debate_worker, daemon=True)
    thread.start()


def sync_debate_messages() -> bool:
    """Pull live debate messages from the LangGraph checkpoint (UI thread).

    Returns:
        True if the debate just transitioned to finished (caller may want to rerun)
    """
    runner = st.session_state.debate_runner
    if not runner:
        return False

    just_finished = False

    # Live state from the checkpoint: messages AND round both need syncing
    # (round advances while agents are still generating, with no new message)
    thread_cfg = st.session_state.debate_thread_cfg
    if thread_cfg and st.session_state.orchestrator and st.session_state.orchestrator.graph:
        try:
            snap = st.session_state.orchestrator.graph.get_state(thread_cfg)
            state = snap.values or {}
            messages = state.get("messages", [])
            if len(messages) > len(st.session_state.debate_messages):
                # Keep locally injected UI messages (e.g. human interrupts)
                # that sit at the tail of the stream ahead of new checkpoints.
                local_tail = [
                    m
                    for m in st.session_state.debate_messages[len(messages) :]
                    if m.get("role") == "human_interrupt"
                ]
                st.session_state.debate_messages = messages + local_tail
            st.session_state.current_round = state.get(
                "current_round", st.session_state.current_round
            )
            stage = state.get("current_stage", st.session_state.current_stage)
            st.session_state.current_stage = getattr(stage, "value", stage)
            # Who is generating right now (set by agent nodes via message_gateway)
            st.session_state.current_speaker = state.get("current_speaker", None)
        except Exception:
            pass

    # Worker completion
    if runner.status in ("finished", "error") and not runner.final_synced:
        runner.final_synced = True
        st.session_state.debate_running = False
        st.session_state.debate_paused = False
        st.session_state.debate_finished = True
        st.session_state.debate_stopping = False
        just_finished = True
        if runner.status == "finished":
            st.session_state.debate_result = runner.result
            final_state = (runner.result or {}).get("state", {})
            st.session_state.debate_messages = (
                final_state.get("messages", []) or st.session_state.debate_messages
            )
            st.session_state.current_round = final_state.get(
                "current_round", st.session_state.current_round
            )
            stage = final_state.get("current_stage", st.session_state.current_stage)
            st.session_state.current_stage = getattr(stage, "value", stage)
            # Persist the finished debate so it survives page refreshes and
            # shows up in the Result page's history list.
            runtime_store = get_runtime_store()
            runtime_key = getattr(st.session_state, "_runtime_key", None)
            with runtime_store["lock"]:
                runtime = runtime_store["runs"].get(runtime_key, {})
            path, save_error = persist_runtime_archive(
                runtime, final_state, getattr(st.session_state, "message_gateway", None)
            )
            if path:
                st.session_state.last_export_path = path
            st.session_state.archive_save_error = save_error
        else:
            st.session_state.debate_result = {"success": False, "error": runner.error}

    return just_finished


def source_badge(resource: Dict[str, Any], lang_code: str = "English") -> tuple:
    """(badge, label) for one cited resource.

    Green means the URL responded successfully over HTTP (not that its claims
    are factual); amber means only the locator shape was checked; red means
    the locator is malformed. An explicitly malformed locator stays red even
    if a stale or imported archive also marks it verified.
    """
    if lang_code not in LANGUAGES:
        lang_code = "English"
    if resource.get("format_valid") is False:
        return "🔴", get_text(lang_code, "source_malformed")
    if resource.get("verified"):
        return "🟢", get_text(lang_code, "source_url_responded")
    if resource.get("format_valid"):
        return "🟡", get_text(lang_code, "source_format_only")
    return "🔴", get_text(lang_code, "source_malformed")


def tag_badge(msg: Dict[str, Any]) -> str:
    """Badge text for a speech that broke the round+evidence tag contract.

    The speech prompt asks every reason to end with a
    "(R<n> | evidence: ...)" tag; the transcript records non-compliance as
    message metadata and this surfaces it as a visible badge.
    """
    meta = msg.get("metadata") or {}
    if meta.get("tag_compliance") is False:
        return "⚠️ missing (R<n> | evidence: …) tags"
    return ""


def web_research_label(activity: Dict[str, Any], lang_code: str) -> str:
    """Human-readable search activity label based only on observed events."""
    status = activity.get("status")
    if status == "disabled":
        return get_text(lang_code, "search_status_disabled")
    if status == "failed":
        return get_text(lang_code, "search_status_failed")
    if status == "called_no_sources":
        return get_text(lang_code, "search_status_empty")
    if status == "sources_returned":
        return get_text(lang_code, "search_status_sources").format(
            count=len(activity.get("sources") or [])
        )
    return get_text(lang_code, "search_status_unknown")


def plain_markdown(text: Any) -> str:
    """Debater markdown: `![a](u)` renders as a link and `$` as a dollar sign, not math."""
    return str(text).replace("![", "!\\[").replace("$", "\\$")


def render_message(msg: Dict[str, Any]) -> None:
    """Render a single debate message as a chat bubble"""
    agent_name = msg.get("agent_name", "Unknown")
    content = plain_markdown(msg.get("content", ""))
    role = msg.get("role", "")
    timestamp = msg.get("timestamp", "")
    lang = getattr(st, "session_state", {}).get("language", "中文")
    stage = msg.get("stage")
    stage = getattr(stage, "value", stage)
    round_number = msg.get("round_number")
    stage_caption = ""
    if stage:
        stage_text = get_text(lang, f"stage_{stage}")
        if round_number is not None:
            stage_caption = get_text(lang, "message_stage_round").format(
                stage=stage_text, round=round_number
            )

    if timestamp:
        try:
            dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            time_str = dt.strftime("%H:%M:%S")
        except Exception:
            time_str = timestamp[:8] if len(timestamp) >= 8 else timestamp
    else:
        time_str = ""

    if role == "system":
        st.info(f"🔧 **System**: {content}")
    elif role == "human_interrupt":
        target = (msg.get("metadata") or {}).get("target", "all")
        target_tag = "all" if target == "all" else f"@{target}"
        with st.chat_message("user", avatar="🧑"):
            st.markdown(f"**🧑 你** → {target_tag} `[{time_str}]`", unsafe_allow_html=False)
            st.markdown(content, unsafe_allow_html=False)
    elif role == "moderator":
        if agent_name == "Judge":
            with st.chat_message("assistant", avatar="⚖️"):
                st.markdown(f"**⚖️ Judge** `[{time_str}]`", unsafe_allow_html=False)
                if stage_caption:
                    st.caption(stage_caption)
                st.markdown(content, unsafe_allow_html=False)
        else:
            with st.chat_message("assistant", avatar="🎯"):
                st.markdown(f"**🎯 Moderator** `[{time_str}]`", unsafe_allow_html=False)
                if stage_caption:
                    st.caption(stage_caption)
                st.markdown(content, unsafe_allow_html=False)
    elif agent_name == "Human":
        with st.chat_message("user", avatar="🧑"):
            st.markdown(content, unsafe_allow_html=False)
    else:
        stance = getattr(msg.get("agent_stance"), "value", msg.get("agent_stance")) or ""
        avatar = {"support": "👍", "oppose": "👎", "neutral": "🤔"}.get(stance, "💬")
        stance_tag = f"`{get_text(lang, f'stance_{stance}')}` " if stance else ""
        with st.chat_message("assistant", avatar=avatar):
            st.markdown(f"**{agent_name}** {stance_tag}`[{time_str}]`", unsafe_allow_html=False)
            if stage_caption:
                st.caption(stage_caption)
            badge = tag_badge(msg)
            if badge:
                st.caption(badge)
            st.markdown(content, unsafe_allow_html=False)
            resources = msg.get("resources", [])
            research = (msg.get("metadata") or {}).get("web_research")
            if resources or research:
                verified_count = sum(1 for r in resources if source_badge(r, lang)[0] == "🟢")
                panel_header = (
                    get_text(lang, "source_panel_header").format(
                        count=len(resources), verified_count=verified_count
                    )
                    if resources
                    else get_text(lang, "search_panel_header")
                )
                with st.expander(panel_header):
                    if research:
                        st.caption(web_research_label(research, lang))
                        search_sources = research.get("sources") or []
                        if search_sources:
                            st.caption(get_text(lang, "search_results_label"))
                            for source in search_sources[:10]:
                                url = source.get("url")
                                title = source.get("title") or url or "Source"
                                if isinstance(url, str) and url.startswith(("https://", "http://")):
                                    st.link_button(str(title)[:120], url)
                    for res in resources:
                        badge, label = source_badge(res, lang)
                        st.caption(f"- {badge} {res.get('title', 'Untitled')} ({label})")


# ===========================================================================
# Page 1: Configure & Start
# ===========================================================================


def render_agent_config(lang_code: str) -> List[AgentConfig]:
    """Render agent setup section, returns list of AgentConfig"""

    def t(key):
        return get_text(lang_code, key)

    mode = st.radio(
        t("agent_mode_label"),
        options=["default", "custom"],
        format_func=lambda v: t("agent_mode_default") if v == "default" else t("agent_mode_custom"),
        horizontal=True,
        key="agent_mode",
    )

    agents: List[AgentConfig] = []

    def render_agent_rules(index: int, agent_name: str, scope: str) -> str:
        search_enabled = bool(st.session_state.get("enable_research_input", True))
        default_rules = get_default_provider_system_rules(search_enabled)
        rule_key = f"agent_system_rules_{scope}_{index}"
        if st.session_state.get(rule_key) in {
            None,
            DEFAULT_PROVIDER_SYSTEM_RULES,
            get_default_provider_system_rules(search_enabled=False),
        }:
            st.session_state[rule_key] = default_rules
        with st.expander(f"🧩 {agent_name} · {t('agent_rules_section')}"):
            rules = st.text_area(
                t("agent_rules_input"),
                help=t("agent_rules_help"),
                max_chars=12_000,
                height=180,
                key=rule_key,
            )
        return rules.strip() or default_rules

    if mode == "default":
        for i, preset in enumerate(DEFAULT_AGENTS[lang_code]):
            system_rules = render_agent_rules(i, preset["name"], "default")
            agents.append(
                AgentConfig(
                    name=preset["name"],
                    stance=cast(AgentStance, preset["stance"]),
                    role=preset["role"],
                    system_rules=system_rules,
                )
            )
        st.caption(" | ".join(f"{a['name']} ({a['stance']})" for a in DEFAULT_AGENTS[lang_code]))
    else:
        count = st.slider(
            t("agent_count_label"),
            min_value=2,
            max_value=6,
            value=3,
            help=t("agent_count_help"),
            key="custom_agent_count",
        )

        # Keep custom agent definitions stable across reruns
        if "custom_agents" not in st.session_state or len(st.session_state.custom_agents) != count:
            base = DEFAULT_AGENTS[lang_code]
            st.session_state.custom_agents = [
                {
                    "name": base[i]["name"] if i < len(base) else f"Agent_{i+1}",
                    "stance": base[i]["stance"] if i < len(base) else "neutral",
                    "role": base[i]["role"] if i < len(base) else "Participant",
                    "system_rules": get_default_provider_system_rules(
                        bool(st.session_state.get("enable_research_input", True))
                    ),
                }
                for i in range(count)
            ]

        stance_options: List[AgentStance] = ["support", "oppose", "neutral"]
        stance_labels: Dict[AgentStance, str] = {
            "support": "👍 support",
            "oppose": "👎 oppose",
            "neutral": "🤔 neutral",
        }

        for i in range(count):
            agent_def = st.session_state.custom_agents[i]
            with st.container(border=True):
                col1, col2 = st.columns([1, 2])
                with col1:
                    agent_def["name"] = st.text_input(
                        t("agent_name_label"),
                        value=agent_def["name"],
                        max_chars=80,
                        key=f"agent_name_{i}",
                    )
                    agent_def["stance"] = st.selectbox(
                        t("agent_stance_label"),
                        options=stance_options,
                        format_func=lambda stance: stance_labels[stance],
                        index=stance_options.index(agent_def["stance"]),
                        key=f"agent_stance_{i}",
                    )
                with col2:
                    agent_def["role"] = st.text_area(
                        t("agent_desc_label"),
                        value=agent_def["role"],
                        height=140,
                        max_chars=MAX_ROLE_CHARS,
                        key=f"agent_role_{i}",
                    )
                agent_def["system_rules"] = render_agent_rules(
                    i, agent_def["name"] or f"Agent_{i+1}", "custom"
                )
            agents.append(
                AgentConfig(
                    name=agent_def["name"] or f"Agent_{i+1}",
                    stance=agent_def["stance"],
                    role=agent_def["role"],
                    system_rules=agent_def["system_rules"],
                )
            )

    return agents


def build_debate_config(
    topic: str,
    agents: List[AgentConfig],
    max_rounds: int,
    shuffle_speakers: bool,
    enable_early_termination: bool,
    flow_control=None,
    description: Optional[str] = None,
) -> DebateConfig:
    """Build the run configuration from the visible setup controls."""
    return DebateConfig(
        topic=topic,
        description=(description or "").strip() or None,
        agents=agents,
        termination=TerminationConfig(
            max_rounds=max_rounds,
            enable_early_termination=enable_early_termination,
        ),
        flow_control=flow_control,
        shuffle_speakers=shuffle_speakers,
    )


def validate_debate_setup(topic: str, agents: List[AgentConfig]) -> Optional[str]:
    """Return a localized message key if the visible setup cannot be started."""
    normalized_topic = topic.strip()
    if not normalized_topic:
        return "topic_help"
    if len(normalized_topic) > MAX_TOPIC_CHARS:
        return "topic_too_long"
    normalized_names = [
        (agent.name.strip() or f"Agent_{index}").casefold()
        for index, agent in enumerate(agents, start=1)
    ]
    if len(normalized_names) != len(set(normalized_names)):
        return "duplicate_agent_names"
    return None


def page_configure():
    """Configure & start page"""
    lang_code = st.session_state.language

    def t(key):
        return get_text(lang_code, key)

    st.header(t("config_section"))

    provider_type = st.selectbox(
        t("debater_provider"),
        options=["claude_code", "codex"],
        format_func=lambda value: "Claude Code CLI" if value == "claude_code" else "Codex CLI",
        key="debater_provider_input",
    )
    # Backend availability, checked once per render and reused by the start button.
    cli_provider = ClaudeCodeProvider() if provider_type == "claude_code" else CodexProvider()
    cli_available = cli_provider.is_available()
    cli_name = "Claude Code CLI" if provider_type == "claude_code" else "Codex CLI"
    if not cli_available:
        st.error(f"⚠️ {t('cli_unavailable').format(provider=cli_name)}")
    else:
        st.success(t("cli_available").format(provider=cli_name))
    st.caption(t("timing_estimate"))
    if os.getenv("AGENTS_MEMORY_DSN", "").strip():
        st.warning(t("memory_semantic_scope_warning"))

    topic = st.text_input(
        t("topic_label"),
        placeholder=t("topic_help"),
        max_chars=MAX_TOPIC_CHARS,
        key="topic_input",
    )
    decision_brief = st.text_area(
        t("decision_brief_label"),
        placeholder=t("decision_brief_placeholder"),
        help=t("decision_brief_help"),
        max_chars=10_000,
        height=180,
        key="decision_brief_input",
    )
    with st.expander(t("decision_brief_example_title")):
        st.markdown(t("decision_brief_example_body"))
    st.caption(t("decision_brief_privacy"))

    col_a, col_b = st.columns(2)
    with col_a:
        max_rounds = st.slider(
            t("max_rounds_label"),
            min_value=1,
            max_value=20,
            value=5,
            help=t("max_rounds_help"),
            key="max_rounds_input",
        )
    with col_b:
        shuffle_speakers = st.checkbox(
            t("shuffle_speakers_label"),
            value=False,
            help=t("shuffle_speakers_help"),
            key="shuffle_speakers_input",
        )

    agents = render_agent_config(lang_code)
    st.caption(
        t("speech_count_hint").format(
            n=len(agents) * max_rounds, agents=len(agents), rounds=max_rounds
        )
    )

    # Advanced settings
    with st.expander(f"🔧 {t('settings_section')}"):
        col1, col2 = st.columns(2)
        with col1:
            if provider_type == "claude_code":
                cli_model = st.selectbox(
                    t("model_label"),
                    options=["sonnet", "opus", "haiku"],
                    index=0,
                    key="cli_model_input",
                )
            else:
                cli_model = (
                    st.text_input(
                        t("model_label"),
                        value="",
                        placeholder="Codex CLI default",
                        max_chars=200,
                        key="codex_model_input",
                    ).strip()
                    or None
                )
            enable_research = st.checkbox(
                t("enable_research_label"),
                value=True,
                key="enable_research_input",
                help=t("web_tools_note"),
            )
            if provider_type == "codex":
                st.caption(t("codex_research_note"))
            enable_early_termination = st.checkbox(
                t("early_termination_label"),
                value=True,
                key="early_termination_input",
                help=t("early_termination_help"),
            )
        with col2:
            speech_timeout = st.slider(
                t("timeout_label"),
                min_value=60,
                max_value=600,
                value=300,
                step=30,
                key="speech_timeout_input",
            )
        st.caption(t("persona_hint"))

        # Flow-control LLM: judges early termination and writes the final
        # summary. Debaters never use this (they run on the Claude Code CLI).
        st.divider()
        st.markdown(f"**🧭 {t('flow_llm_section')}**")
        st.caption(t("flow_llm_hint"))
        fc_col1, fc_col2, fc_col3 = st.columns([1.2, 1.2, 1.6])
        with fc_col1:
            fc_provider = st.selectbox(
                t("flow_llm_provider"),
                options=["(none)", "openrouter", "anthropic", "openai", "minimax"],
                index=(
                    (_FLOW_LLM_PROVIDERS.index(_env_flow_provider()) + 1)
                    if _env_flow_provider() in _FLOW_LLM_PROVIDERS
                    else 0
                ),
                key="flow_llm_provider_input",
            )
        with fc_col2:
            fc_model = st.text_input(
                t("flow_llm_model"),
                value=_env_flow_model(),
                placeholder="e.g. gpt-4o-mini",
                max_chars=200,
                key="flow_llm_model_input",
            )
        with fc_col3:
            fc_key = st.text_input(
                t("flow_llm_key"),
                value="",
                type="password",
                max_chars=4_096,
                help=t("flow_llm_key_help"),
                key="flow_llm_key_input",
            )

    # Flow-control LLM is optional: None unless a provider was selected.
    flow_control = None
    if fc_provider != "(none)":
        from agents_debate.core.config import FlowControlConfig

        flow_control = FlowControlConfig(
            provider=fc_provider,
            model=fc_model.strip() or None,
            api_key=fc_key.strip() or None,
        )

    provider_config = {
        "model": cli_model,
        "timeout": speech_timeout,
        "web_search": enable_research,
    }

    st.divider()

    # A running debate redirects: the Live page owns progress display
    if st.session_state.debate_running:
        st.info(t("backend_running"))
        if st.button(t("live_title"), type="primary"):
            st.switch_page(st.session_state._pg_live)
        return
    if st.button(t("start_button"), type="primary", disabled=not cli_available):
        setup_error = validate_debate_setup(topic, agents)
        if setup_error:
            message = t(setup_error)
            if setup_error == "topic_too_long":
                message = message.format(max_chars=MAX_TOPIC_CHARS)
            st.warning(message)
            st.stop()

        config = build_debate_config(
            topic=topic.strip(),
            agents=agents,
            max_rounds=max_rounds,
            shuffle_speakers=shuffle_speakers,
            enable_early_termination=enable_early_termination,
            flow_control=flow_control,
            description=decision_brief,
        )

        if start_debate(config, provider_config=provider_config, provider_type=provider_type):
            run_debate_thread(config)
            st.switch_page(st.session_state._pg_live)


# Flow-control LLM defaults: prefill from the environment so a configured
# key (e.g. MINIMAX_API_KEY in .env) just works without manual entry.
_FLOW_LLM_PROVIDERS = ["openrouter", "anthropic", "openai", "minimax"]


def _env_flow_provider() -> str:
    explicit = os.getenv("MODERATOR_LLM_PROVIDER", "").strip().lower()
    if explicit in _FLOW_LLM_PROVIDERS:
        return explicit
    # Fall back to whichever legacy provider key exists in the environment.
    for p in _FLOW_LLM_PROVIDERS:
        if os.getenv(f"{p.upper()}_API_KEY"):
            return p
    return ""


def _env_flow_model() -> str:
    model = os.getenv("MODERATOR_LLM_MODEL", "").strip()
    if model:
        return model
    # MiniMax needs its specific model name, not the debate default.
    if _env_flow_provider() == "minimax":
        return os.getenv("MINIMAX_MODEL", "MiniMax-M2.7-highspeed").strip()
    return ""


# ===========================================================================
# Page 2: Live
# ===========================================================================


def page_live():
    """Live debate page: status, controls, messages, human intervention"""
    run_id = st.session_state.get("_debate_run_id")
    if run_id:
        try:
            # `st.switch_page` may drop query params set on Configure. Persist
            # the run selector on Live so reload/duplicate-tab reattaches to
            # this debate instead of guessing among concurrent runs.
            if st.query_params.get("debate") != run_id:
                st.query_params["debate"] = run_id
            owner_token = st.session_state.get("_debate_owner_token")
            if owner_token and st.query_params.get("owner") != owner_token:
                st.query_params["owner"] = owner_token
        except Exception:
            pass
    lang_code = st.session_state.language

    if st.session_state.get("_runtime_unavailable"):
        st.warning(get_text(lang_code, "runtime_unavailable"))

    def t(key):
        return get_text(lang_code, key)

    running = st.session_state.debate_running
    paused = st.session_state.debate_paused

    # Header row: live metrics fragment + controls. The metrics live inside the
    # self-refreshing fragment so round/message counts update during the debate
    # without a manual interaction (the surrounding script only runs on events).
    status_metrics_fragment()

    col4 = st.columns([1])[0]
    with col4:
        if running or paused:
            btn_col1, btn_col2, btn_col3 = st.columns(3)
            with btn_col1:
                if st.button(
                    t("pause_button"),
                    disabled=paused or st.session_state.get("debate_stopping"),
                    use_container_width=True,
                ):
                    st.session_state.message_gateway.request_pause()
                    st.session_state.debate_paused = True
                    st.rerun()
            with btn_col2:
                if st.button(t("resume_button"), disabled=not paused, use_container_width=True):
                    st.session_state.debate_paused = False
                    st.session_state.message_gateway.resume()
                    st.rerun()
            with btn_col3:
                if st.button(t("stop_button"), disabled=not running, use_container_width=True):
                    # 1) Set the stop flag (checked between/after speeches)
                    st.session_state.message_gateway.request_stop()
                    # 2) Kill the in-flight `claude -p` subprocess NOW so the
                    #    current speech aborts immediately instead of minutes later
                    orch = st.session_state.orchestrator
                    if orch and getattr(orch, "agents", None):
                        for agent in orch.agents.values():
                            provider = getattr(agent, "provider", None)
                            if provider is not None and hasattr(provider, "stop"):
                                provider.stop()
                    # 3) Release a paused debate so the stop is observable
                    st.session_state.message_gateway.pause_event.set()
                    st.session_state.debate_stopping = True
                    st.rerun()

    st.caption(t("live_controls_help"))

    st.divider()

    # Visible feedback for pause/stop so the buttons don't feel unresponsive
    if st.session_state.get("debate_stopping"):
        st.warning(t("stopping_hint"))
    elif paused:
        st.info(t("paused_hint"))

    # ---- Messages column (self-refreshing fragment, full width) ----
    live_messages_fragment()

    st.divider()

    # ---- Intervention bar pinned at the bottom of the page, horizontal ----
    # Scrolling the message stream ends here, so the input is always where the
    # reading stops.
    render_intervention_panel(lang_code)


@st.fragment(run_every=2.0)
def status_metrics_fragment():
    """Self-refreshing status metrics row (status / round / messages).

    Lives in a fragment so the round counter and message count tick up live
    while agents are generating — the surrounding page only reruns on user
    interaction, which is why these previously appeared frozen.
    """

    def t(key):
        return get_text(st.session_state.language, key)

    running = st.session_state.debate_running
    paused = st.session_state.debate_paused

    col1, col2, col3, col4 = st.columns([1, 1, 1, 1])
    with col1:
        if st.session_state.get("debate_stopping"):
            status = f"🟠 {t('stopping')}"
        elif running and not paused:
            status = f"🟢 {t('running')}"
        elif paused:
            status = f"🟡 {t('paused')}"
        elif st.session_state.debate_finished:
            status = f"🏁 {t('finished')}"
        else:
            status = f"⚪ {t('not_started')}"
        st.metric(t("status_label"), status)
    with col2:
        st.metric(
            t("current_round_label"),
            f"{st.session_state.current_round}/{st.session_state.max_rounds}",
        )
    with col3:
        st.metric(t("messages_label"), len(st.session_state.debate_messages))
    with col4:
        stage = st.session_state.get("current_stage", "init")
        st.metric(t("current_stage_label"), t(f"stage_{stage}"))


@st.fragment(run_every=2.0)
def live_messages_fragment():
    """Auto-refreshing message stream.

    st.fragment(run_every=...) reruns this function on a timer independently
    of the main script cycle — this is what makes live updates actually work
    (a script-level rerun timer dies as soon as the script finishes rendering,
    which is why the old auto-refresh never fired without manual Refresh
    clicks). While the debate runs, each tick polls the LangGraph checkpoint
    for new messages.
    """
    just_finished = False
    if st.session_state.debate_running:
        just_finished = sync_debate_messages()

    def t(key):
        return get_text(st.session_state.language, key)

    if not st.session_state.debate_messages:
        if st.session_state.debate_running:
            st.info(t("no_messages_running"))
            # Nobody has spoken yet: still show who is warming up.
            render_speaker_indicator(t)
        else:
            st.info(t("no_messages"))
        return

    for msg in st.session_state.debate_messages:
        render_message(msg)

    # Speaking indicator sits right below the newest message so it reads as a
    # continuation of the conversation ("who is talking now").
    if st.session_state.debate_running:
        render_speaker_indicator(t)

    # Debate just finished: promote this fragment tick to a full app rerun so
    # the status metrics / control buttons refresh too. One-shot per debate
    # (guard resets in reset_debate_state when a new debate starts) - without
    # the guard the tick would trigger reruns forever after finish.
    if just_finished and not st.session_state.get("_finish_rerun_sent"):
        st.session_state._finish_rerun_sent = True
        st.rerun(scope="app")


def render_speaker_indicator(t):
    """Show who is generating right now, with interrupt feedback.

    - Normal:  spinner-style line "Agent_3 is thinking…"
    - Interrupt pending: message about who was interrupted and who takes over
    """
    gw = st.session_state.message_gateway
    speaker = st.session_state.get("current_speaker")

    # Pending @mention interrupts: who got cut off, who is queued to respond
    try:
        status = gw.get_status()
    except Exception:
        status = {}

    interrupt_info = None
    head = gw.check_interrupt() if status.get("interrupt_requested") else None
    if head:
        interrupt_info = {"target": head.get("target_agent"), "message": head.get("message")}

    # Find who has queued @mention messages (they'll speak next with priority)
    queued_speaker = None
    if st.session_state.orchestrator and st.session_state.orchestrator.agents:
        for name in st.session_state.orchestrator.agents:
            try:
                if gw.has_pending_messages(name):
                    queued_speaker = name
                    break
            except Exception:
                pass

    if interrupt_info:
        target = interrupt_info.get("target")
        if target:
            # Someone specific was @mentioned: they take over next
            if speaker and target != speaker:
                st.warning(t("interrupt_switch").format(cut=speaker, next=target))
            else:
                st.warning(t("interrupt_next").format(next=target))
        else:
            st.warning(t("interrupt_broadcast"))
    elif queued_speaker:
        st.info(t("pending_mention").format(agent=queued_speaker))

    if speaker and st.session_state.debate_running:
        st.markdown(f"🔄 **{speaker}** {t('speaking_ellipsis')}", unsafe_allow_html=False)


def render_intervention_panel(lang_code: str):
    """Human intervention bar — one horizontal row at the bottom of the page."""

    def t(key):
        return get_text(lang_code, key)

    active = st.session_state.debate_running or st.session_state.debate_paused
    with st.container(border=True):
        if not active:
            # Keep the bar visible with an explicit state so the layout doesn't
            # "disappear" between debates.
            st.caption(t("intervention_inactive"))
            return
        agent_names = []
        if st.session_state.orchestrator and st.session_state.orchestrator.agents:
            agent_names = list(st.session_state.orchestrator.agents.keys())

        with st.form("intervention_form", clear_on_submit=True):
            bar_col1, bar_col2, bar_col3 = st.columns([1.1, 3.2, 0.9])
            with bar_col1:
                target = st.selectbox(
                    t("intervention_label"),
                    options=["all"] + agent_names,
                    format_func=lambda v: t("broadcast") if v == "all" else f"@{v}",
                    key="intervention_target",
                )
            with bar_col2:
                content = st.text_input(
                    t("intervention_input"),
                    key="intervention_content",
                    max_chars=MAX_INTERRUPT_CHARS,
                )
            with bar_col3:
                # Vertical alignment filler so the button lines up with the input
                st.write("")
                send = st.form_submit_button(
                    t("intervention_send"), type="primary", use_container_width=True
                )

        if send:
            target_agent = None if target == "all" else target
            result, human_msg = submit_gui_intervention(
                gateway=st.session_state.message_gateway,
                orchestrator=st.session_state.orchestrator,
                content=content,
                target_agent=target_agent,
                current_round=st.session_state.current_round,
            )
            if result == "empty":
                st.warning(t("intervention_input"))
            elif result == "rejected":
                st.warning(t("intervention_rejected"))
                return
            else:
                # Persist only accepted input so the visible stream agrees with
                # the gateway's state and the provider's interrupt lifecycle.
                st.session_state.debate_messages = st.session_state.debate_messages + [human_msg]
                st.toast(
                    t("sent_toast").format(
                        target=(
                            t("broadcast") if target == "all" else t("to_agent").format(name=target)
                        )
                    )
                )


# ===========================================================================
# Page 3: Result
# ===========================================================================


def _read_archive_data(path):
    """Load an archive, treating missing schema as legacy v0 and rejecting unknown versions."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Archive is unreadable or malformed") from exc

    from agents_debate.utils.export import ARCHIVE_SCHEMA_VERSION

    version = data.get("schema_version", 0) if isinstance(data, dict) else None
    if type(version) is not int or version not in (0, ARCHIVE_SCHEMA_VERSION):
        raise ValueError("Archive format is unsupported")

    if (
        not isinstance(data, dict)
        or not isinstance(data.get("metadata"), dict)
        or not isinstance(data.get("messages"), list)
        or not isinstance(data.get("termination"), dict)
        or (data.get("conclusion") is not None and not isinstance(data.get("conclusion"), dict))
    ):
        raise ValueError("Archive format is unsupported")
    return data


def _scan_archived_debates() -> tuple[list, int]:
    """Scan archives and return readable entries plus an invalid-file count."""
    out_dir = _gui_archive_dir()
    if out_dir is None:
        return [], 0
    if not out_dir.exists():
        return [], 0
    archives = []
    skipped = 0
    for p in sorted(out_dir.glob("debate_*.json"), reverse=True):
        try:
            data = _read_archive_data(p)
            meta = data.get("metadata", {})
            termination = data.get("termination", {})
            archives.append(
                {
                    "path": str(p),
                    "topic": meta.get("topic", p.stem),
                    "time": meta.get("end_time", "") or meta.get("start_time", ""),
                    "rounds": meta.get("total_rounds", 0),
                    "messages": meta.get("total_messages", 0),
                    "consensus": termination.get("round_vocabulary_overlap"),
                    "consensus_measured": termination.get(
                        "round_vocabulary_overlap_measured", False
                    ),
                    "status": _archive_status(meta),
                }
            )
        except Exception:
            skipped += 1
            continue
    return archives, skipped


def _archive_status(metadata: Dict[str, Any]) -> str:
    """Normalize archive status; legacy archives without one were completed."""
    status = metadata.get("status")
    if status is None:
        return "completed"
    return (
        status
        if isinstance(status, str) and status in {"completed", "aborted", "error"}
        else "unknown"
    )


def _list_archived_debates() -> list:
    """Compatibility helper for callers that only need valid entries."""
    return _scan_archived_debates()[0]


def result_messages(result: Dict[str, Any]) -> list:
    """Read transcript messages from either live or archived result shape."""
    messages = result.get("messages")
    if messages:
        return list(messages)
    state = result.get("state") or {}
    return list(state.get("messages") or [])


def result_resources(result: Dict[str, Any]) -> list:
    """Collect unique cited resources from live state or archive payload."""
    resources = result.get("resources") or []
    if isinstance(resources, dict):
        resources = resources.get("all_resources") or []
    if not resources:
        resources = []
        for message in result_messages(result):
            if isinstance(message, dict):
                resources.extend(message.get("resources") or [])

    unique = []
    seen = set()
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        key = resource.get("doi") or resource.get("url") or resource.get("title")
        if key and key not in seen:
            seen.add(key)
            unique.append(resource)
    return unique


def _load_archived_result(path: str) -> Optional[Dict[str, Any]]:
    """Rebuild a debate_result-shaped dict from an archived JSON file."""
    from pathlib import Path

    try:
        output_dir = _gui_archive_dir()
        if output_dir is None:
            return None
        output_root = output_dir.resolve(strict=True)
        archive_path = Path(path).resolve(strict=True)
        archive_path.relative_to(output_root)
        if not archive_path.is_file() or archive_path.suffix.lower() != ".json":
            return None
    except (OSError, ValueError):
        # Treat stale, malformed, or out-of-root selections as unavailable.
        # resolve() also prevents an in-root symlink from escaping outputs/.
        return None

    data = _read_archive_data(archive_path)
    meta = data.get("metadata", {})
    status = _archive_status(meta)
    return {
        "success": status == "completed",
        "archived": True,
        "status": status,
        "conclusion": (data.get("conclusion") or {}).get("content", ""),
        "description": meta.get("description") or "",
        "config": data.get("config") or {},
        "summary": {
            "rounds": meta.get("total_rounds", 0),
            "total_messages": meta.get("total_messages", 0),
            "consensus_level": (data.get("termination", {}) or {}).get("round_vocabulary_overlap"),
            "consensus_measured": (data.get("termination", {}) or {}).get(
                "round_vocabulary_overlap_measured", False
            ),
            "stage": meta.get("final_stage", ""),
            "topic": meta.get("topic", ""),
        },
        "messages": data.get("messages", []),
        "resources": (data.get("resources", {}) or {}).get("all_resources", []),
    }


def page_result():
    """Result page: current debate outcome + browsable archive of past debates"""
    lang_code = st.session_state.language

    def t(key):
        return get_text(lang_code, key)

    st.header(t("result_title"))

    # ---- Past debates (survive page refreshes) ----
    archives, skipped_archives = _scan_archived_debates()
    if skipped_archives:
        st.warning(t("archive_skipped").format(n=skipped_archives))
    if archives:
        with st.expander(f"🗂 {t('archive_label')} ({len(archives)})", expanded=False):
            options = [a["path"] for a in archives]

            def _fmt(path: str) -> str:
                a = next(x for x in archives if x["path"] == path)
                time_str = (a["time"] or "")[:16].replace("T", " ")
                status_label = t(f"archive_{a['status']}_status")
                return (
                    f"{status_label} · {time_str} · {a['topic'][:40]} "
                    f"· R{a['rounds']} · {a['messages']} msgs"
                )

            picked = st.selectbox(
                t("archive_pick"), options=options, format_func=_fmt, key="archive_pick"
            )
            if st.button(t("archive_load")):
                try:
                    st.session_state.debate_result = _load_archived_result(picked)
                    st.session_state.debate_finished = True
                    st.rerun()
                except Exception:
                    st.error(t("archive_load_failed"))
    else:
        st.caption(t("archive_empty"))

    st.divider()

    # ---- Current / selected debate result ----
    result = st.session_state.debate_result
    if not st.session_state.debate_finished or not result:
        st.info(t("archive_select_hint") if archives else t("no_history"))
        return

    if result.get("archived"):
        status_messages = {
            "completed": (st.success, t("success_banner")),
            "aborted": (st.warning, t("archive_aborted_status")),
            "error": (st.error, t("archive_error_status")),
            "unknown": (st.warning, t("archive_unknown_status")),
        }
        status = result.get("status", "unknown")
        show_status, status_text = status_messages.get(status, status_messages["unknown"])
        show_status(status_text)
    elif result.get("success") and (
        (result.get("state") or {}).get("termination_status", {}).get("reason")
        == "Human requested stop via message gateway"
        or any(
            str(message.get("content", "")).startswith("(Speech failed;")
            for message in (result.get("state") or {}).get("messages", [])
        )
    ):
        st.warning(t("archive_aborted_status"))
    elif result.get("success"):
        st.success(t("success_banner"))
    else:
        st.error(t("debate_error").format(error=result.get("error", "Unknown")))
        return

    if not result.get("archived") and getattr(st.session_state, "archive_save_error", False):
        st.warning(t("archive_save_failed"))

    summary = result.get("summary", {})
    if summary.get("topic"):
        st.subheader(summary["topic"])
    st.caption(t("result_how_to_read"))

    description = result.get("description") or (result.get("state") or {}).get("description")
    if description:
        with st.expander(t("result_brief_label"), expanded=False):
            st.write(description)
    config = result.get("config") or (result.get("state") or {}).get("config") or {}
    participants = config.get("agents") or []
    if participants:
        with st.expander(t("result_roles_label"), expanded=False):
            for participant in participants:
                if not isinstance(participant, dict):
                    continue
                name = participant.get("name", "Agent")
                role = participant.get("role") or participant.get("stance") or ""
                st.markdown(f"**{name}** — {role}", unsafe_allow_html=False)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(t("current_round_label"), summary.get("rounds", 0))
    with col2:
        st.metric(t("messages_label"), summary.get("total_messages", 0))
    with col3:
        # Honest label (plan M5.3): a percentage only when the debate measured
        # a round-vocabulary overlap; legacy archives without the flag keep
        # the old display.
        consensus_measured = summary.get("consensus_measured")
        if consensus_measured is not True or summary.get("consensus_level") is None:
            st.metric(t("round_overlap_label"), "n/a", help=t("round_overlap_unmeasured_help"))
        else:
            st.metric(
                t("round_overlap_label"),
                f"{float(summary['consensus_level']) * 100:.0f}%",
                help=t("round_overlap_help"),
            )
    with col4:
        st.metric("Stage", summary.get("stage", ""))

    with st.expander(t("summary_label"), expanded=False):
        st.json(summary)

    with st.expander(t("conclusion_label"), expanded=True):
        st.markdown(plain_markdown(result.get("conclusion", "")), unsafe_allow_html=False)

    # Memory recall: shown only when the debate actually used agents_memory
    memory_info = result.get("memory") or {}
    if memory_info.get("enabled"):
        with st.expander(t("memory_recall_label"), expanded=False):
            st.caption(
                t("memory_recall_active").format(inv=memory_info.get("investigation_id") or "-")
            )
            if memory_info.get("context_used"):
                st.text(memory_info["context_used"])

    # Current graph results keep their transcript in ``state`` while archive
    # results use the export's normalized top-level ``messages`` list.
    messages = result_messages(result)
    if messages:
        with st.expander(t("transcript_label"), expanded=False):
            for msg in messages:
                if not isinstance(msg, dict):
                    continue
                who = msg.get("agent", msg.get("agent_name", "?"))
                rnd = msg.get("round", msg.get("round_number", ""))
                stage = msg.get("stage", "")
                stage = getattr(stage, "value", stage)
                round_tag = f" `R{rnd}`" if rnd else ""
                stage_tag = f" · {stage}" if stage and stage != "init" else ""
                badge = tag_badge(msg)
                badge_tag = f" {badge}" if badge else ""
                st.markdown(
                    f"**{who}**{stage_tag}{round_tag}{badge_tag}: "
                    f"{plain_markdown(msg.get('content', ''))}",
                    unsafe_allow_html=False,
                )

    resources = result_resources(result)
    if resources:
        with st.expander(f"{t('result_sources_label')} ({len(resources)})", expanded=False):
            for resource in resources:
                badge, verification = source_badge(resource, lang_code)
                reference = resource.get("url") or resource.get("doi") or ""
                st.caption(
                    f"{badge} {resource.get('title', 'Untitled')} · {verification} · {reference}"
                )
    else:
        st.caption(t("result_sources_empty"))

    if st.button(t("export_button")):
        try:
            from agents_debate.utils.export import DebateExporter

            output_dir = _gui_archive_dir()
            if output_dir is None:
                raise PermissionError("Authenticated archive owner is unavailable")
            path = DebateExporter.export_to_json(result.get("state", {}), output_dir=output_dir)
            # A successful manual export resolves the earlier automatic-save
            # warning for subsequent Streamlit reruns.
            st.session_state.archive_save_error = False
            st.success(t("export_ok").format(path=path))
        except Exception:
            st.error(t("archive_export_failed"))


# ===========================================================================
# Page 0: Home (RAGFlow-style hero + feature cards)
# ===========================================================================


def page_home():
    """Landing page: hero title, live-status cards, recent debates."""
    lang_code = st.session_state.language

    def t(key):
        return get_text(lang_code, key)

    # Hero: "Welcome to" + gradient product name, RAGFlow style.
    st.markdown(
        f"""
        <div style="padding: 2.2rem 0.5rem 1.6rem 0.5rem;">
          <span style="font-size: 2.6rem; font-weight: 800;">{t('home_welcome')}</span>
          <span style="font-size: 2.6rem; font-weight: 800; padding-left: 0.6rem;
            background: linear-gradient(90deg, #40EBE3, #4A51FF);
            -webkit-background-clip: text; background-clip: text;
            color: transparent;">Agent&nbsp;Debate</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(t("home_tagline"))
    st.write("")

    # Quick-action cards (banner-style, like RAGFlow's setup cards).
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        with st.container(border=True):
            st.markdown(f"**⚙️ {t('nav_configure')}**")
            st.caption(t("home_card_setup"))
            if st.button(t("home_go_configure"), key="go_configure", use_container_width=True):
                st.switch_page(st.session_state._pg_configure)
    with c2:
        live_now = st.session_state.debate_running or st.session_state.debate_paused
        with st.container(border=True):
            st.markdown(f"**📡 {t('nav_live')}**")
            st.caption(t("home_card_live_running") if live_now else t("home_card_live_idle"))
            if st.button(t("home_go_live"), key="go_live", use_container_width=True):
                st.switch_page(st.session_state._pg_live)
    with c3:
        n_archives = len(_list_archived_debates())
        with st.container(border=True):
            st.markdown(f"**📊 {t('nav_result')}**")
            st.caption(t("home_card_result").format(n=n_archives))
            if st.button(t("home_go_result"), key="go_result", use_container_width=True):
                st.switch_page(st.session_state._pg_result)
    with c4:
        with st.container(border=True):
            st.markdown(f"**📱 {t('nav_feishu')}**")
            st.caption(t("home_card_feishu"))
            if st.button(t("home_go_feishu"), key="go_feishu", use_container_width=True):
                st.switch_page(st.session_state._pg_feishu)

    st.write("")
    st.divider()

    # Recent debates: horizontal cards, "See all" goes to the Result page.
    st.markdown(f"### 🕘 {t('home_recent')}")
    archives = _list_archived_debates()[:4]
    if not archives:
        st.info(t("archive_empty"))
        return
    cols = st.columns(len(archives))
    for col, a in zip(cols, archives):
        with col:
            with st.container(border=True):
                time_str = (a["time"] or "")[:16].replace("T", " ")
                st.markdown(f"**{a['topic'][:34]}**", unsafe_allow_html=False)
                overlap_label = (
                    f"{float(a['consensus'] * 100):.0f}% {t('home_consensus')}"
                    if a.get("consensus_measured") and a.get("consensus") is not None
                    else f"n/a {t('home_consensus')}"
                )
                st.caption(
                    f"{time_str}  \nR{a['rounds']} · {a['messages']} {t('home_msgs')} · "
                    f"{overlap_label}"
                )


# ===========================================================================
# Page 4: Feishu integration guide
# ===========================================================================


def _feishu_env_status() -> dict:
    """Inspect the environment for Feishu bot configuration."""
    import os as _os

    app_ids = [v for k, v in _os.environ.items() if k.startswith("FEISHU_APP_ID_") and v.strip()]
    return {
        "bots": len(app_ids),
        "chat_id": bool(_os.getenv("FEISHU_GROUP_CHAT_ID", "").strip()),
    }


def page_feishu():
    """Standalone Feishu integration guide page (status + steps + deep dive)."""
    lang_code = st.session_state.language

    def t(key):
        return get_text(lang_code, key)

    st.header(f"📱 {t('feishu_title')}")
    st.caption(t("feishu_subtitle"))

    # --- Current environment status ---
    status = _feishu_env_status()
    st.subheader(t("feishu_status_header"))
    s1, s2, s3 = st.columns(3)
    with s1:
        if status["bots"] >= 2:
            st.success(t("feishu_bots_ok").format(n=status["bots"]))
        elif status["bots"] == 1:
            st.warning(t("feishu_bots_few").format(n=status["bots"]))
        else:
            st.error(t("feishu_bots_missing"))
    with s2:
        if status["chat_id"]:
            st.success(t("feishu_chat_ok"))
        else:
            st.error(t("feishu_chat_missing"))
    with s3:
        ok = status["bots"] >= 2 and status["chat_id"]
        st.metric(t("feishu_ready_label"), t("feishu_ready_yes") if ok else t("feishu_ready_no"))

    st.divider()

    # --- Quick start steps ---
    st.subheader(t("feishu_steps_header"))
    st.markdown(t("feishu_steps_body"))

    st.divider()

    # --- Variables reference ---
    with st.expander(t("feishu_vars_header")):
        st.markdown(t("feishu_vars_body"))

    # --- Deep-dive docs ---
    st.info(t("feishu_docs_hint"))


# ===========================================================================
# App shell: sidebar + navigation
# ===========================================================================


def main():
    load_dotenv(_ENV_FILE)
    initialize_session_state()

    # Interpreter-exit reaper: debater CLI subprocesses and their scratch
    # dirs must not outlive this process. Signal hooks are skipped off the
    # main thread (Streamlit script threads), but run_debate's finally
    # block plus this atexit hook cover normal and crash shutdowns.
    from agents_debate.orchestrator import install_signal_reapers

    install_signal_reapers()

    # Page definitions (function-based; st.Page wraps them for navigation).
    # Stored in session_state so other pages can st.switch_page(pg_live):
    # for callable pages the string form of switch_page is a file path, not
    # a url_path, so the Page object itself must be passed.
    nav = (
        {
            "home": "主页",
            "configure": "配置",
            "live": "实况",
            "result": "结果",
            "feishu": "飞书",
            "language": "语言",
        }
        if st.session_state.language == "中文"
        else {
            "home": "Home",
            "configure": "Configure",
            "live": "Live",
            "result": "Results",
            "feishu": "Feishu",
            "language": "Language",
        }
    )
    pg_home = st.Page(page_home, title=nav["home"], icon="🏠", url_path="app_home", default=True)
    pg_configure = st.Page(
        page_configure, title=nav["configure"], icon="⚙️", url_path="app_configure"
    )
    pg_live = st.Page(page_live, title=nav["live"], icon="📡", url_path="app_live")
    pg_result = st.Page(page_result, title=nav["result"], icon="📊", url_path="app_result")
    pg_feishu = st.Page(page_feishu, title=nav["feishu"], icon="📱", url_path="app_feishu")
    st.session_state._pg_live = pg_live
    st.session_state._pg_configure = pg_configure
    st.session_state._pg_result = pg_result
    st.session_state._pg_feishu = pg_feishu

    # Sidebar: language + brand + navigation
    with st.sidebar:
        lang_code = st.selectbox(
            nav["language"],
            options=["中文", "English"],
            index=0 if st.session_state.language == "中文" else 1,
            key="language_selector",
        )
        if lang_code != st.session_state.language:
            st.session_state.language = lang_code

        st.divider()
        st.markdown("### 🗣️ Agent Debate")
        st.caption(LANGUAGES[st.session_state.language]["app_title"])

    page = st.navigation([pg_home, pg_configure, pg_live, pg_result, pg_feishu], position="sidebar")

    # Session status glance in sidebar (below nav)
    with st.sidebar:
        st.divider()
        if st.session_state.debate_running:
            st.markdown(f"🟢 **{get_text(st.session_state.language, 'running')}**")
        elif st.session_state.debate_finished:
            st.markdown(f"🏁 **{get_text(st.session_state.language, 'finished')}**")

    page.run()


if __name__ == "__main__":
    main()
