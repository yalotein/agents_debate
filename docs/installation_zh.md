# 安装指南

agents_debate 的详细安装步骤。快速上手请看[主 README](../README_zh.md)。

[English](installation.md)

## 环境要求

- **Python 3.13** —— 包元数据以这个版本为下限（`pyproject.toml` 中的 `requires-python = ">=3.13"`）。
- **Claude Code CLI**（`claude`）—— 请安装并登录：通过服务运行的辩手发言由它驱动。（只有在设置了 `AD_ENABLE_CODEX=1` 且 Codex 读取探测在本机打印 REFUSED 的地方才提供 Codex，裁定 F35：运行器启动时运行该探测，服务只在这样的运行器在线时接受 Codex 席位，进程内的 `CodexProvider` 也会询问它，`agents-debate seat` 以 `codex` 作为 `--provider` 时也会在它自己的进程里、进入循环前（第一轮发言之前）询问它，探测未打印 REFUSED 时该命令被拒绝；Codex CLI 未登录时结论为 INCONCLUSIVE，所以 Claude Code 席位不需要安装 `Codex CLI`。）CLI 辩手不需要单独的 LLM API Key。辩手运行时带有 `--setting-sources ""`，所以只保存在 `~/.claude/settings.json` 里的登录状态不会生效：请在启动 agents_debate 的 shell 中导出该 CLI 的登录变量（`ANTHROPIC_AUTH_TOKEN`、`ANTHROPIC_BASE_URL`），或用 `claude setup-token` 设置 `CLAUDE_CODE_OAUTH_TOKEN`。就绪检查会运行一次沙箱内的 `claude -p` 调用（每个进程一次），无法登录时会报告未就绪。在有运行器提供 Codex 之前，服务会拒绝 `codex` 席位（见 README）。[Claude Code](https://claude.ai/code) · [Codex CLI](https://developers.openai.com/codex/cli)
- **agents_memory** —— 辩论 API 用它验证用户的登录；记忆只通过它的 HTTP API 访问，这里不需要为它安装任何东西

## 标准安装

这里就是 [README 快速开始](../README_zh.md#-快速开始)的步骤，顺序相同，文件也相同。agents_memory 必须先装好：它提供登录、承载 `agents_debate` schema 的 Postgres 数据库，以及辩论 API 通过 `AD_PLATFORM_URL` 调用的平台 API。第 4 步生成 `secrets.env`，即本主机上唯一存放真实值的文件；这些步骤里没有 `.env`（[usage/secrets.md](usage/secrets.md)）。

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

第 2 步的克隆得到的是 `main`，它仍是 0.1.0，只有在分支 `review/2026-11-21-three-layer-review` 合并进去之后才带有本版本。在标签发布之后，用它代替第 2 步的克隆：`git clone --branch v0.2.0 https://github.com/yalotein/agents_debate.git`（`agents_debate` 目录里已有 `main` 的克隆时 git 会拒绝，所以先把它移走）；或者，在 `main` 的克隆里执行 `git fetch --tags && git checkout v0.2.0`，再继续安装。在标签发布之前，把这两条命令里的 `v0.2.0` 换成分支 `review/2026-11-21-three-layer-review`，待该分支带着本版本推送之后，得到的就是本版本（见[发行说明](release_notes_v0.2.0.md#try-it)的“本版本在哪里”）。打开 **http://127.0.0.1:8010**，用 agents_memory 账号登录。要在终端发起一场团队共享的辩论，请使用 `agents-debate run "topic" --seat NAME:STANCE:claude_code ...`；另见 [api.md](api.md)。旧的 `agents-debate legacy` 模式已经删除。

### 引擎在进程内运行，不经过服务

`examples/quick_start.py` 用进程内引擎在当前进程里运行一场辩论，不经过服务。它不访问 agents_memory，也不访问存储，不使用运行器，并且不写任何文件。它需要的是：装好依赖的 Python 3.13，以及已安装并登录的 Claude Code CLI：辩论开始之前，它的登录状态由一次沙箱内的调用探测；`claude auth status` 读取的是辩手不会加载的设置，不能用来确认。调用是真实的，所以只有加上 `--confirm-live` 才会启动。它不需要 `.env`：仓库里有 `.env` 时脚本会加载它（[ENVIRONMENT.md](../ENVIRONMENT.md)），没有也能运行。这个代码块里的克隆和第 2 步一样得到 `main`：请使用上面给出的标签克隆命令，或在 `main` 的克隆里检出标签。

```bash
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt
claude --version
python examples/quick_start.py --confirm-live --provider claude_code
```

## Web 应用

Web 应用位于 `web/`（Vue）。需要 Node 20 或更高版本以及 pnpm（`corepack enable pnpm`）：

```bash
pnpm -C web install --frozen-lockfile
pnpm -C web build                       # 生成 web/dist
agents-debate serve --with-runner       # 仅回环地址；打开 http://127.0.0.1:8010
```

`agents-debate serve` 在 API 自己的源上提供 `web/dist`。你用 agents_memory 账号登录，所以 agents_memory 必须已在 `AD_PLATFORM_URL` 上运行，并且存储必须先完成初始化和迁移（[usage/secrets.md](usage/secrets.md)）。页面包括：空间及其成员、邀请与访问密钥；辩论列表与归档；带席位编辑器的引导式创建流程；实时房间（向房间插话，房主可以暂停、继续和停止，真人席位在浏览器里发言）；可导出 Markdown 和 JSON 的报告；智能体与席位令牌；设置。中英双语，浅色与深色主题。见 [`web/README.md`](../web/README.md)。

## Docker

`Dockerfile` 和 `docker-compose.yml` 定义了两个加固过的非 root 镜像：

- `agents-debate`（默认的 `api` 目标）：运行 `agents-debate serve` 并附带构建好的 Web 应用（请先运行 `pnpm -C web build`），只监听主机回环地址，从你的 shell 读取 `AD_DSN` 和 `AD_PLATFORM_URL`。它不内置任何智能体 CLI。
- `agents-debate-runner`（`--target runner`）：运行 `agents-debate runner --kinds claude_code`，内置固定版本的 musl 原生 Claude Code CLI，不开放端口，从你的 shell 读取 `AD_RUNNER_DSN` 和无头 CLI 登录（`CLAUDE_CODE_OAUTH_TOKEN`，或 `ANTHROPIC_AUTH_TOKEN` 加 `ANTHROPIC_BASE_URL`，或挂载的 `CLAUDE_CONFIG_DIR`；裁决 F18）。

构建、扫描和独立运行 `docker run` 的命令见 [DEPLOYMENT.md](DEPLOYMENT.md#docker)。

## agents_memory（共享记忆）

辩论 API 只通过 `AD_PLATFORM_URL` 上 agents_memory 的 HTTP 前门访问它，
用的是已登录调用者自己的凭据。没有记忆数据库登录，也不需要安装
agents_memory 包。完整指南：[agents_memory_integration.md](agents_memory_integration.md)。


## 环境说明

- 虚拟环境与 conda 的配置以及声明的依赖版本范围见 [ENVIRONMENT.md](../ENVIRONMENT.md)。
- `examples/` 中的 `HOW_TO_DEBATE.md` 演示了 `agents-debate run` 和 Python API。
