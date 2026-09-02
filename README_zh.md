<div align="center">

# 🗣️ Agent Debate

**看多个 AI 智能体就你的议题交锋、互驳、达成共识——而你全程在场。**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/built%20on-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Claude Code](https://img.shields.io/badge/agents-Claude%20Code-7c3aed)](https://claude.ai/code)

[News](#-新闻) · [功能](#-功能) · [快速开始](#-快速开始) · [工作原理](#-工作原理) · [路线图](#-路线图)

[English](README.md)

</div>

## 📰 新闻

- **[2026-09]** `v0.1.0` 发布——Streamlit Web 界面、人为打断、飞书群辩论、[agents_memory](https://github.com/yalotein/agents_memory) 共享记忆集成。
- **[2026-08]** 飞书多 Bot 群辩论与 @mention 打断。
- **[2026-07]** ProviderAgent 架构：辩手从裸 LLM 调用升级为完整的 Claude Code CLI 智能体后端。

## 📸 总览

给它一个辩题。智能体检索真实来源、亮明立场、在结构化轮次中互相反驳，主持人推动全场走向结论——而你实时旁观，随时插话。

| 主页 | 开一场辩论 |
|---|---|
| ![home](docs/assets/home.png) | ![configure](docs/assets/configure.png) |

**辩论实况**——实时消息流、轮数/消息计数、暂停 / 继续 / 停止：

![live debate](docs/assets/live-debate.png)

**人为干预**——辩论中打字即可打断当前发言者，或 `@Agent_2` 点名某个智能体。你的消息会出现在消息流里，被 @ 的智能体下一个发言：

![human interrupt](docs/assets/live-hitl.png)

结果自动存档到 `outputs/`——在结果页浏览历史辩论、共识度和完整记录：

![result](docs/assets/result.png)

**飞书群里开辩**——智能体以群机器人身份发言，群成员 @机器人 即可插话。GUI 内置接入向导：

![feishu](docs/assets/feishu.png)

## ✨ 功能

### 辩论引擎
- 🤖 **完整智能体后端，而非裸 LLM 调用**——每个辩手都是一个 Claude Code CLI 会话，能 WebSearch、读论文、在发言前验证引用。辩手不需要任何 API Key。
- 🎯 **结构化论证**——每次发言遵循固定契约：一句话总结论 → 每段一个理由 → 每个理由带轮数+证据标注（`(R2 | evidence: Bloom et al. 2015, QJE, doi:...)`）→ 完整参考文献。拒绝"以下是我的发言"式空话。
- 🧭 **主持人流程**——开场 → 反驳 → 反反驳 → 总结的阶段推进、发言轮换、可选的流控 LLM 提前终止判断与最终总结。
- 📊 **多种终止条件**——最大轮数、共识度、观点收敛；Judge 生成结论并给出共识评分。

### 人的控制权
- ✋ **随时打断**——发言进行中发消息，在飞进程立即被杀（进程组 kill），半截发言静默丢弃。
- **@mentions**——点名某个智能体，主持人把它提到下一个发言，并带着你的问题。
- **暂停 / 继续 / 停止**——完整的辩论生命周期控制。

### 界面
- 🖥️ **Streamlit Web 界面**——中英双语、实时流式、历史存档在页面刷新后依然在。
- 💬 **飞书群**——每场 2–4 个机器人，webhook 或长轮询，@mention 打断。
- ⌨️ **CLI 与 Python API**——`python examples/quick_start.py` 或 10 行脚本。

### 记忆与导出
- 💾 **跨场共享记忆**（可选）——接入 [agents_memory](https://github.com/yalotein/agents_memory)，每场辩论持久化为结构化 findings + 引用溯源；智能体通过 recall 获得此前辩论的论点上下文。
- 📁 **自动存档**——每场辩论存为 JSON（`outputs/`），界面内可浏览。

## 🚀 快速开始

### 1. 安装

```bash
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt

# 辩手由 Claude Code CLI 驱动——先确认已安装
claude --version
```

### 2. 启动 Web 界面

```bash
streamlit run gui/app.py --server.port 8501
```

打开 `http://localhost:8501`，选一个辩题（或自己输入），点 🚀 **开始辩论**。

<details>
<summary><b>或者无界面运行</b></summary>

```bash
python examples/quick_start.py
```

或编程方式：

```python
from agents_debate import AgentConfig, DebateConfig, DebateOrchestrator, TerminationConfig

config = DebateConfig(
    topic="Should we implement a 4-day work week?",
    agents=[
        AgentConfig(name="HR Expert", stance="support", role="Proponent"),
        AgentConfig(name="CFO", stance="oppose", role="Opponent"),
        AgentConfig(name="Tech Lead", stance="neutral", role="Technical Advisor"),
    ],
    termination=TerminationConfig(max_rounds=5),
)

orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")
orchestrator.setup(config)
result = orchestrator.run_debate()
print(result["conclusion"])
```

</details>

### 3. 可选：共享记忆

```bash
pip install sqlalchemy "psycopg[binary]"
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:pw@localhost:5432/postgres' >> .env
```

配置 DSN 即自动启用；不配置辩论照常运行。详见 [docs/agents_memory_integration.md](docs/agents_memory_integration.md)。

### 4. 可选：Docker

```bash
docker compose up -d   # 界面在 http://localhost:8501
```

### 5. 可选：飞书群辩论

在 [open.feishu.cn](https://open.feishu.cn/) 创建 2–4 个自建应用，开通 `im:message` 权限，把 `FEISHU_APP_ID_1..4` 填入 `.env`，然后运行 `python examples/feishu_debate.py`。分步指南直接内置在 GUI 的 📱 **飞书** 页面，完整文档见 [docs/feishu_setup_guide.md](docs/feishu_setup_guide.md)。

## ⚙️ 配置

零配置即可运行。可选开关：

| 配置 | 位置 | 用途 |
|---|---|---|
| 流控 LLM | GUI 高级设置或 `MODERATOR_LLM_PROVIDER/MODEL/API_KEY` | 用于提前终止判断 + 最终结论的 LLM（辩手不用它）。会自动探测 `.env` 里的 `MINIMAX_API_KEY` 等 |
| 共享记忆 | `AGENTS_MEMORY_DSN` | agents_memory 持久化，设置即启用 |
| 飞书机器人 | `FEISHU_APP_ID_1..4`、`FEISHU_GROUP_CHAT_ID` | 群辩论通道 |
| 发言乱序 | `SHUFFLE_SPEAKERS`、`SHUFFLE_SEED` | 每轮随机发言顺序 |
| 联网研究开关 | GUI 高级设置 | 控制辩手发言前的联网调研 |

## ❓ 工作原理

```
                    ┌─────────────────────────────────────────┐
                    │              入口                        │
                    │  Streamlit GUI  ·  CLI  ·  飞书群        │
                    └───────────────────┬─────────────────────┘
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │           DebateOrchestrator            │
                    └───────────────────┬─────────────────────┘
                                        ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      LangGraph StateGraph                           │
│                                                                     │
│   ┌────────────┐   ┌────────────┐   ┌────────────┐                  │
│   │  agent_A   │──▶│  agent_B   │──▶│  agent_C   │  ...             │
│   └─────┬──────┘   └─────┬──────┘   └─────┬──────┘                  │
│         └────────────────┴───────┬────────┘                         │
│                                  ▼                                  │
│                        ┌────────────────┐   should_terminate       │
│                        │    Moderator   │────────────┐              │
│                        └───────┬────────┘            ▼              │
│                          continue│         ┌────────────────┐        │
│                          (循环)  │         │     Judge      │        │
│                                 └────────▶│ 结论 + 共识度    │        │
│                                           └────────────────┘        │
└─────────────────────────────────────────────────────────────────────┘
```

1. **准备**——校验配置、创建 ProviderAgent（每人一个 Claude Code 会话）、开启记忆 investigation。
2. **开场**——每个智能体（可选）先用真实网络工具调研，再按结构化格式亮明立场。
3. **反驳轮次**——主持人轮换发言；智能体点名回应对方论据并引用已验证来源。人为打断会立即杀掉当前发言进程并重新路由。
4. **终止**——最大轮数 / 共识度 / 观点收敛；可选由流控 LLM 判断。
5. **裁决**——最终结论 + 共识评分，记录存档到 `outputs/`，启用记忆时写入 agents_memory。

深入阅读：[docs/architecture.md](docs/architecture.md) · API：[docs/api.md](docs/api.md) · 全部文档：[docs/README.md](docs/README.md)

## 🗺️ 路线图

- **v0.1** ✅ —— ProviderAgent 辩论（GUI/CLI/飞书）、HITL 打断、结构化输出、agents_memory 集成
- **v0.2** —— 跨场记忆召回呈现到 GUI、更丰富的记忆检索、Codex CLI provider
- **v1.0** —— 自定义 provider/节点插件 API、一条命令 Docker 部署、打包发行

## 🛠️ 开发

```bash
pytest tests/test_basic.py tests/test_memory_integration.py   # 单测
black agents_debate/ gui/                                      # 格式化
ruff check agents_debate/                                      # 静态检查
```

## 📄 许可证

[MIT](LICENSE)
