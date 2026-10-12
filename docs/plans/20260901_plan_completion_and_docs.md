# Plan: 0818 周计划遗留项完成 + 文档重构 (2026-09-01)

**负责人**: 周晓 + Claude
**前置文档**: [20260818_weekly_plan_frontend_rag_open_source.md](20260818_weekly_plan_frontend_rag_open_source.md)
**总体顺序**: ① 完成 0818 plan 遗留项 → ② 停下与用户联调前端 → ③ RAGFlow 风格 README 重写

> **进度 (2026-09-01)**: Phase 1–4 ✅ 全部完成（分支 `feat-hitl-and-firecrawl-mcp`，
> 6 个结构化提交）。Phase 5（前端联调）等待用户；Phase 6（README 重写）在前端确认后执行。
> 发布动作（push/PR/tag/Release）需要用户 `gh auth login` 后执行。

---

## 一、现状盘点 (2026-09-01 调查结论)

### 0818 plan 未完成项
| 任务 | 状态 | 备注 |
|------|------|------|
| 周三: agents_memory 集成验证 | ❌ 未做 | **调查发现集成实际是坏的**（见下） |
| 周三: 分支清理 / 代码规范 / 文件结构 | ❌ 未做 | 工作区还有未提交改动 |
| 周四: README 与文档重构 | ❌ 未做 | |
| 周五: v0.1.0 发布准备 | ❌ 未做 | gh CLI 未登录，推送/PR 需用户操作 |

### 关键发现: agents_memory 集成与真实 schema 不匹配
- `agents_debate/utils/memory.py` 手写 SQL 指向 **不存在的表** `agents_memory.investigations`，
  且 `findings` 写入列 (`claim/source/evidence/status`) 与真实 schema (`summary/detail/status/event_id`) 完全不匹配。
- 真实 schema 是 **append-only 事件溯源**：`investigation_events`（verb: `investigation_started` /
  `finding_recorded` / `ruled_out_recorded` / `claim_provenance_recorded`）+ 投影表
  (`findings` / `ruled_out` / `sources` / `claim_provenance` / `claim_content`)。
- agents_memory 已提供正式 Python API：`extensions.memory.repo.MemoryRepo`
  (`start_investigation` / `record_finding` / `record_claim_provenance` / `recall` / `list_investigations`)。
- **验证结果**: 用 agents_memory `secrets.env` 里的 `AGENTS_MEMORY_DSN` (am_app) 连接数据库成功，
  schema 已迁移就绪。`agents_debate` conda env 缺 `sqlalchemy`（MemoryRepo 依赖）。
- **结论**: 集成代码必须重写为包装 `MemoryRepo`，而不是手写 SQL。

### 环境事实
- 远程: `github.com/yalotein/agents_debate`，当前分支 `feat-hitl-and-firecrawl-mcp`（有 10 个文件未提交改动）。
- 本地 dead branch 候选: `feat/feishu-integration-completed`、`initial-upload`（待确认是否已合并）。
- `gh` 未登录 → push / PR / Release 需要用户配合。
- agents_memory stack 部分在线: RAGFlow API 9380 (doc_engine nok)、web 9222、langchain_agent 8009、Postgres 5432。

---

## 二、执行计划

### Phase 1: agents_memory 集成修复与验证 (对应 0818 周三任务 1) ✅ 2026-09-01 完成
- [x] 1.1 python 环境安装 `sqlalchemy` + `psycopg[binary]`（注：`agents_debate` conda env 已不存在，
      项目实际跑在 anaconda base；pytest 也已补装）
- [x] 1.2 重写 `agents_debate/utils/memory.py`：`MemoryClient` 包装 agents_memory `MemoryRepo`，
      外部调用面 (`enabled` / `start_investigation` / `record_finding` /
      `get_debate_memory_summary` / `close`) 不变，orchestrator / agent_node 零改动
      - 软依赖：agents_memory 不可导入或 DSN 不可达 → `enabled=False` 优雅降级（fail-fast 探活）
      - stance 映射 support/oppose/neutral → support/contradict/uncertain
      - 工厂语义：`AGENTS_MEMORY_DSN` 环境变量是总开关（GUI/CLI 走 model_dump() 无法表达显式关闭）
- [x] 1.3 配置接线：`AGENTS_MEMORY_DSN` 设置即自动启用；`MemoryConfig.tenant` 默认值
      `default` → `agents_debate`（修复数据落错 tenant 的 bug）
- [x] 1.4 集成测试 `tests/test_memory_integration.py`（15 用例：工厂/降级/无 DB no-op，hermetic）
- [x] 1.5 真实辩论 E2E 验证（`examples/verify_memory_integration.py`）：2-agent 辩论完成，
      finding/provenance 落库 `agents_debate` tenant，recall 成功；数据库残留已清理
- [x] 1.6 文档：README 集成说明已更新、`docs/agents_memory_integration.md` 配置教程

### Phase 2: 仓库清理与规范 (对应 0818 周三任务 2) ✅ 2026-09-01 完成
- [x] 2.1 分支清理：`feat/feishu-integration-completed` 和 `initial-upload` 均已完整包含于当前
      分支，本地删除（远程分支保留待用户决定）；main 落后 3 提交无独有内容
- [x] 2.2 ruff 检查 + 自动修复（unused imports 60 个、import 排序 47 处）+ black 全量格式化
      （44 文件）；**修复 6 个真实 bug**（DebateStage/json/os/sys/print_info 未导入、
      DebateAgent 双 __init__、moderator_node 残留变量）+ 9 处死代码
- [x] 2.3 docstring 补全随各文件格式化进行；核心新增代码（memory.py）完整 docstring
- [x] 2.4 `__init__.py` 导出已检查（utils/core 主包导出面完整）
- [x] 2.5 规范检查报告：`docs/review/code_quality_report_20260901.md`
      （UP/BLE/DTZ 风格类建议有意保留，见报告）

### Phase 3: 文档结构调整 (对应 0818 周四的目录部分) ✅ 2026-09-01 完成
- [x] 3.1 `docs/installation.md`（需求、pip/Docker、GUI、可选集成）
- [x] 3.2 `docs/architecture.md`（组件图、辩论生命周期、HITL/记忆设计）
- [x] 3.3 `docs/api.md`（Python API、配置模型、CLI、飞书集成）
- [x] 3.4 README 修正（安装节、编程示例对齐当前 config 模型、ProviderAgent 优先的
      Configuration、Roadmap v0.1/v0.2/v1.0、docs 索引链接）；`docs/README.md` 重写

### Phase 4: v0.1.0 发布准备 (对应 0818 周五) ✅ 2026-09-01 完成（发布动作待用户）
- [x] 4.1 工作区全部提交（3 个提交：核心修复 / GUI+Docker+文档 / CLAUDE.md+README）
- [x] 4.2 `CHANGELOG.md`（Keep a Changelog 格式）；`__version__` 与 pyproject 均为 0.1.0
- [x] 4.3 Release Notes：`docs/release_notes_v0.1.0.md`
- [x] 4.4 `outputs/` 加入 .gitignore（35 个本地辩论产物移出 git 跟踪）
- [ ] ⚠️ **需要用户**: `gh auth login` → push 分支 → 建 PR @Frank review → merge main →
      `git tag v0.1.0 && git push origin main --tags` → GitHub Release（粘贴 release notes）

### Phase 5: 前端联调 ✅ 2026-09-01/02 完成（三轮修复）
- [x] 5.1 第一轮：去 AI 腔 prompt、实时刷新 fragment、打断杀进程树（根因：proc.kill 后孤儿进程
      占住 stdout 管道导致 communicate 阻塞，改用 start_new_session + killpg）、流控 LLM
      配置（GUI 高级设置 + MODERATOR_LLM_* 环境变量 + 自动探测 MINIMAX_API_KEY）
- [x] 5.2 第二轮：Result 历史持久化（outputs/ 存档扫描+加载，38+ 场历史可回看）、固定回答
      结构写进 prompt（总结论→分点理由→轮数+证据标注）、思考指示器移到消息底部、干预面板
      改底部横排全宽
- [x] 5.3 第三轮：GUI 刷新重连（runtime 对象挪 st.cache_resource，浏览器刷新不再丢辩论）、
      干预栏常驻、隐藏 Deploy 按钮 + 禁 C 快捷键弹窗、RAGFlow 风格主页（hero+功能卡+最近
      辩论）、独立飞书接入引导页（环境状态检测+五步接入+变量表）

### Phase 6: RAGFlow 风格 README 重写 ✅ 2026-09-02 完成
- [x] 6.1 截图：Playwright + Chrome 2x DPI 截 6 张真实界面图（主页/配置/实况/HITL 打断/
      结果存档/飞书页），HITL 图含 @mention 打断气泡 + 结构化发言（轮数+证据标注）
- [x] 6.2 `README.md` 英文重写：badges、News、截图驱动的 Overview、Features 分组、
      Quick Start（pip/GUI/headless/memory/Docker/Feishu）、配置表、架构图、Roadmap
- [x] 6.3 `README_zh.md` 中文版 + 双向语言切换链接
- [x] 6.4 `docs/README.md` 索引此前已更新

---

## Review outcome (2026-09-04, appended)

A full multi-role review of this branch was written to
[`docs/review/2026-09-04-multi-role-repo-review/`](../review/2026-09-04-multi-role-repo-review/README.md).
Phase 4.4 (push / PR / merge main / tag) remains open and is now blocked on three
P0 issues: rotate committed secrets, choose one license, push `final-version` to
the empty `main`. Verified bugs that should land before the tag: Pause no-op,
missing `recursion_limit`, round advance on every speech, wheel omitting
subpackages. Tracked in [`docs/issues/README.md`](../issues/README.md).

---

## 三、依赖与风险
1. **Phase 6 依赖 Phase 5**：截图必须基于修好的前端，所以 README 完整重写放在前端联调后。
2. **sqlalchemy 安装**到 agents_debate env：低风险（纯依赖库）。
3. **发布动作**（push/tag/Release）需要 gh 登录，属于用户操作，我准备好一切后交棒。
4. 真实验证辩论需要 claude CLI 可用（ProviderAgent 架构），预计消耗少量额度。

---

**文档创建时间**: 2026-09-01
**执行方式**: Claude 自主执行 1→4，Phase 5 停下等用户，Phase 6 在前端确认后执行

Related: [[apps/agents_debate/docs/plans/20260818_weekly_plan_frontend_rag_open_source|2026-08-18 weekly plan]], [[apps/agents_debate/docs/review/2026-09-04-multi-role-repo-review/README|2026-09-04 multi-role review]], [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix-from-review plan]]
