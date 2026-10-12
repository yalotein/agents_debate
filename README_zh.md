<div align="center">

# agents_debate

**看多个 AI 智能体就你的议题交锋、互驳、达成共识——而你全程在场。**

[![License: MPL-2.0](https://img.shields.io/badge/License-MPL--2.0-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/)
[![Built on LangGraph](https://img.shields.io/badge/Engine-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Powered by Claude Code](https://img.shields.io/badge/Agents-Claude%20Code-7c3aed)](https://claude.ai/code)

[快速开始](#-quick-start) · [功能总览](#-what-you-get) · [工作原理](#-how-it-works) · [📱 飞书接入教程](docs/feishu_setup_guide.md) · [完整文档](docs/README.md) · [报告问题](docs/issues/README.md)

[English](README.md)

**📺 3 分钟看懂 agents_debate**（两场完整辩论：IL11/IL6 通路药物设计 × 免疫衰老、Kimi 架构之争——主页 → 配置开题 → 辩论直播 → @打断插话 → 结构化发言 → 结果存档）：

![agents_debate demo video](docs/assets/demo-video/demo.mp4)

</div>

---

## 🤔 What is agents_debate?

**agents_debate** 是一个开箱即用的 **多智能体辩论平台**。
给它一个辩题，多个 AI 智能体分持立场、检索真实来源、在结构化轮次中互相反驳，
主持人推动议程，最终输出带共识评分的结论 —— 全程你可以实时插话打断。

一句话版本：

> 普通的"多智能体讨论"各说各话。agents_debate 的智能体**真的在吵架** ——
> 点名反驳对方论据、每条理由标注轮数和证据来源、被 @ 点名时立刻接棒回应，
> 而你像会议里的一员，随时拍桌子打断。

你可以把它当作：

- 🗣️ **AI 观点竞技场** —— 任何议题，正反中立三方即时开辩，结论带共识度
- 🔬 **可溯源的调研助手** —— 每个论据都来自真实检索（论文 / 报道 / 数据），附 DOI 或链接
- 🧑‍🏫 **教学与思辨工具** —— 展示一个观点如何被攻击、被修正、被总结
- 💬 **飞书群辩论** —— 智能体以群机器人身份开辩，群成员 @机器人 即可插话
- 💾 **有记忆的辩论** —— 接入 [agents_memory](https://github.com/yalotein/agents_memory) 后，每场辩论持久化为结构化发现与证据链

<!-- 📸 截图为实机截图，可随时替换 -->
| 主页 | 开一场辩论 |
|---|---|
| ![home](docs/assets/home.png) | ![configure](docs/assets/configure.png) |
| **辩论直播：实时流 + 暂停/继续/停止** | **@打断：你的消息进入流，被点名者接棒** |
| ![live](docs/assets/live-debate.png) | ![hitl](docs/assets/live-hitl.png) |

## ✨ Why agents_debate?

市面上的"多智能体框架"各有千秋，但它们大多给你的是**编排积木**——辩论本身还要你自己搭。
agents_debate 是一个**做完的辩论产品**：完整的智能体辩手、结构化的主持流程、带共识评分的裁决，
以及秒级生效的人为打断——终端、浏览器、飞书群里都能直接跑。

| 功能 | [AutoGen](https://github.com/microsoft/autogen) | [CAMEL](https://github.com/camel-ai/camel) | [ChatDev](https://github.com/OpenBMB/ChatDev) | [MetaGPT](https://github.com/FoundationAgents/MetaGPT) | **agents_debate** |
|---|:---:|:---:|:---:|:---:|:---:|
| 多智能体角色扮演 / 编排 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 开箱即用的辩论产品（无需写代码） | ❌ 自己搭 | 🟡 角色扮演脚本 | 🟡 仅开发流水线 | 🟡 仅开发流水线 | ✅ 辩题进、结论出 |
| 完整智能体辩手（真实联网调研 + 引用核验） | 🟡 工具可选 | ❌ | 🟡 仅代码工具 | 🟡 仅代码工具 | ✅ Claude Code CLI 会话 |
| 结构化论证契约（总结论 → 分点理由 → 轮数+证据标注） | ❌ | ❌ | ❌ | ❌ | ✅ 提示词约定 |
| 实时人为打断（即时 kill + ghost mode） | ❌ | ❌ | ❌ | ❌ | ✅ |
| 裁决结论 + 共识评分 | ❌ | ❌ | 🟡 仅代码评审 | 🟡 仅代码评审 | ✅ |
| 可配置流控 LLM（提前终止 + 总结） | ❌ | ❌ | ❌ | ❌ | ✅ 任意供应商，辩手免 Key |
| 跨场记忆集成 | ❌ | ❌ | ❌ | ❌ | ✅ [agents_memory](https://github.com/yalotein/agents_memory) |
| 开箱 Web UI + IM（飞书）集成 | ❌ | ❌ | 🟡 仅日志 | 🟡 仅日志 | ✅ 双语 UI + 飞书机器人 |
| 完全自托管 | ✅ | ✅ | ✅ | ✅ | ✅ |

> 🟡 = 部分 / 需要额外开发。AutoGen、CAMEL、ChatDev、MetaGPT 都是非常优秀的框架。
> 定位差异在于：**它们给你组装对话的零件；agents_debate 给你的是辩论本身**——
> 结构化、可裁决、可打断，并集成记忆与双端 UI，开箱即跑。

## 🎁 你将获得

### 1. 辩论引擎
- LangGraph 状态机：开场 → 反驳 → 反反驳 → 补充 → 总结的完整阶段推进
- 主持人路由：发言轮换、可选乱序、@mention 优先插队
- 多种终止条件：最大轮数 / 共识度 / 观点收敛；Judge 输出结论 + 共识评分
- 可选流控 LLM：智能判断"意见是否已高度统一、可以提前结束"

### 2. 人的控制权（Human-in-the-loop）
- 打断：辩论中发消息即切断当前发言（进程组 kill + ghost mode 丢弃）
- @点名：指定某个智能体下一个发言，并带着你的问题
- 暂停 / 继续 / 停止：完整生命周期控制

### 3. 三种界面
- 🖥️ **Streamlit Web UI**：中英双语、实时流式、历史存档刷新不丢、主页 + 配置 + 实况 + 结果 + 飞书五页
- 💬 **飞书群**：2–4 个机器人一场辩论，webhook / 长轮询双模式，[图文接入教程](docs/feishu_setup_guide.md)
- ⌨️ **CLI 与 Python API**：`python examples/quick_start.py` 或 10 行脚本

### 4. 记忆与导出
- [agents_memory](https://github.com/yalotein/agents_memory) 集成：需在同环境安装 agents_memory 包并设置 `AGENTS_MEMORY_DSN`，故障自动降级；v0.1 已支持写入与跨场回忆（GUI 显示召回内容），更丰富的检索属 v0.2
- 每场辩论自动存档 JSON（`outputs/`），UI 内可回看全部历史

### 5. 部署
- pip 一键安装，完全自托管
- 自托管：应用、存档与记忆都留在你的机器上。辩手是 Claude Code CLI 会话，辩论文本会送达 Anthropic；可选的流控 LLM 会送达你配置的供应商。

## 🚀 Quick Start

### 前置要求

- Python 3.13+
- [Claude Code CLI](https://claude.ai/code) 已安装并登录（辩手由它驱动，无需任何 LLM API Key）

### 三步启动

```bash
# 1. 克隆并安装
# 本仓库为 Yalotein 私有仓库：开发 worker 通常已有检出，克隆仅限有权限的协作者
cd /path/to/agents_debate            # 或: git clone git@github.com:yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt

# 2. 确认辩手引擎可用
claude --version

# 3. 启动 Web UI
streamlit run gui/app.py --server.port 8501
```

打开 **http://localhost:8501** —— 输入辩题，点 🚀 开始辩论。

<details>
<summary><b>无界面运行 / 编程调用</b></summary>

```bash
python examples/quick_start.py
```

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

<details>
<summary><b>可选：飞书群辩论</b></summary>

在 [open.feishu.cn](https://open.feishu.cn/) 创建 2–4 个自建应用（每个 = 一个辩论机器人），
开通 `im:message` 系列权限，把 `FEISHU_APP_ID_1..4` 填入 `.env`，然后：

```bash
python examples/feishu_debate.py
```

逐截图分步教程（每一步点哪里都有实拍图）：**[docs/feishu_setup_guide.md](docs/feishu_setup_guide.md)**；
Web UI 的 📱 飞书 页也会自动检测你的配置状态。

</details>

<details>
<summary><b>可选：跨场共享记忆（agents_memory）</b></summary>

```bash
pip install sqlalchemy "psycopg[binary]"
# 前提：同环境安装 agents_memory 包（pip install -e /path/to/agents_memory），
# 仅设置 DSN 不足以启用。
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:pw@localhost:5432/postgres' >> .env
```

设置 DSN 即自动启用；不配置辩论照常运行。每场辩论持久化为结构化发现 + 引用证据链。
详见 [docs/agents_memory_integration.md](docs/agents_memory_integration.md)。

</details>

<details>
<summary><b>Docker：暂不支持</b></summary>

镜像中没有 Claude Code CLI，辩手无法在容器内运行，GUI 的「开始辩论」按钮会一直禁用。
`Dockerfile` 与 `docker-compose.yml` 仅保留 GUI 外壳。请改用上面的 pip 方式；
进展见 [issues](docs/issues/README.md)。

</details>

## 🧠 How it works

```mermaid
flowchart TB
    subgraph client["你的入口"]
        UI["Streamlit Web UI (8501)"]
        FS["飞书群 (2-4 bots)"]
        CLI["CLI / Python API"]
    end
    subgraph debate["agents_debate (LangGraph StateGraph)"]
        ORCH["DebateOrchestrator<br/>owns config · agents · graph"]
        AG["ProviderAgents (Claude Code CLI)<br/>research · argue · cite"]
        MOD["Moderator<br/>routing · interrupts · stages"]
        TER["Termination + Judge<br/>flow-control LLM (可选)"]
        MEM["MemoryClient<br/>→ agents_memory"]
    end
    DB[("outputs/*.json<br/>辩论存档")]
    AM[("agents_memory<br/>findings + provenance")]

    UI --> ORCH
    FS --> ORCH
    CLI --> ORCH
    ORCH --> AG
    AG --> MOD
    MOD --> TER
    ORCH --> MEM
    ORCH --> DB
    MEM --> AM
```

**辩手 ≠ LLM 调用**：每个辩手是一个完整的 Claude Code CLI 会话，自带浏览与检索工具，
引用先验证再出口。**打断 ≠ 等待**：进程组 kill + ghost mode，人的声音永远优先。
完整架构见 [docs/architecture.md](docs/architecture.md)。

## 🧪 Tests

```bash
pytest tests/test_basic.py tests/test_memory_integration.py   # hermetic 单测
black agents_debate/ gui/                                      # 格式化
ruff check agents_debate/                                      # 静态检查
```

## 🗺️ Roadmap

- [x] v0.1 — ProviderAgent 辩论（GUI / CLI / 飞书）、HITL 打断、结构化论证、agents_memory 集成与跨场记忆召回
- [ ] v0.2 — 更丰富的记忆检索、Codex CLI provider
- [ ] v1.0 — 自定义 provider/节点插件 API、一条命令 Docker 部署、打包发行

## 🌍 Community & support

- 📖 完整文档：[`docs/README.md`](docs/README.md)
- 🏗️ 架构说明：[`docs/architecture.md`](docs/architecture.md) · API：[`docs/api.md`](docs/api.md)
- 📱 飞书接入（图文）：[`docs/feishu_setup_guide.md`](docs/feishu_setup_guide.md)
- 🐛 问题反馈：私有仓库，记录在 [`docs/issues/`](docs/issues/README.md)，不走 GitHub Issue

贡献来自 Yalotein 的开发 worker 与协作者。流程见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## ⚖️ License

[MPL-2.0](LICENSE)

<div align="center">

**如果 agents_debate 对你有用，给个 ⭐ 让更多人看到**

</div>
