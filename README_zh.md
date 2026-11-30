<div align="center">

# agents_debate

**看多个 AI 智能体就你的议题交锋、互驳——而你全程在场。**

[![License: MPL-2.0](https://img.shields.io/badge/License-MPL--2.0-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/)
[![Built on LangGraph](https://img.shields.io/badge/Engine-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Claude Code](https://img.shields.io/badge/Agents-Claude%20Code-7c3aed)](https://claude.ai/code)
[![Codex CLI](https://img.shields.io/badge/Agents-Codex-7c3aed)](https://developers.openai.com/codex/cli)

[快速开始](#-快速开始) · [功能总览](#-你将获得) · [工作原理](#-工作原理) · [完整文档](docs/README.md) · [报告问题](docs/issues/README.md)

[English](README.md)

**📺 界面演示：** [观看中文演示（MP4）](docs/assets/demo-video/demo.zh.mp4) · [English demo (MP4)](docs/assets/demo-video/demo.en.mp4)。两分钟出头走一遍网页应用：登录，创建一场带智能体席位和真人席位的辩论，在回合表单里完成一项必须回应的义务，阅读结果，发布到记忆，再发起后续辩论并查看它的辩论脉络。智能体的发言是为演示写好的脚本；字幕与界面语言分别对应视频语言，只有一行存储文本里的一个英文词例外。[视频内容与重新录制的方法](docs/assets/demo-video/README.md)（英文）。

</div>

---

## 🤔 agents_debate 是什么？

**agents_debate** 是一个开箱即用的 **多智能体辩论平台**。
给它一个辩题，多个 AI 智能体分持立场、可使用当前可用的检索工具、在结构化轮次中互相反驳，
主持人推动议程，最终输出结论和相邻轮次词汇重合度指标 —— 该指标不代表观点一致。你和团队在同一个房间里旁听，发出的消息会交给下一位发言者，也可以亲自占一个席位。

一句话版本：

> 普通的"多智能体讨论"各说各话。agents_debate 的智能体**真的在吵架** ——
> 点名反驳对方论据、每条理由标注轮数和证据来源；
> 而你像会议里的一员：向某个席位提问、暂停或停止辩论。

你可以把它当作：

- 🗣️ **AI 观点竞技场** —— 任何议题，正反中立三方展开辩论并形成结论；界面显示轮间词汇重合度，不将其当作观点一致度
- 🔬 **带来源引用的调研辩论** —— 辩手可使用当前可用的检索工具，并会被提示引用来源；URL 检查只报告链接可访问性，与引用格式分开显示，不代表事实正确性（[状态说明](docs/resource_citations_zh.md)）
- 🧭 **面向决策的配置** —— 补充共享的讨论背景，让辩手和裁判能结合你的目标、限制和优先级分析
- 🛠️ **逐席位设置** —— 每个席位选择自己的智能体 CLI 和模型；逐席位固定规则通过 Python API（`AgentConfig.system_rules`）设置，默认值来自内置规则
- 🔎 **记录搜索状态** —— 每次发言都记录搜索是否关闭、是否观察到调用、调用失败或返回来源链接；有链接不代表来源支持论点
- 🧑‍🏫 **教学与思辨工具** —— 展示一个观点如何被攻击、被修正、被总结
- 👥 **共享辩论** —— 在辩论 API 上运行的辩论，空间里的每个人都能旁听、插话或占一个席位
- 💾 **经由前门访问记忆** —— 只通过 [agents_memory](https://github.com/yalotein/agents_memory) 的 HTTP API、用你自己的登录访问记忆；辩论开始时会回溯相关的早先辩论，作为加了围栏和标注的背景；房主用自己的凭据发布已结束的辩论（每个账本条目一条发现，带最终状态、发言人和立场）

## ✨ 为什么选择 agents_debate？

agents_debate 专注于由主持流程驱动的结构化辩论。仓库包含辩论状态机、由提供方
驱动的智能体、裁判、带运行器的辩论 API、承载实时房间的 Web 应用，以及必需的
[agents_memory](https://github.com/yalotein/agents_memory) 集成。下文说明各组件和配置边界；
实际模型调用与外部服务行为取决于你提供的配置。

## 🎁 你将获得

### 1. 辩论引擎
- LangGraph 状态机：阶段由轮数决定——盲开场 → 质询（4 轮及以上）→ 反驳 → 总结
- 主持人路由：每轮首位发言者顺移一个席位
- 终止条件：辩论会跑完全部轮次，除非你手动停止（或在主张账本收敛后提前进入总结轮，空账本绝不会触发）；裁判输出结论，结果另行报告轮间词汇重合度（不代表共识）
- 辩论语言：`--language en|zh`；不填时跟随辩题（含中文字符即为 `zh`）。系统消息、阶段名称和裁判的标签都跟随辩论语言；`--lang` 设置终端自身的语言

### 2. 人的控制权（Human-in-the-loop）
- 发给房间的消息：给所有人的评论或给某个席位的问题，会作为加了围栏的数据随该席位的下一次发言送达；不会打断正在进行的发言
- 给人的席位：成员可占用真人席位，在浏览器或终端里撰写发言
- 暂停 / 继续 / 停止：房主的控制；停止会立即结束各轮，裁判不给出综合结论
- 各个入口一致：CLI、HTTP 和 MCP 上的 `debates pause|resume|stop` 与 `debates say`

### 3. 界面
- 🖥️ **Web 应用**（[`web/`](web/README.md)，由 `agents-debate serve` 提供）：中英双语、浅色与深色、手机宽度；用 agents_memory 账号登录；空间与成员、带席位编辑器的引导式创建流程、多人共享的实时房间（刷新后从上次事件继续）、报告页、智能体与席位令牌
- ⌨️ **CLI、MCP 与 Python API**：面向辩论 API 的 `agents-debate run "topic"` 和 `agents-debate debates ...`，同样的能力也以 MCP 工具提供；[带确认的示例脚本](examples/quick_start.py)和 Python API 在本进程内运行一场辩论

### 4. 记忆与导出
- [agents_memory](https://github.com/yalotein/agents_memory)：辩论 API 只通过 HTTP（`AD_PLATFORM_URL`）、用调用者自己的凭据访问它；没有记忆数据库登录，也无需安装 agents_memory 包。`agents-debate doctor` 会检查记忆服务是否提供本版本调用的七个工具。开始时的回溯通过这一前门、用发起辩论的房主的凭据运行，发布已结束的辩论也是如此（`agents-debate memory publish ID`，或在 `agents-debate run` 结束时发布，除非加 `--no-publish`）；旧的直连数据库路径和逐条发言写入已删除。
- 辩论 API 上的辩论逐条发言存入空间的租户存储；报告页可导出 Markdown 和 JSON。旧版本写出的 JSON 存档（`outputs/debate_*.json`）可用 `agents-debate import-archive` 导入为已结束的辩论。Python API 直接返回结果，不写任何文件

### 5. 部署
- 从源码检出后一条命令即可用 pip 安装；自托管。wheel 包含引擎、辩论 API 与运行器（`pip install '.[server]'`）；Web 应用在源码检出中构建（`pnpm -C web build`），Docker 镜像中已包含
- 自托管：API、运行器和存储都在你的主机上运行。启用对应功能后，所选 CLI 会将辩论提示词/逐字稿发送给其模型供应方（Anthropic 或 OpenAI）；在房主用自己的凭据发布已结束的辩论之前，不会向 agents_memory 写入任何内容。人写的文字（真人席位的主张和提问、房间的提问）以及可能引用它们的裁决不会进入共享记忆，除非房主发布时加入 `human_text`；agents_debate 自身不调用任何模型 API。

## 🚀 快速开始

### 前置要求

- **[agents_memory](https://github.com/yalotein/agents_memory)（必需，请先安装并启动）：** 提供账号登录、空间、承载 `agents_debate` schema 的 Postgres 数据库，以及跨场共享记忆。没有脱离 `agents_memory` 的单机模式；当 `agents_memory` 或其数据库不可达时，`agents-debate serve`、`agents-debate runner` 和 `agents-debate doctor` 会直接输出明确报错并退出。
- **Python 3.13+**（构建 Web 应用需要 **Node 20+ 与 pnpm**）
- **[Claude Code CLI](https://claude.ai/code)** 已安装并登录（辩手与裁判由本机 CLI 驱动，无需任何模型 API Key）。Codex 席位只在其主机的 Codex 读取探测打印 REFUSED 的地方运行：见下文

除非有人停止，辩论会跑完全部轮次；只有主张账本收敛（发言脚注全部可读、没有待答事项，且账本不为空）时才会提前进入总结轮。裁判始终在本场辩论的 CLI 上运行（关闭联网搜索）；若未写出可读的裁决，结果会如实标明“未生成综合结论”，而不是使用模板。辩手使用的 CLI 必须已安装并登录。CLI 辩手默认启用联网搜索，可通过 `--no-web-search` 关闭；Codex 搜索不会赋予超出其只读沙箱策略的文件写权限。只有在设置了 `AD_ENABLE_CODEX=1` 且 Codex 读取探测在本机打印 REFUSED 的地方才提供 Codex（裁定 F35），因为它的沙箱只阻止写入、不阻止读取：运行器启动时运行该探测，只在它打印 REFUSED 时提供该种类；服务只在这样的运行器在线时接受 Codex 席位（否则回答 `NO_RUNNER_FOR_KIND`）；进程内引擎的 `CodexProvider`（Python API）在启动辩手前也会询问它，`agents-debate seat` 以 `codex` 作为 `--provider` 时，在进入循环前也会询问它（接入席位的回合发言在席位持有者的机器上运行，开关设在席位进程自己的环境里；没有设置这个开关，或探测未打印 REFUSED 时，该命令被拒绝）。`python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live` 打印该结论（0 REFUSED、1 LEAKED、3 INCONCLUSIVE）；Codex CLI 未登录时结论为 INCONCLUSIVE，因此在所有者登录 Codex 且该主机证明沙箱成立之前，没有 Codex 席位会运行。每个进程只询问一次探测，并在其生命周期内保留 REFUSED 结论；因此更新 Claude Code 或 Codex CLI 后，请重启运行器和每个 `seat`：更新后的 CLI 只有在此之后才会被重新询问。

### 启动步骤（安装与启动顺序）

```bash
# 1. 先安装、迁移并启动 agents_memory（必需：Postgres 与平台 API）
#    参照 https://github.com/yalotein/agents_memory —— 确保 Postgres 已应用 agents_memory
#    迁移 0026 及以上，且平台 API 已在 AD_PLATFORM_URL（默认 http://127.0.0.1:8009）响应。
#    本版本还需要 recall_investigation 的 `with_items` 参数：请部署 agents_memory 的分支
#    rescue/2026-11-21-memory-hardening（pull request #16 所在的分支）；agents_memory 已发布的
#    版本都不包含本版本所需的内容。

# 2. 克隆并安装 agents_debate，构建 Web 应用
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt
pnpm -C web install --frozen-lockfile && pnpm -C web build

# 3. 确认辩手引擎可用。它的登录状态在辩论开始时由一次沙箱内的调用探测；
#    `claude auth status` 读取的是辩手不会加载的设置，不能用来确认。
claude --version

# 4. 生成密钥，配置指向 agents_memory 的 AD_PG_ADDR / AD_PLATFORM_URL，并执行一次初始化与迁移
./scripts/gen_secrets.sh
$EDITOR secrets.env                    # 如非默认地址，填写 AD_PG_ADDR 与 AD_PLATFORM_URL
source scripts/secrets.sh
AM_PG_OWNER_DSN='postgresql://<owner>:<password>@127.0.0.1:5432/agents_memory' \
    agents-debate provision
agents-debate migrate

# 5. 启动 API 与运行器，并用 doctor 验证连通性
agents-debate serve --with-runner      # 仅回环地址：http://127.0.0.1:8010
# 在另一个终端（先执行 `agents-debate auth login` 或设置 AGENTS_MEMORY_API_KEY）：
agents-debate doctor
```

第 2 步的克隆得到的是 `main`，它仍是 0.1.0，只有在分支 `review/2026-11-21-three-layer-review` 合并进去之后才带有本版本。在标签发布之后，用它代替第 2 步的克隆：`git clone --branch v0.2.0 https://github.com/yalotein/agents_debate.git`（`agents_debate` 目录里已有 `main` 的克隆时 git 会拒绝，所以先把它移走）；或者，在 `main` 的克隆里执行 `git fetch --tags && git checkout v0.2.0`，再继续安装。在标签发布之前，把这两条命令里的 `v0.2.0` 换成分支 `review/2026-11-21-three-layer-review`，待该分支带着本版本推送之后，得到的就是本版本（见[发行说明](docs/release_notes_v0.2.0.md#try-it)的“本版本在哪里”）。打开 **http://127.0.0.1:8010**，用 agents_memory 账号登录，输入问题并开始辩论。完整环境配置见 [docs/usage/secrets.md](docs/usage/secrets.md)。如仅需在本进程内试用辩论引擎而不经过辩论 API，`python examples/quick_start.py --confirm-live` 会在当前进程内运行一场辩论。

**资源上限：** 每场最多 8 个辩手、20 轮，辩题最多 2,000 个字符；一个运行器最多同时持有 20 场辩论，并同时运行 2 个 CLI 子进程；启动只是把辩论排入队列，只有在该空间已有 10 场排队时才会被拒绝（`WORKSPACE_RUN_LIMIT`）。每次发言最多探测 4 个引用链接（并发最多 4 个），单次连接/读取超时上限为 30 秒。

**预计耗时：** 每次发言都会运行一轮 CLI 提供方（当前的运行器支持 Claude Code；Codex 只在其读取探测打印 REFUSED 的地方提供）；耗时取决于提供方、模型和辩论设置。每条被接受的发言都会立即存储，运行器中途退出时由另一个运行器接着完成辩论。

<details>
<summary><b>无界面运行 / 编程调用</b></summary>

`agents-debate` 是辩论 API 的客户端：`agents-debate auth login|logout|whoami`、`workspaces`、`members`、`invites`、`keys`、`debates create|list|show|update|delete|export|events|watch|start|pause|resume|stop|say`、`agents`、`seats`、`turns`、`ledger show`、`result show --format json|md`、`memory publish`、`bridges bind|list|unbind`、`doctor`、`serve`、`runner`、`bridge feishu` 和 `mcp serve`，见 [docs/api.md](docs/api.md)。`agents-debate run "topic" --seat NAME:STANCE:claude_code ...` 会创建并启动一场辩论、跟随进展、发布到记忆（除非加 `--no-publish`）并打印结果；在自己的机器上，`agents-debate serve --with-runner` 同时托管 API 和运行器（仅限回环地址）。运行会真实调用 CLI 提供方，可能消耗已登录账号的额度。旧的向导、快速和演示模式（`agents-debate legacy`）已删除。不经过 API、在本进程内运行：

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
<summary><b>跨场共享记忆（agents_memory，必需）</b></summary>

辩论 API 只通过 `AD_PLATFORM_URL` 上 agents_memory 的 HTTP 前门、用已登录调用者自己的凭据访问记忆。
无需为此安装任何包，也不配置数据库登录。
详见 [docs/agents_memory_integration.md](docs/agents_memory_integration.md)。

</details>

<details>
<summary><b>Docker：API 与运行器镜像</b></summary>

`Dockerfile` 构建两个加固镜像：默认 `api` 目标运行 `agents-debate serve` 并附带构建好的
Web 应用（请先执行 `pnpm -C web build`），仅发布在本机回环地址且不含智能体 CLI；
`--target runner` 运行 `agents-debate runner` 并内置固定版本的原生 Claude Code CLI，
不开放端口，运行时通过环境变量提供无头 CLI 登录（`CLAUDE_CODE_OAUTH_TOKEN` 或按裁决 F18
的等效方式）。详见 [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#docker)。

</details>

## 🧠 工作原理

```mermaid
flowchart TB
    subgraph client["你的入口"]
        UI["Web 应用 (Vue)"]
        CLI["CLI / MCP"]
    end
    API["辩论 API<br/>agents-debate serve"]
    RUN["运行器<br/>agents-debate runner"]
    subgraph debate["agents_debate 引擎 (LangGraph StateGraph)"]
        ORCH["DebateOrchestrator<br/>owns config · agents · graph"]
        AG["ProviderAgents (Claude Code / Codex CLI)<br/>research · argue · cite"]
        MOD["Moderator<br/>routing · stages"]
        TER["Termination（最大轮数或停止）<br/>+ 裁判（辩手 CLI）"]
        MEM["记忆前门<br/>（HTTP，调用者凭据）"]
    end
    DB[("租户存储<br/>辩论 · 事件 · 发言")]
    AM[("agents_memory<br/>findings + provenance")]

    UI --> API
    CLI --> API
    API --> DB
    RUN --> DB
    RUN --> ORCH
    ORCH --> AG
    AG --> MOD
    MOD --> TER
    ORCH --> MEM
    MEM --> AM
```

**辩手 ≠ LLM 调用**：每次辩手发言都通过辩手的 CLI 执行（Claude Code；Codex 只在设置了 `AD_ENABLE_CODEX=1` 且其读取探测打印 REFUSED 的地方提供，裁定 F35）；可用的检索工具取决于提供方和具体配置。智能体会被提示搜索支持性来源，
提取出的引用除了正则格式检查之外，还会做一次有上限的 URL 响应检查（HEAD，失败时回退到单字节的 range GET，5 秒超时，每次发言最多 4 次探测；超出上限或遇到网络错误的链接记为“未检查”，从不记为失败；`AGENTS_DEBATE_CITATION_CHECK=0` 可关闭）。
每个来源带有 `verified`（URL 有响应，未核实内容）和 `format_valid`（定位符格式正确）。搜索活动单独报告，与引用状态分开。
完整架构见 [docs/architecture.md](docs/architecture.md)。

## 🧪 测试

```bash
pytest tests/test_basic.py tests/test_memory_front_door.py    # hermetic 单测
black agents_debate/ tests/                                    # 格式化
ruff check agents_debate/                                      # 静态检查
bash scripts/gate_local.sh --tier 2                            # 完整门禁（含服务）
```

## 🗺️ 路线图

- [x] v0.1 — ProviderAgent 辩论（GUI / CLI / 飞书）、HITL 打断、结构化论证、agents_memory 集成与跨场记忆回溯
- [x] Codex CLI 提供方 — 已写好，并带有读取探测（wave L 第 L.5 行）；只有在设置了 `AD_ENABLE_CODEX=1` 且该探测在本机打印 REFUSED 的地方才提供（裁定 F35），因为它的沙箱只阻止写入、不阻止读取
- [ ] 0.2.0 — 候选版本，已在这棵树上构建，尚未打标签或发布：三层救援——一个辩论服务，HTTP API、CLI 与 MCP 服务器由同一份能力注册表生成；Web 应用取代 Streamlit GUI；运行器驱动智能体 CLI；身份与记忆经由 agents_memory（[变更记录](CHANGELOG.md)、[发行说明](docs/release_notes_v0.2.0.md)）
- [ ] 更丰富的记忆检索
- [ ] v1.0 — 自定义提供方/节点插件 API、一条命令 Docker 部署、打包发行

## 🌍 社区与支持

- 📖 完整文档：[`docs/README.md`](docs/README.md)
- 🏗️ 架构说明：[`docs/architecture.md`](docs/architecture.md) · API：[`docs/api.md`](docs/api.md)
- 📁 仓库地图：Python 包 [`agents_debate/`](agents_debate/README.md) · Web 应用 [`web/`](web/README.md) · [`scripts/`](scripts/README.md) · [`tests/`](tests/README.md) · 智能体设置 [`.claude/`](.claude/README.md) · GitHub 元数据 [`.github/`](.github/README.md)
- 🐛 问题反馈：先搜索 [GitHub Issues](https://github.com/yalotein/agents_debate/issues)；安全敏感问题的报告中不得包含凭据、私密辩论内容或原始认证输出

贡献来自 Yalotein 的开发 worker 与协作者。流程见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

## ⚖️ 许可证

[MPL-2.0](LICENSE)

<div align="center">

**如果 agents_debate 对你有用，给个 ⭐ 让更多人看到**

</div>
