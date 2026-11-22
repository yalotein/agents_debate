<div align="center">

# agents_debate

**看多个 AI 智能体就你的议题交锋、互驳——而你全程在场。**

[![License: MPL-2.0](https://img.shields.io/badge/License-MPL--2.0-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/)
[![Built on LangGraph](https://img.shields.io/badge/Engine-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Claude Code](https://img.shields.io/badge/Agents-Claude%20Code-7c3aed)](https://claude.ai/code)
[![Codex CLI](https://img.shields.io/badge/Agents-Codex-7c3aed)](https://developers.openai.com/codex/cli)

[快速开始](#-quick-start) · [功能总览](#-你将获得) · [工作原理](#-how-it-works) · [📱 飞书接入教程](docs/feishu_setup_guide.md) · [完整文档](docs/README.md) · [报告问题](docs/issues/README.md)

[English](README.md)

**📺 UI 演示：** [English demo (MP4)](docs/assets/demo-video/demo.en.mp4) · [观看中文演示（MP4）](docs/assets/demo-video/demo.zh.mp4)。两段视频均展示关于是否将 Kimi K3 纳入自研模型候选的真实 Codex CLI 辩论；实况发言与来源会随进度滚动显示，随后展示辩论结果。字幕与界面语言分别对应视频语言。

</div>

---

## 🤔 What is agents_debate?

**agents_debate** 是一个开箱即用的 **多智能体辩论平台**。
给它一个辩题，多个 AI 智能体分持立场、可使用当前可用的检索工具、在结构化轮次中互相反驳，
主持人推动议程，最终输出结论和相邻轮次词汇重合度指标 —— 该指标不代表观点一致，全程你可以实时插话打断。

一句话版本：

> 普通的"多智能体讨论"各说各话。agents_debate 的智能体**真的在吵架** ——
> 点名反驳对方论据、每条理由标注轮数和证据来源、被 @ 点名时立刻接棒回应，
> 而你像会议里的一员，随时拍桌子打断（每场辩论最多 50 次，之后的打断会被拒绝）。

你可以把它当作：

- 🗣️ **AI 观点竞技场** —— 任何议题，正反中立三方展开辩论并形成结论；界面显示轮间词汇重合度，不将其当作观点一致度
- 🔬 **带来源引用的调研辩论** —— 辩手可使用当前可用的检索工具，并会被提示引用来源；URL 检查只报告链接可访问性，与引用格式分开显示，不代表事实正确性（[状态说明](docs/resource_citations_zh.md)）
- 🧭 **面向决策的配置** —— 补充共享的讨论背景，让辩手和 Judge 能结合你的目标、限制和优先级分析
- 🛠️ **逐辩手提示词设置** —— 可查看和编辑每位辩手的固定 system prompt 规则；默认值来自内置规则
- 🔎 **可见的搜索状态** —— 实况页会显示搜索是否关闭、是否观察到调用、调用失败或返回来源链接；有链接不代表来源支持论点
- 🧑‍🏫 **教学与思辨工具** —— 展示一个观点如何被攻击、被修正、被总结
- 💬 **飞书群辩论** —— 智能体以群机器人身份开辩，群成员 @机器人 即可插话
- 💾 **有记忆的辩论** —— 在 [agents_memory](https://github.com/yalotein/agents_memory) 已安装、配置且服务可用时，辩论记录为结构化发现与证据链；写入失败不会终止辩论，但记忆记录可能不完整

## ✨ Why agents_debate?

agents_debate 专注于由主持流程驱动的结构化辩论。仓库包含辩论状态机、由 provider
驱动的智能体、Judge、人机交互控制，以及可选的 Streamlit、飞书和
[agents_memory](https://github.com/yalotein/agents_memory) 集成。下文说明各组件和配置边界；
实际模型调用与外部服务行为取决于你提供的配置。

## 🎁 你将获得

### 1. 辩论引擎
- LangGraph 状态机：开场 → 反驳 → 反反驳 → 补充 → 总结的完整阶段推进
- 主持人路由：发言轮换、可选乱序、@mention 优先插队
- 终止条件：辩论会跑完全部轮次，除非你手动停止（没有提前终止）；Judge 输出结论，界面另行显示轮间词汇重合度（不代表共识）
- 辩论语言：`--language en|zh`；不填时跟随辩题（含中文字符即为 `zh`）。系统消息、阶段名称和裁判的标签都跟随辩论语言；`--lang` 设置终端自身的语言

### 2. 人的控制权（Human-in-the-loop）
- 打断：辩论中发消息即切断当前发言（进程组 kill + ghost mode 丢弃）
- @点名：指定某个智能体下一个发言，并带着你的问题
- 暂停 / 继续 / 停止：完整生命周期控制
- 飞书命令：`/pause` 暂停，`/resume` 直接继续，`/resume <消息>` 继续并带入消息，`/stop` 停止

### 3. 三种界面
- 🖥️ **Streamlit Web UI**：中英双语、实时流式、历史存档刷新不丢、主页 + 配置 + 实况 + 结果 + 飞书五页
- 配置辩手 CLI、共享讨论背景和每位辩手可编辑的 system prompt 固定规则；可在高级设置中开关联网搜索
- 💬 **飞书群**：2–4 个机器人一场辩论，webhook / 长轮询双模式，[图文接入教程](docs/feishu_setup_guide.md)
- ⌨️ **CLI 与 Python API**：安装软件包后可用 `agents-debate legacy --quick "辩题"`（以及面向辩论 API 的 `agents-debate debates ...`）；也可运行[带确认的示例脚本](examples/quick_start.py)或调用 Python API

### 4. 记忆与导出
- [agents_memory](https://github.com/yalotein/agents_memory) 集成：需在同环境安装 agents_memory 包并设置 `AGENTS_MEMORY_DSN`；故障不会中断辩论，但可能造成记录缺失。服务正常时 v0.1 支持写入与跨场回忆（GUI 显示召回内容），更丰富的检索属 v0.2。多用户网页部署必须配置已认证代理提供的可信身份请求头和稳定的服务端 HMAC 密钥；GUI 用该身份隔离 memory、运行中的辩论和归档目录，缺失身份时 fail closed，并关闭仅按 tenant 检索的语义索引。公网开放前必须配置并验证 HTTPS 登录代理。CLI/飞书仍使用各自配置的 `tenant`/`user` 范围。
- 完成的辩论会在存储可写时自动归档为 JSON（`outputs/`），并可在 UI 中回看；如果保存失败，结果页会警告并允许重试导出

### 5. 部署
- 从源码检出后可用 pip 安装；wheel 包含引擎与 webhook server，Streamlit GUI 仅在源码检出中提供
- 自托管：应用与本地归档在你的机器上运行。启用对应功能后，所选 CLI 会将辩论提示词/逐字稿发送给其模型供应方（Anthropic 或 OpenAI）；agents_memory 会把 AI 辩手发言中的发现/证据写入其配置的数据库。HumanAgent/HITL 人工输入仅保留在本地辩论记录，不会复制到共享记忆；agents_debate 自身不调用任何模型 API。

## 🚀 Quick Start

### 前置要求

- Python 3.13+
- [Claude Code CLI](https://claude.ai/code) 或 [Codex CLI](https://developers.openai.com/codex/cli) 已安装并登录（辩手与 Judge 由本机 CLI 驱动，无需任何模型 API Key）

辩论没有提前终止：除非有人停止，否则会跑完全部轮次。Judge 始终在本场辩论的 CLI 上运行（关闭联网搜索）；若未写出可读的裁决，结果会如实标明“未生成综合结论”，而不是使用模板。辩手使用的 CLI 必须已安装并登录。CLI 辩手默认启用联网搜索，可通过 `--no-web-search` 关闭；Codex 搜索不会取消其工作区只读沙箱。Codex 辩手默认关闭，需设置 `AD_ENABLE_CODEX=1`：该沙箱只阻止写入、不阻止读取，因此只应在它读不到任何私密内容的运行环境中启用。

### 三步启动

```bash
# 1. 克隆并安装
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt

# 2. 确认辩手引擎可用
claude --version
claude auth status

# 3. 启动 Web UI
streamlit run gui/app.py --server.address 127.0.0.1 --server.port 8501
```

打开 **http://localhost:8501** —— 输入辩题，点 🚀 开始辩论。自托管 GUI 默认关闭 Streamlit 使用统计，不会向 Streamlit 发送这类浏览器统计请求。
GUI 仅在此源码检出目录中提供；`gui/` 不包含在 wheel 或 sdist 安装包中。

**资源上限：** 每场最多 6 个辩手、20 轮，辩题最多 2,000 个字符；每个进程最多同时运行 2 场辩论，超出时会拒绝启动。每场辩论最多探测 8 个引用链接（并发最多 4 个），单次连接/读取超时上限为 30 秒。

**预计耗时：** 每次发言都会运行一轮 CLI 提供方（当前集成支持 Claude Code 和 Codex）；耗时取决于提供方、模型和辩论设置。完成后记录会写入 `outputs/`；若辩论中途崩溃，也会导出截至当时的记录并标记为 `aborted`。

<details>
<summary><b>无界面运行 / 编程调用</b></summary>

在辩论运行器发布之前，安装后的命令把旧模式保留在 `agents-debate legacy` 下：交互模式（`agents-debate legacy`）、快速模式（`agents-debate legacy --quick "是否应实行四天工作制？" --rounds 1 --provider claude_code`）和使用预设辩题的实时演示（`agents-debate legacy --demo`）。命令树的其余部分（`agents-debate auth login|logout|whoami`、`workspaces`、`members`、`invites`、`keys`、`debates create|list|show|update|delete|events|start|pause|resume|stop|say`、`doctor`、`serve`、`mcp serve`）调用辩论 API，见 [docs/api.md](docs/api.md)。所有 CLI 模式都可通过 `--provider claude_code|codex` 选择辩手 CLI（未设置 `AD_ENABLE_CODEX=1` 时会拒绝 Codex）；联网搜索默认开启，传入 `--no-web-search` 可关闭。它们都会真实运行 CLI 提供方，可能消耗已登录账号的额度。快速模式支持在一个 `--agents` 选项后提供多个 `name:stance:role:ai|human[:claude_code|codex]` 值（可选的最后一段为该席位选择 CLI；`--provider` 是席位的默认值，也是裁判使用的 CLI），也支持重复传入 `--human name:stance`。只给辩题（`agents-debate legacy "辩题"`）同样运行快速模式。选项不接受缩写：未知或拼错的选项、或交互向导中输入被关闭，都会以退出码 2 结束且不启动辩论。交互向导和演示会在提问之前先检查 CLI；有人类辩手时，交互向导不启动 `/pause` `/resume` `/stop` 控制提示，终端只有一个读取者。Codex 的工作区仍处于只读沙箱中。

```bash
python examples/quick_start.py --confirm-live --provider claude_code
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

orchestrator = DebateOrchestrator(provider_type="claude_code")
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
python examples/feishu_debate.py longpoll --confirm-live
```

同时设置 `DEBATE_PROVIDER=codex` 和 `AD_ENABLE_CODEX=1` 可让飞书入口使用 Codex CLI（未设置 `AD_ENABLE_CODEX=1` 时会拒绝 Codex）；默认值为 `claude_code`。默认启用联网搜索；设置 `DEBATE_WEB_RESEARCH=0` 可关闭。Codex 的工作区仍在只读沙箱中。

逐截图分步教程（每一步点哪里都有实拍图）：**[docs/feishu_setup_guide.md](docs/feishu_setup_guide.md)**；
Web UI 的 📱 飞书 页也会自动检测你的配置状态。

</details>

<details>
<summary><b>可选：跨场共享记忆（agents_memory）</b></summary>

```bash
pip install sqlalchemy "psycopg[binary]"
# 前提：同环境安装 agents_memory 包（pip install -e /path/to/agents_memory），
# 仅设置 DSN 不足以启用。
# 将 <password> 替换为本地 agents_memory 数据库的密码。
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:<password>@localhost:5432/agents_memory' >> .env
```

必须同时安装 sibling 包并配置可用 DSN 才会启用记忆；任一条件缺失时辩论仍可正常运行。
启用后，每场辩论会持久化为结构化发现 + 引用证据链。
注意：可选语义索引按 tenant 检索，同一 tenant 的用户会共享召回结果，不提供用户级隔离。
详见 [docs/agents_memory_integration.md](docs/agents_memory_integration.md)。

</details>

<details>
<summary><b>Docker：暂不支持</b></summary>

镜像中没有已登录的辩手 CLI，辩手无法在容器内运行，GUI 的「开始辩论」按钮会一直禁用。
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
        AG["ProviderAgents (Claude Code / Codex CLI)<br/>research · argue · cite"]
        MOD["Moderator<br/>routing · interrupts · stages"]
        TER["Termination（最大轮数或停止）<br/>+ Judge（辩手 CLI）"]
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

**辩手 ≠ LLM 调用**：每次辩手发言都通过所选的 Claude Code 或 Codex CLI 执行；可用的检索工具取决于 provider 和具体配置。智能体会被提示搜索支持性来源，
引用 URL 检查只报告链接是否响应，不代表引用内容或事实已核验；仅格式检查的链接不会被访问，格式无效的链接会单独标记。**打断 ≠ 等待**：进程组 kill + ghost mode，人的声音永远优先。
完整架构见 [docs/architecture.md](docs/architecture.md)。

## 🧪 Tests

```bash
pytest tests/test_basic.py tests/test_memory_integration.py   # hermetic 单测
black agents_debate/ gui/                                      # 格式化
ruff check agents_debate/                                      # 静态检查
```

## 🗺️ Roadmap

- [x] v0.1 — ProviderAgent 辩论（GUI / CLI / 飞书）、HITL 打断、结构化论证、agents_memory 集成与跨场记忆召回
- [x] Codex CLI provider — 使用本机登录状态并在只读沙箱中运行
- [ ] v0.2 — 更丰富的记忆检索
- [ ] v1.0 — 自定义 provider/节点插件 API、一条命令 Docker 部署、打包发行

## 🌍 Community & support

- 📖 完整文档：[`docs/README.md`](docs/README.md)
- 🏗️ 架构说明：[`docs/architecture.md`](docs/architecture.md) · API：[`docs/api.md`](docs/api.md)
- 📱 飞书接入（图文）：[`docs/feishu_setup_guide.md`](docs/feishu_setup_guide.md)
- 🐛 问题反馈：先搜索 [GitHub Issues](https://github.com/yalotein/agents_debate/issues)；报告中不得包含凭据、私密辩论内容或原始认证输出

贡献来自 Yalotein 的开发 worker 与协作者。流程见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## ⚖️ License

[MPL-2.0](LICENSE)

<div align="center">

**如果 agents_debate 对你有用，给个 ⭐ 让更多人看到**

</div>
