# Agent Debate 项目周计划 (2026-08-18 ~ 2026-08-22)

**负责人**: 周晓
**审核人**: Frank
**项目目标**: 前端封装、文档重构、RAG Flow 接入、开源准备

---

## 一、项目背景与验收标准

### 已完成功能验收
- ✅ **Human-in-the-loop 机制**: 交互阻断功能完善，支持 @ 提及打断 Agent 发言
- ✅ **多轮对话记忆**: Agent 可引用历史观点，支持中立与反驳模式
- ✅ **结构化输出**: 固定三段式结构（初始观点 → 论点阐述 → 参考文献引用）
- ✅ **联网检索**: 成功接入联网搜索，解决"乱引参考文献"问题

### 当前技术状态
- **记忆机制**: 基于纯上下文存储，Reference 未单独提取存储
- **agents_memory 集成**: 代码集成接口已就绪（`agents_debate/utils/memory.py`），但需要配置 `AGENTS_MEMORY_DSN` 和 `AGENTS_MEMORY_API_KEY` 环境变量才能启用
- **停止逻辑**: 当前主要依赖 `max_rounds`（默认 5 轮），缺少用户手动停止控制器

---

## 二、本周工作计划 (Week 35: 2026-08-18 ~ 2026-08-22)

### 周一至周二：前端图形界面封装

**目标**: 开发简易 GUI 提供额外交互选项，同时保留并完善 Terminal/飞书群交互方式

#### 任务清单
1. **前端框架选型与搭建** ✅ (2026-08-17 完成)
   - [x] 评估 Streamlit / Gradio / NiceGUI 等方案
   - [x] 确定最终技术栈（优先考虑快速原型与部署便捷性）→ **Streamlit**
   - [x] 安装 Streamlit 并创建基础 GUI 框架 (`gui/app.py`)

2. **核心功能实现** ✅ (2026-08-17 完成)
   - [x] 辩论开启界面（输入辩题、选择 Agent 数量）
   - [x] **可配置的 `max_rounds` 参数**（让用户选择辩论轮数，而非固定 5 轮）
   - [x] **停止/暂停控制器**（用户可手动停止辩论，仅依赖轮数限制）
   - [x] 实时辩论展示窗口（支持流式输出，集成 Orchestrator）
   - [x] 交互控制面板（暂停/继续/停止按钮）
   - [x] 问题示例库（内置 5 个中英文辩题）
   - [x] 中英文双语支持
   - [x] 高级设置（模型选择、温度、联网检索开关）
   - [x] **@提及功能（Human-in-the-loop）** - 输入框可打断辩论或 @特定智能体

3. **部署与文档准备** ✅ (2026-08-17 完成)
   - [x] 编写部署教程（Docker / pip install 两种方式）
   - [x] 环境依赖说明文档
   - [x] 创建 Dockerfile
   - [x] 创建 docker-compose.yml
   - [x] **飞书群接入教程** - 整合现有 `feishu_setup_guide.md` 到部署文档

4. **前端 GUI 测试** ✅ (2026-08-17 完成)
   - [x] Streamlit 应用成功启动测试
   - [x] 验证 Web 服务正常运行 (http://localhost:8502)

**交付物**:
- ✅ 可运行的前端 Demo (`gui/app.py`)
- ✅ 部署教程 Markdown 文档 (`docs/DEPLOYMENT.md`)
- ✅ 飞书群接入教程文档 (`docs/feishu_setup_guide.md`)
- ✅ Docker 配置文件 (`Dockerfile`, `docker-compose.yml`)

---

### 周三（补充）：agents_memory 集成验证 ✅ (2026-09-01 完成，见 20260901_plan)

**目标**: 验证 agents_memory 集成功能是否正常工作

#### 任务清单
1. **环境配置验证**
   - [x] 检查 `agents_memory` 项目状态（独立 repo 位于 `/home/xiaozhou/Projects/agents_memory`）
   - [x] 验证环境变量配置要求（`AGENTS_MEMORY_DSN` 环境变量总开关；API_KEY 仅 MCP 路径需要）
   - [x] 测试数据库连接（DSN 连通 + fail-fast 探活）

2. **集成功能测试**
   - [x] 测试 `MemoryClient` 的 `start_investigation` 功能
   - [x] 测试 `MemoryClient` 的 `record_finding` 功能
   - [x] 测试 `MemoryClient` 的 `get_relevant_claims` 功能
   - [x] 验证辩论过程中数据正确存储到 agents_memory（真实辩论 E2E，落库 `agents_debate` tenant）

   > **重要发现**: 原集成代码手写 SQL 指向不存在的 schema（`investigations` 表不存在、
   > `findings` 列不匹配），从未真正写入成功。已重写为包装 agents_memory 官方
   > `MemoryRepo` API（`agents_debate/utils/memory.py`），15 个 hermetic 单测通过。

3. **文档更新**
   - [x] 在 README 中添加 agents_memory 集成说明
   - [x] 编写 agents_memory 配置教程（`docs/agents_memory_integration.md`）
   - [x] 集成测试（`tests/test_memory_integration.py`，15 用例）+ E2E 验证脚本
         （`examples/verify_memory_integration.py`）

---

### 周三：代码仓库清理与规范

**目标**: 为开源发布做好代码与仓库整洁准备

#### 任务清单
1. **分支清理**
   - [ ] 列出所有远程分支：`git branch -r`
   - [ ] 识别并删除 dead branch
   - [ ] 合并有价值的实验分支到 main

2. **代码规范检查**
   - [ ] Docstring 补全（核心模块）
   - [ ] 统一代码风格（black / ruff 格式化）
   - [ ] 删除调试代码与注释掉的废弃代码

3. **文件结构优化**
   - [ ] 整理 `src/` 目录结构，确保模块职责清晰
   - [ ] 添加/更新 `__init__.py` 导出接口

**交付物**:
- 干净的 main 分支
- 代码规范检查报告

---

### 周四：README 与文档重构

**目标**: 输出开源友好的项目文档

#### 任务清单
1. **README 重构**（重点）
   - [ ] 项目简介（一句话描述 + 核心特性）
   - [ ] 快速开始（30 秒内跑通 Demo）
   - [ ] 功能演示（GIF/截图 + 说明）
   - [ ] 安装指南（精简版，详细内容移至文档）
   - [ ] Roadmap（清晰标注 v0.1/v0.2/v1.0 计划）

2. **文档结构调整**
   - [ ] `docs/` 目录规范化
   - [ ] 创建 `docs/installation.md`（详细安装步骤）
   - [ ] 创建 `docs/api.md`（API 文档）
   - [ ] 创建 `docs/architecture.md`（架构说明）

**交付物**:
- 新的 README.md
- docs/ 目录下的文档文件

---

### 周五：代码审查与版本发布准备

**目标**: 完成 Code Review 并发布 v0.1.0

#### 任务清单
1. **代码提交与 Review**
   - [ ] 创建 Pull Request：`feature/v0.1-frontend-cleanup` → `main`
   - [ ] 标注 @Frank 进行 Code Review
   - [ ] 修复 Review 意见（如有）

2. **版本发布准备**
   - [ ] 更新 `VERSION` 或 `__version__` 为 `0.1.0`
   - [ ] 编写 CHANGELOG.md（记录 v0.1.0 变更）
   - [ ] 准备 Release Notes（GitHub Release 用）

3. **发布流程**（待 Frank 确认后执行）
   - [ ] 合并 PR 至 main
   - [ ] 打 Git Tag: `git tag v0.1.0`
   - [ ] 推送至远程：`git push origin main --tags`
   - [ ] 在 GitHub 创建 Release

**交付物**:
- 已合并的 main 分支
- GitHub Release v0.1.0

---

## 三、下周预告 (Week 36: 2026-08-25 ~ 2026-08-29)

### 历史会议记录引用功能增强（基于 agents_memory）
- [ ] 设计历史会议记录检索方案
- [ ] 实现跨辩论的知识引用能力
- [ ] 验证事实性数据检索功能

---

## 四、里程碑时间表

| 里程碑 | 目标日期 | 状态 |
|--------|----------|------|
| 前端 GUI 封装完成 | 2026-08-19 | ✅ 已完成 (2026-08-17) |
| agents_memory 集成验证 | 2026-08-20 | ✅ 已完成 (2026-09-01，集成重写为 MemoryRepo 包装) |
| 仓库清理与代码规范 | 2026-08-20 | 🔄 进行中 (2026-09-01 起，见 20260901 plan) |
| README 与文档重构（含飞书接入教程） | 2026-08-21 | 🔄 进行中 (2026-09-01 起，见 20260901 plan) |
| v0.1.0 发布 | 2026-08-22 | 待开始 (准备项见 20260901 plan Phase 4) |
| Agent Memory 独立开源 | 月底前 | 计划中 |

---

## 五、注意事项

1. **优先级**: 前端封装 > 代码清理 > 文档重构 > RAG 接入
2. **阻塞点**: 如果前端技术栈选型耗时过长，优先采用 Streamlit 快速验证
3. **沟通机制**: 每日进度同步，周四完成初稿后请 Frank Review

---

**文档创建时间**: 2026-08-17
**计划执行周期**: 2026-08-18 ~ 2026-08-22
