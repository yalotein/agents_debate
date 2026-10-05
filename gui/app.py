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
import threading
from typing import Dict, Any, List, Optional
from datetime import datetime

# Add parent directory to path to import agents_debate
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import streamlit as st
from streamlit.components.v1 import html as _components_html

from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from agents_debate.core.message_gateway import get_message_gateway, reset_message_gateway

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

_components_html(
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
    height=0,
)


# Language support
LANGUAGES = {
    "中文": {
        "app_title": "Agent Debate - 多智能体辩论平台",
        "home_welcome": "欢迎使用",
        "home_tagline": "让多个 AI 智能体在你的议题上正面交锋——开题、交锋、共识，全程可干预。",
        "nav_configure": "开一场辩论",
        "nav_live": "辩论实况",
        "nav_result": "辩论结果",
        "nav_feishu": "飞书接入",
        "home_go": "前往 →",
        "home_card_setup": "输入辩题、挑选智能体、设置轮数",
        "home_card_live_running": "辩论进行中，点击围观或插话",
        "home_card_live_idle": "当前没有进行中的辩论",
        "home_card_result": "已有 {n} 场辩论记录",
        "home_card_feishu": "把辩论搬进飞书群，@机器人即插话",
        "home_recent": "最近的辩论",
        "home_msgs": "条发言",
        "home_consensus": "共识",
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
        "feishu_steps_body": """1. **创建应用** — 到 [open.feishu.cn](https://open.feishu.cn/) 创建**自建应用**。每个辩论机器人需要一个独立应用（建议 2-4 个：正方 / 反方 / 中立 / 主持人）。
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
        "topic_help": "输入要辩论的话题",
        "max_rounds_label": "最大轮数",
        "max_rounds_help": "辩论的最大轮数（1-20）",
        "agent_mode_label": "智能体设置",
        "agent_mode_default": "默认（3 个：支持 / 反对 / 中立）",
        "agent_mode_custom": "自定义",
        "agent_count_label": "智能体数量",
        "agent_count_help": "参与辩论的智能体数量（2-6）",
        "agent_name_label": "名称",
        "agent_stance_label": "立场",
        "agent_desc_label": "角色描述（作为 persona 提供给 Agent）",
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
        "spectator_hint": "👀 仅围观：这场辩论由另一个浏览器会话控制，你只能查看进展，不能停止、暂停或插话。",
        "speaking_ellipsis": "正在思考…",
        "interrupt_switch": "⛔ {cut} 的发言被打断，{next} 正在回应你的消息…",
        "interrupt_next": "⛔ 已打断，{next} 正在回应你的消息…",
        "interrupt_broadcast": "📨 已发送打断消息，下一位发言的 agent 会先回应你。",
        "pending_mention": "📬 有你的 @ 消息待处理，{agent} 将优先发言。",
        "settings_section": "高级设置",
        "model_label": "CLI 模型",
        "timeout_label": "单次发言超时（秒）",
        "cli_unavailable": "Claude CLI 不可用，请确认服务器已安装并登录 claude",
        "cli_available": "✓ Claude CLI 可用，可以开始辩论",
        "timing_estimate": "⏱️ 时间预估：每次发言约 1–5 分钟，整场辩论通常需要 15–60 分钟。",
        "consensus_unmeasured_help": "本场辩论没有可测量的共识度（词汇重合度需要至少两个完整轮次）。",
        "persona_hint": "角色描述将作为 persona 通过 system prompt 提供给 CLI Agent",
        "flow_llm_section": "流控 LLM（提前终止判断 + 最终总结）",
        "flow_llm_hint": "辩论 Agent 由 Claude Code CLI 驱动，不使用此配置。此处的 LLM 用于判断辩论是否已达成共识可提前结束，以及生成最终结论。不配置则使用内置规则与模板总结。",
        "flow_llm_provider": "供应商",
        "flow_llm_model": "模型",
        "flow_llm_key": "API Key",
        "flow_llm_key_help": "也可通过环境变量 {PROVIDER}_API_KEY 或 MODERATOR_LLM_API_KEY 提供",
        "enable_research_label": "允许 Agent 联网检索",
        "web_tools_note": "关闭后 Claude 将无法使用 WebSearch/WebFetch 工具",
        "live_title": "实况",
        "status_label": "状态",
        "current_round_label": "当前轮数",
        "messages_label": "辩论消息",
        "no_messages_running": "🔄 辩论进行中，等待第一个发言……",
        "no_messages": "💭 暂无消息。回到「配置」页开始一场辩论。",
        "intervention_label": "💬 人为干预",
        "intervention_inactive": "💬 人为干预：辩论未在运行。开始一场辩论后即可在此插话或打断。",
        "intervention_input": "输入 @Agent名 或直接输入消息打断辩论：",
        "intervention_send": "发送",
        "intervention_tip": "以 @Agent名 开头可指定某个 Agent 回应，否则广播给所有 Agent。",
        "agent_not_found": "未找到 Agent '{name}'。可用：{available}",
        "sent_toast": "✅ 已发送！{target}",
        "broadcast": "广播给所有 Agent",
        "to_agent": "→ @{name}",
        "result_title": "结果",
        "no_history": "还没有已完成的辩论。开始一场辩论后，结果会显示在这里。",
        "archive_label": "历史辩论",
        "archive_pick": "选择一场历史辩论",
        "archive_load": "查看",
        "archive_empty": "outputs/ 目录下暂无历史辩论记录。",
        "transcript_label": "📝 完整记录",
        "success_banner": "✅ 辩论已完成",
        "failed_banner": "❌ 辩论失败",
        "summary_label": "📊 总结",
        "conclusion_label": "🎯 结论",
        "memory_recall_label": "🧠 记忆回溯（agents_memory）",
        "memory_recall_active": "记忆回溯已启用 — 调查编号 {inv}；下方为注入给智能体的记忆上下文。",
        "export_button": "💾 导出 JSON",
        "export_ok": "已导出到 {path}",
        "debate_error": "辩论出错：{error}",
        "backend_running": "后台辩论进行中，已自动跳到实况页……",
        "stale_session": "当前会话没有正在进行的辩论。",
    },
    "English": {
        "app_title": "Agent Debate - Multi-Agent Debate Platform",
        "home_welcome": "Welcome to",
        "home_tagline": "Watch multiple AI agents clash over your topic — argue, rebut, and converge, with human interrupts all the way.",
        "nav_configure": "New debate",
        "nav_live": "Live",
        "nav_result": "Results",
        "nav_feishu": "Feishu",
        "home_go": "Open →",
        "home_card_setup": "Pick a topic, agents, and rounds",
        "home_card_live_running": "Debate in progress — watch or jump in",
        "home_card_live_idle": "No debate running right now",
        "home_card_result": "{n} archived debates",
        "home_card_feishu": "Run debates in a Feishu group; @bot to intervene",
        "home_recent": "Recent debates",
        "home_msgs": "msgs",
        "home_consensus": "consensus",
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
        "feishu_steps_body": """1. **Create apps** — On [open.feishu.cn](https://open.feishu.cn/) create **custom apps**. Each debate bot needs its own app (2-4 recommended: pro / con / neutral / moderator).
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
        "topic_help": "Enter the debate topic",
        "max_rounds_label": "Max Rounds",
        "max_rounds_help": "Maximum number of debate rounds (1-20)",
        "agent_mode_label": "Agent Setup",
        "agent_mode_default": "Default (3 agents: Support / Oppose / Neutral)",
        "agent_mode_custom": "Custom",
        "agent_count_label": "Agent Count",
        "agent_count_help": "Number of agents in the debate (2-6)",
        "agent_name_label": "Name",
        "agent_stance_label": "Stance",
        "agent_desc_label": "Role description (passed to the agent as persona)",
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
        "spectator_hint": "👀 Spectator view: another browser session controls this debate — you can watch, but not stop, pause, or interrupt it.",
        "speaking_ellipsis": "is thinking…",
        "interrupt_switch": "⛔ {cut}'s speech was interrupted; {next} is responding to your message...",
        "interrupt_next": "⛔ Interrupted; {next} is responding to your message...",
        "interrupt_broadcast": "📨 Interrupt sent; the next agent to speak will address it first.",
        "pending_mention": "📬 Your @ message is queued; {agent} will speak next with priority.",
        "settings_section": "Advanced Settings",
        "model_label": "CLI Model",
        "timeout_label": "Speech Timeout (seconds)",
        "cli_unavailable": "Claude CLI is not available. Make sure it is installed and logged in on the server.",
        "cli_available": "✓ Claude CLI is available — ready to debate",
        "timing_estimate": "⏱️ Timing: each speech takes roughly 1-5 minutes; a full debate typically runs 15-60 minutes.",
        "consensus_unmeasured_help": "No consensus level was measurable for this debate (round overlap needs at least two full rounds).",
        "persona_hint": "Role descriptions are passed to the CLI agent as its persona via system prompt",
        "flow_llm_section": "Flow-control LLM (early-stop judgment + final summary)",
        "flow_llm_hint": "Debate agents run on the Claude Code CLI and never use this. This LLM judges whether the debate has converged (early stop) and writes the final conclusion. Without it, built-in heuristics and a template conclusion are used.",
        "flow_llm_provider": "Provider",
        "flow_llm_model": "Model",
        "flow_llm_key": "API Key",
        "flow_llm_key_help": "Can also come from the {PROVIDER}_API_KEY or MODERATOR_LLM_API_KEY env vars",
        "enable_research_label": "Allow Web Research",
        "web_tools_note": "When off, Claude cannot use WebSearch/WebFetch tools",
        "live_title": "Live",
        "status_label": "Status",
        "current_round_label": "Current Round",
        "messages_label": "Debate Messages",
        "no_messages_running": "🔄 Debate in progress, waiting for the first speech...",
        "no_messages": "💭 No messages yet. Start a debate from the Configure page.",
        "intervention_label": "💬 Human Intervention",
        "intervention_inactive": "💬 Human intervention: no debate is running. Start one to chat in or interrupt.",
        "intervention_input": "Type @AgentName or a message to interrupt the debate:",
        "intervention_send": "Send",
        "intervention_tip": "Start with @AgentName to target one agent, or send a broadcast to all.",
        "agent_not_found": "Agent '{name}' not found. Available: {available}",
        "sent_toast": "✅ Sent! {target}",
        "broadcast": "Broadcast to all agents",
        "to_agent": "→ @{name}",
        "result_title": "Result",
        "no_history": "No finished debate yet. Start one from the Configure page.",
        "archive_label": "Past debates",
        "archive_pick": "Pick a past debate",
        "archive_load": "Load",
        "archive_empty": "No archived debates in outputs/ yet.",
        "transcript_label": "📝 Full transcript",
        "success_banner": "✅ Debate finished",
        "failed_banner": "❌ Debate failed",
        "summary_label": "📊 Summary",
        "conclusion_label": "🎯 Conclusion",
        "memory_recall_label": "🧠 Memory recall (agents_memory)",
        "memory_recall_active": "Memory recall active — investigation {inv}; the memory-backed context injected into agents is shown below.",
        "export_button": "💾 Export JSON",
        "export_ok": "Exported to {path}",
        "debate_error": "Debate error: {error}",
        "backend_running": "Debate running in background — jumping to Live page...",
        "stale_session": "No debate is running in this session.",
    },
}

# Default agent presets (used in default mode)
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
    """Stable id of this browser session.

    Survives a same-tab refresh (Streamlit session resumption passes the old
    session id on reconnect); differs between browsers, devices, and tabs.
    Returns None outside a script run (tests, bare import).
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
        return st.context.locale
    except Exception:
        return None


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


def resolve_session_role(
    owner_session_id: Optional[str],
    current_session_id: Optional[str],
    debate_running: bool,
) -> str:
    """Decide control over a running debate: "owner" or "spectator".

    A recorded owner plus a readable, different session id => spectator
    (read-only). Everything else — the owner refreshing their tab, no owner
    recorded, or an unreadable session id — stays owner, so refresh
    reattachment keeps working even in degraded contexts (fail open).
    """
    if not debate_running:
        return "owner"
    if owner_session_id and current_session_id and owner_session_id != current_session_id:
        return "spectator"
    return "owner"


def initialize_session_state():
    """Initialize Streamlit session state"""
    defaults = {
        # First visit: default from the browser locale (falls back to Chinese)
        "language": _default_language(_browser_locale()),
        "debate_running": False,
        "debate_paused": False,
        "debate_finished": False,
        "debate_messages": [],
        "current_round": 0,
        "max_rounds": 5,
        "debate_result": None,
        "debate_runner": None,
        "debate_thread_cfg": None,
        "debate_stopping": False,
        "current_speaker": None,
        "is_spectator": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    st.session_state.gui_session_id = _current_session_id()

    # Runtime objects (orchestrator / runner / gateway) live in a SERVER-level
    # store, not session_state: st.session_state dies when the browser tab
    # refreshes, but the debate thread keeps running server-side. Without
    # this, a refresh mid-debate orphaned the runner (panel vanished, stream
    # froze) while the debate burned tokens in the background.
    store = get_runtime_store()
    if store.get("orchestrator") is not None:
        st.session_state.orchestrator = store["orchestrator"]
        st.session_state.debate_runner = store["runner"]
        st.session_state.debate_thread_cfg = store["thread_cfg"]
        runner = store["runner"]
        still_running = runner is not None and runner.status == "running"
        if still_running:
            # A debate is alive server-side: reattach the UI to it. Only the
            # session that started it keeps control; anyone else spectates
            # read-only (review M-15: a second browser used to get full
            # stop/interrupt/pause over someone else's debate).
            st.session_state.debate_running = True
            st.session_state.is_spectator = (
                resolve_session_role(
                    store.get("owner_session_id"),
                    st.session_state.gui_session_id,
                    debate_running=True,
                )
                == "spectator"
            )
        elif runner is not None and runner.status in ("finished", "error"):
            # Finished while the tab was away: surface the result once.
            st.session_state.is_spectator = False
            if not st.session_state.debate_finished:
                st.session_state.debate_running = False
                st.session_state.debate_finished = True
                st.session_state.debate_result = runner.result
    else:
        st.session_state.orchestrator = None
    st.session_state.message_gateway = get_message_gateway()


@st.cache_resource
def get_runtime_store():
    """Server-wide debate runtime store.

    Survives browser refreshes and is shared by all tabs of this Streamlit
    process. Only one debate runs at a time, so a plain dict is enough.
    owner_session_id records which browser session started the running
    debate (the only one allowed to control it; see resolve_session_role).
    """
    return {
        "orchestrator": None,
        "runner": None,
        "thread_cfg": None,
        "owner_session_id": None,
    }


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
    st.session_state.debate_result = None
    st.session_state.debate_runner = None
    st.session_state.debate_thread_cfg = None
    st.session_state._finish_rerun_sent = False
    st.session_state.debate_stopping = False
    st.session_state.current_speaker = None
    st.session_state.is_spectator = False
    st.session_state.orchestrator = None

    # Clear the server-level runtime store (old debate objects are stale).
    get_runtime_store().update(
        {"orchestrator": None, "runner": None, "thread_cfg": None, "owner_session_id": None}
    )

    # Reset message gateway
    reset_message_gateway()
    st.session_state.message_gateway = get_message_gateway()


# ---------------------------------------------------------------------------
# Debate control
# ---------------------------------------------------------------------------


def start_debate(config: DebateConfig, provider_config: Optional[dict] = None) -> bool:
    """Start debate with given configuration using ProviderAgent (Claude Code CLI)"""
    # One debate at a time per server: starting here would reset the store
    # and orphan a debate another session is still running.
    store = get_runtime_store()
    runner = store.get("runner")
    if runner is not None and runner.status == "running":
        lang = st.session_state.get("language", "中文")
        role = resolve_session_role(
            store.get("owner_session_id"), _current_session_id(), debate_running=True
        )
        if role == "spectator":
            st.error(get_text(lang, "spectator_hint"))
        else:
            st.info(get_text(lang, "backend_running"))
        return False

    reset_debate_state()

    config.provider_config = provider_config or {}

    orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")

    try:
        orchestrator.setup(config)
        st.session_state.orchestrator = orchestrator
        get_runtime_store().update(
            {
                "orchestrator": orchestrator,
                "runner": None,
                "thread_cfg": None,
                "owner_session_id": None,
            }
        )
        st.session_state.debate_running = True
        st.session_state.max_rounds = config.termination.max_rounds
        return True
    except Exception as e:
        st.error(f"Failed to setup debate: {e}")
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


def finalize_worker_after_exception(orchestrator, thread_cfg, error: str):
    """Map a worker-thread exception onto the runner's terminal state.

    The stop button kills the in-flight CLI subprocess, and the graph can
    unwind with an exception even though the user asked for a normal stop
    (e.g. the kill races a node that was not checking stop). A
    stop-requested exception is finished-on-stop — partial state from the
    checkpoint, success=True, so the UI shows the finished banner — while
    anything else is a real crash.

    Returns (status, result, error): status "finished" or "error"; result is
    the debate_result dict for finished, else None; error is None for
    finished, else the exception text.
    """
    gateway = getattr(orchestrator, "message_gateway", None)
    try:
        stop_requested = bool(gateway.check_stop())
    except Exception:
        stop_requested = False

    if not stop_requested:
        return "error", None, error

    final_state = {}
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
    get_runtime_store().update(
        {
            "orchestrator": orchestrator,
            "runner": runner,
            "thread_cfg": thread_cfg,
            "owner_session_id": _current_session_id(),
        }
    )

    def debate_worker():
        try:
            from agents_debate.core.state import create_initial_state

            initial_state = create_initial_state(
                topic=config.topic,
                agents=[agent.model_dump() for agent in config.agents],
                config=config.model_dump(),
            )
            initial_state["config"]["termination"] = config.termination.model_dump()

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
            status, result, err = finalize_worker_after_exception(orchestrator, thread_cfg, str(e))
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
            # Persist the finished debate so it survives page refreshes and
            # shows up in the Result page's history list.
            try:
                from agents_debate.utils.export import DebateExporter

                path = DebateExporter.export_to_json(final_state)
                st.session_state.last_export_path = path
            except Exception:
                pass
        else:
            st.session_state.debate_result = {"success": False, "error": runner.error}

    return just_finished


def source_badge(resource: Dict[str, Any]) -> tuple:
    """(badge, label) for one cited resource.

    Green means an HTTP fetch confirmed the link exists; amber means only
    the regex shape was checked; red means even the shape is wrong. The
    distinction keeps the Sources panel honest about what was verified.
    """
    if resource.get("verified"):
        return "🟢", "existence-verified"
    if resource.get("format_valid"):
        return "🟡", "format-checked only"
    return "🔴", "malformed"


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


def render_message(msg: Dict[str, Any]) -> None:
    """Render a single debate message as a chat bubble"""
    agent_name = msg.get("agent_name", "Unknown")
    content = msg.get("content", "")
    role = msg.get("role", "")
    timestamp = msg.get("timestamp", "")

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
            st.markdown(f"**🧑 你** → {target_tag} `[{time_str}]`")
            st.markdown(content)
    elif role == "moderator":
        if agent_name == "Judge":
            with st.chat_message("assistant", avatar="⚖️"):
                st.markdown(f"**⚖️ Judge** `[{time_str}]`")
                st.markdown(content)
        else:
            with st.chat_message("assistant", avatar="🎯"):
                st.markdown(f"**🎯 Moderator** `[{time_str}]`")
                st.markdown(content)
    elif agent_name == "Human":
        with st.chat_message("user", avatar="🧑"):
            st.markdown(content)
    else:
        stance = msg.get("agent_stance") or ""
        avatar = {"support": "👍", "oppose": "👎", "neutral": "🤔"}.get(stance, "💬")
        stance_tag = f"`{stance}` " if stance else ""
        with st.chat_message("assistant", avatar=avatar):
            st.markdown(f"**{agent_name}** {stance_tag}`[{time_str}]`")
            badge = tag_badge(msg)
            if badge:
                st.caption(badge)
            st.markdown(content)
            resources = msg.get("resources", [])
            if resources:
                verified_count = sum(1 for r in resources if r.get("verified"))
                with st.expander(
                    f"📚 Sources ({len(resources)}) — 🟢 existence-verified: {verified_count} ·"
                    " 🟡 format-checked only · 🔴 malformed"
                ):
                    for res in resources:
                        badge, label = source_badge(res)
                        st.caption(f"- {badge} {res.get('title', 'Untitled')} ({label})")


# ===========================================================================
# Page 1: Configure & Start
# ===========================================================================


def render_agent_config(lang_code: str) -> List[AgentConfig]:
    """Render agent setup section, returns list of AgentConfig"""
    t = lambda key: get_text(lang_code, key)

    mode = st.radio(
        t("agent_mode_label"),
        options=["default", "custom"],
        format_func=lambda v: t("agent_mode_default") if v == "default" else t("agent_mode_custom"),
        horizontal=True,
        key="agent_mode",
    )

    agents: List[AgentConfig] = []

    if mode == "default":
        for preset in DEFAULT_AGENTS[lang_code]:
            agents.append(AgentConfig(**preset))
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
                }
                for i in range(count)
            ]

        for i in range(count):
            agent_def = st.session_state.custom_agents[i]
            with st.container(border=True):
                col1, col2 = st.columns([1, 2])
                with col1:
                    agent_def["name"] = st.text_input(
                        t("agent_name_label"), value=agent_def["name"], key=f"agent_name_{i}"
                    )
                    agent_def["stance"] = st.selectbox(
                        t("agent_stance_label"),
                        options=["support", "oppose", "neutral"],
                        format_func={
                            "support": "👍 support",
                            "oppose": "👎 oppose",
                            "neutral": "🤔 neutral",
                        }.get,
                        key=f"agent_stance_{i}",
                    )
                with col2:
                    agent_def["role"] = st.text_area(
                        t("agent_desc_label"),
                        value=agent_def["role"],
                        height=68,
                        key=f"agent_role_{i}",
                    )
            agents.append(
                AgentConfig(
                    name=agent_def["name"] or f"Agent_{i+1}",
                    stance=agent_def["stance"],
                    role=agent_def["role"],
                )
            )

    return agents


def page_configure():
    """Configure & start page"""
    lang_code = st.session_state.language
    t = lambda key: get_text(lang_code, key)

    st.header(t("config_section"))

    # Backend availability, checked once per render and reused by the start
    # button; shown either way, with a rough timing expectation next to it
    cli_provider = ClaudeCodeProvider()
    cli_available = cli_provider.is_available()
    if not cli_available:
        st.error(f"⚠️ {t('cli_unavailable')}")
    else:
        st.success(t("cli_available"))
    st.caption(t("timing_estimate"))

    topic = st.text_input(t("topic_label"), placeholder=t("topic_help"), key="topic_input")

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

    agents = render_agent_config(lang_code)

    # Advanced settings
    with st.expander(f"🔧 {t('settings_section')}"):
        col1, col2 = st.columns(2)
        with col1:
            cli_model = st.selectbox(
                t("model_label"),
                options=["sonnet", "opus", "haiku"],
                index=0,
                key="cli_model_input",
            )
            enable_research = st.checkbox(
                t("enable_research_label"),
                value=True,
                key="enable_research_input",
                help=t("web_tools_note"),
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
                key="flow_llm_model_input",
            )
        with fc_col3:
            fc_key = st.text_input(
                t("flow_llm_key"),
                value="",
                type="password",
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

    # Keep the provider's shell/file denials and add the web tools when the
    # user turns research off. Passing a bare list here used to replace the
    # defaults, handing debaters Bash and Write.
    denied = list(ClaudeCodeProvider.DEFAULT_DISALLOWED_TOOLS)
    if not enable_research:
        denied += ["WebSearch", "WebFetch"]

    provider_config = {
        "model": cli_model,
        "timeout": speech_timeout,
        "disallowed_tools": denied,
    }

    st.divider()

    # A running debate redirects: the Live page owns progress display
    if st.session_state.debate_running:
        st.info(t("backend_running"))
        if st.button(t("live_title"), type="primary"):
            st.switch_page(st.session_state._pg_live)
        return

    if st.button(t("start_button"), type="primary", disabled=not cli_available):
        if not topic:
            st.warning(t("topic_help"))
            st.stop()

        config = DebateConfig(
            topic=topic,
            agents=agents,
            termination=TerminationConfig(max_rounds=max_rounds),
            flow_control=flow_control,
        )

        if start_debate(config, provider_config=provider_config):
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
    lang_code = st.session_state.language
    t = lambda key: get_text(lang_code, key)

    running = st.session_state.debate_running
    paused = st.session_state.debate_paused
    spectator = st.session_state.get("is_spectator", False)

    # Header row: live metrics fragment + controls. The metrics live inside the
    # self-refreshing fragment so round/message counts update during the debate
    # without a manual interaction (the surrounding script only runs on events).
    status_metrics_fragment()

    col4 = st.columns([1])[0]
    with col4:
        if spectator and (running or paused):
            # Read-only: another browser session owns this debate (M-15).
            st.info(t("spectator_hint"))
        elif running or paused:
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
    t = lambda key: get_text(st.session_state.language, key)
    running = st.session_state.debate_running
    paused = st.session_state.debate_paused

    col1, col2, col3 = st.columns([1, 1, 1])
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

    t = lambda key: get_text(st.session_state.language, key)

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
    if status.get("interrupt_requested"):
        interrupt_info = {
            "target": gw.interrupt_target,
            "message": gw.interrupt_message,
        }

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
        st.markdown(
            f"<small>🔄 **{speaker}** {t('speaking_ellipsis')}</small>", unsafe_allow_html=True
        )


def render_intervention_panel(lang_code: str):
    """Human intervention bar — one horizontal row at the bottom of the page."""
    t = lambda key: get_text(lang_code, key)

    active = st.session_state.debate_running or st.session_state.debate_paused
    with st.container(border=True):
        if not active:
            # Keep the bar visible with an explicit state so the layout doesn't
            # "disappear" between debates.
            st.caption(t("intervention_inactive"))
            return
        if st.session_state.get("is_spectator", False):
            # Interrupting someone else's debate is not offered (M-15).
            st.caption(t("spectator_hint"))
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
                content = st.text_input(t("intervention_input"), key="intervention_content")
            with bar_col3:
                # Vertical alignment filler so the button lines up with the input
                st.write("")
                send = st.form_submit_button(
                    t("intervention_send"), type="primary", use_container_width=True
                )

        if send:
            if not content.strip():
                st.warning(t("intervention_input"))
            else:
                target_agent = None if target == "all" else target
                message_data = {
                    "sender": "Human",
                    "content": content,
                    "source": "gui_user",
                    "timestamp": datetime.utcnow().isoformat(),
                }
                # Queue the message for the @mentioned agent so the moderator's
                # priority-speaker check routes to them and they see the text.
                if target_agent:
                    st.session_state.message_gateway.queue_message_for_agent(
                        target_agent, message_data
                    )
                st.session_state.message_gateway.request_interrupt(
                    message=content,
                    source="gui_user",
                    target_agent=target_agent,
                )
                # Kill the in-flight `claude -p` process tree so the interrupted
                # speech aborts immediately (ghost mode discards it) instead of
                # the UI waiting minutes for generation to finish on its own.
                orch = st.session_state.orchestrator
                if orch and getattr(orch, "agents", None):
                    for agent in orch.agents.values():
                        provider = getattr(agent, "provider", None)
                        if provider is not None and hasattr(provider, "stop"):
                            provider.stop()
                # Persist the human message into the visible stream: a toast
                # disappears in seconds, this stays so the user can see the
                # interrupt was actually delivered and who is responding.
                human_msg = {
                    "id": f"gui-interrupt-{datetime.utcnow().isoformat()}",
                    "timestamp": datetime.utcnow().isoformat(),
                    "role": "human_interrupt",
                    "agent_name": "Human",
                    "agent_stance": None,
                    "content": content,
                    "stage": None,
                    "round_number": st.session_state.current_round,
                    "metadata": {"target": target_agent or "all"},
                    "resources": [],
                }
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


def _list_archived_debates() -> list:
    """Scan the anchored outputs dir for archived debate JSONs, newest first."""
    from pathlib import Path

    from agents_debate.utils.export import get_outputs_dir

    out_dir = get_outputs_dir()
    if not out_dir.exists():
        return []
    archives = []
    for p in sorted(out_dir.glob("debate_*.json"), reverse=True):
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            meta = data.get("metadata", {})
            archives.append(
                {
                    "path": str(p),
                    "topic": meta.get("topic", p.stem),
                    "time": meta.get("end_time", "") or meta.get("start_time", ""),
                    "rounds": meta.get("total_rounds", 0),
                    "messages": meta.get("total_messages", 0),
                    "consensus": (data.get("termination", {}) or {}).get("consensus_level", 0.0),
                }
            )
        except Exception:
            continue
    return archives


def _load_archived_result(path: str) -> Optional[Dict[str, Any]]:
    """Rebuild a debate_result-shaped dict from an archived JSON file."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    meta = data.get("metadata", {})
    return {
        "success": True,
        "archived": True,
        "conclusion": (data.get("conclusion") or {}).get("content", ""),
        "summary": {
            "rounds": meta.get("total_rounds", 0),
            "total_messages": meta.get("total_messages", 0),
            "consensus_level": (data.get("termination", {}) or {}).get("consensus_level", 0.0),
            "stage": meta.get("final_stage", ""),
            "topic": meta.get("topic", ""),
        },
        "messages": data.get("messages", []),
    }


def page_result():
    """Result page: current debate outcome + browsable archive of past debates"""
    lang_code = st.session_state.language
    t = lambda key: get_text(lang_code, key)

    st.header(t("result_title"))

    # ---- Past debates (survive page refreshes) ----
    archives = _list_archived_debates()
    if archives:
        with st.expander(f"🗂 {t('archive_label')} ({len(archives)})", expanded=False):
            options = [a["path"] for a in archives]

            def _fmt(path: str) -> str:
                a = next(x for x in archives if x["path"] == path)
                time_str = (a["time"] or "")[:16].replace("T", " ")
                return f"{time_str} · {a['topic'][:40]} · R{a['rounds']} · {a['messages']} msgs"

            picked = st.selectbox(
                t("archive_pick"), options=options, format_func=_fmt, key="archive_pick"
            )
            if st.button(t("archive_load")):
                try:
                    st.session_state.debate_result = _load_archived_result(picked)
                    st.session_state.debate_finished = True
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
    else:
        st.caption(t("archive_empty"))

    st.divider()

    # ---- Current / selected debate result ----
    result = st.session_state.debate_result
    if not st.session_state.debate_finished or not result:
        st.info(t("no_history"))
        return

    if result.get("success"):
        st.success(t("success_banner"))
    else:
        st.error(t("debate_error").format(error=result.get("error", "Unknown")))
        return

    summary = result.get("summary", {})
    if summary.get("topic"):
        st.subheader(summary["topic"])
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
        if consensus_measured is False:
            st.metric("Consensus", "n/a", help=t("consensus_unmeasured_help"))
        else:
            st.metric("Consensus", f"{float(summary.get('consensus_level', 0)) * 100:.0f}%")
    with col4:
        st.metric("Stage", summary.get("stage", ""))

    with st.expander(t("summary_label"), expanded=True):
        st.json(summary)

    with st.expander(t("conclusion_label"), expanded=True):
        st.markdown(result.get("conclusion", ""))

    # Memory recall: shown only when the debate actually used agents_memory
    memory_info = result.get("memory") or {}
    if memory_info.get("enabled"):
        with st.expander(t("memory_recall_label"), expanded=False):
            st.caption(
                t("memory_recall_active").format(inv=memory_info.get("investigation_id") or "-")
            )
            if memory_info.get("context_used"):
                st.text(memory_info["context_used"])

    # Full transcript for archived debates
    if result.get("messages"):
        with st.expander(t("transcript_label"), expanded=False):
            for msg in result["messages"]:
                who = msg.get("agent", msg.get("agent_name", "?"))
                rnd = msg.get("round", "")
                round_tag = f" `R{rnd}`" if rnd else ""
                badge = tag_badge(msg)
                badge_tag = f" {badge}" if badge else ""
                st.markdown(f"**{who}**{round_tag}{badge_tag}: {msg.get('content', '')}")

    if st.button(t("export_button")):
        try:
            from agents_debate.utils.export import DebateExporter

            path = DebateExporter.export_to_json(result.get("state", {}))
            st.success(t("export_ok").format(path=path))
        except Exception as e:
            st.error(str(e))


# ===========================================================================
# Page 0: Home (RAGFlow-style hero + feature cards)
# ===========================================================================


def page_home():
    """Landing page: hero title, live-status cards, recent debates."""
    lang_code = st.session_state.language
    t = lambda key: get_text(lang_code, key)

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
            if st.button(t("home_go"), key="go_configure", use_container_width=True):
                st.switch_page(st.session_state._pg_configure)
    with c2:
        live_now = st.session_state.debate_running or st.session_state.debate_paused
        with st.container(border=True):
            st.markdown(f"**📡 {t('nav_live')}**")
            st.caption(t("home_card_live_running") if live_now else t("home_card_live_idle"))
            if st.button(t("home_go"), key="go_live", use_container_width=True):
                st.switch_page(st.session_state._pg_live)
    with c3:
        n_archives = len(_list_archived_debates())
        with st.container(border=True):
            st.markdown(f"**📊 {t('nav_result')}**")
            st.caption(t("home_card_result").format(n=n_archives))
            if st.button(t("home_go"), key="go_result", use_container_width=True):
                st.switch_page(st.session_state._pg_result)
    with c4:
        with st.container(border=True):
            st.markdown(f"**📱 {t('nav_feishu')}**")
            st.caption(t("home_card_feishu"))
            if st.button(t("home_go"), key="go_feishu", use_container_width=True):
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
                st.markdown(f"**{a['topic'][:34]}**")
                st.caption(
                    f"{time_str}  \nR{a['rounds']} · {a['messages']} {t('home_msgs')} · "
                    f"{float(a['consensus'] * 100):.0f}% {t('home_consensus')}"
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
    t = lambda key: get_text(lang_code, key)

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
    pg_home = st.Page(page_home, title="主页 Home", icon="🏠", url_path="app_home", default=True)
    pg_configure = st.Page(
        page_configure, title="配置 Configure", icon="⚙️", url_path="app_configure"
    )
    pg_live = st.Page(page_live, title="实况 Live", icon="📡", url_path="app_live")
    pg_result = st.Page(page_result, title="结果 Result", icon="📊", url_path="app_result")
    pg_feishu = st.Page(page_feishu, title="飞书 Feishu", icon="📱", url_path="app_feishu")
    st.session_state._pg_live = pg_live
    st.session_state._pg_configure = pg_configure
    st.session_state._pg_result = pg_result
    st.session_state._pg_feishu = pg_feishu

    # Sidebar: language + brand + navigation
    with st.sidebar:
        lang_code = st.selectbox(
            "语言 / Language",
            options=["中文", "English"],
            index=0 if st.session_state.language == "中文" else 1,
            key="language_selector",
        )
        if lang_code != st.session_state.language:
            st.session_state.language = lang_code
            st.rerun()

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
