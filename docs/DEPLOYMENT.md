# Agent Debate 部署指南 / Deployment Guide

本文档提供 Agent Debate 项目的多种部署方式。

---

## 方式一：pip install（本地安装）/ Method 1: pip install (Local Installation)

### 中文 / Chinese

#### 前置要求

- Python 3.9+
- pip

#### 安装步骤

1. **克隆仓库**
   ```bash
   git clone https://github.com/your-org/agents_debate.git
   cd agents_debate
   ```

2. **安装依赖**
   ```bash
   pip install -e .
   ```

3. **运行 GUI**
   ```bash
   streamlit run gui/app.py
   ```

4. **访问界面**
   打开浏览器访问 `http://localhost:8501`

### English

#### Prerequisites

- Python 3.9+
- pip

#### Installation Steps

1. **Clone repository**
   ```bash
   git clone https://github.com/your-org/agents_debate.git
   cd agents_debate
   ```

2. **Install dependencies**
   ```bash
   pip install -e .
   ```

3. **Run GUI**
   ```bash
   streamlit run gui/app.py
   ```

4. **Access interface**
   Open browser and visit `http://localhost:8501`

---

## 方式二：Docker（容器化部署）/ Method 2: Docker (Containerized Deployment)

### 中文 / Chinese

#### 前置要求

- Docker
- Docker Compose（可选）

#### 安装步骤

1. **构建 Docker 镜像**
   ```bash
   docker build -t agents-debate:latest .
   ```

2. **运行容器**
   ```bash
   docker run -d \
     --name agents-debate \
     -p 8501:8501 \
     -v $(pwd)/outputs:/app/outputs \
     agents-debate:latest
   ```

3. **访问界面**
   打开浏览器访问 `http://localhost:8501`

4. **查看日志**
   ```bash
   docker logs -f agents-debate
   ```

5. **停止容器**
   ```bash
   docker stop agents-debate
   docker rm agents-debate
   ```

#### Docker Compose 方式

1. **使用 docker-compose 启动**
   ```bash
   docker-compose up -d
   ```

2. **访问界面**
   打开浏览器访问 `http://localhost:8501`

3. **停止服务**
   ```bash
   docker-compose down
   ```

### English

#### Prerequisites

- Docker
- Docker Compose (optional)

#### Installation Steps

1. **Build Docker image**
   ```bash
   docker build -t agents-debate:latest .
   ```

2. **Run container**
   ```bash
   docker run -d \
     --name agents-debate \
     -p 8501:8501 \
     -v $(pwd)/outputs:/app/outputs \
     agents-debate:latest
   ```

3. **Access interface**
   Open browser and visit `http://localhost:8501`

4. **View logs**
   ```bash
   docker logs -f agents-debate
   ```

5. **Stop container**
   ```bash
   docker stop agents-debate
   docker rm agents-debate
   ```

#### Using Docker Compose

1. **Start with docker-compose**
   ```bash
   docker-compose up -d
   ```

2. **Access interface**
   Open browser and visit `http://localhost:8501`

3. **Stop service**
   ```bash
   docker-compose down
   ```

---

## 环境变量配置 / Environment Variables

创建 `.env` 文件并配置以下变量：

Create `.env` file and configure the following variables:

```bash
# AI Provider API Key
OPENROUTER_API_KEY=your_openrouter_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key
OPENAI_API_KEY=your_openai_api_key

# agents_memory Configuration (Optional)
AGENTS_MEMORY_DSN=postgresql://user:password@localhost:5432/agents_memory
AGENTS_MEMORY_API_KEY=your_memory_api_key

# Feishu Bot Configuration (Optional)
FEISHU_APP_ID=your_feishu_app_id
FEISHU_APP_SECRET=your_feishu_app_secret
FEISHU_VERIFICATION_TOKEN=your_verification_token
FEISHU_CHAT_ID=your_feishu_chat_id
```

---

## 方式三：飞书群接入 / Method 3: Feishu Group Integration

### 中文 / Chinese

Agent Debate 支持接入飞书群，让 AI 智能体在飞书群中进行辩论。

#### 快速开始

详细配置步骤请参考：[飞书群接入完整教程](./feishu_setup_guide.md)

#### 核心步骤概览

1. **创建飞书应用**
   - 访问 https://open.feishu.cn/
   - 创建"企业自建应用"（2-4个，对应不同立场的智能体）

2. **配置应用权限**
   - 启用 `im:message` 权限（获取和发送消息）
   - 发布权限版本

3. **获取凭证信息**
   - App ID、App Secret、Encrypt Key、Verification Token

4. **订阅事件**
   - 订阅 `im.message.receive_v1` 事件

5. **添加应用到群组**
   - 将所有机器人添加到飞书群
   - 获取群 Chat ID

6. **配置环境变量**（在 `.env` 文件中）

```bash
# 飞书应用配置
FEISHU_APP_ID_1=cli_aae370da8bf89d06
FEISHU_APP_SECRET_1=p1a5zf18ZkZKZQIJhxe8Rfeihqevmdpp

# 更多应用...
FEISHU_APP_ID_2=cli_aae3710855fa5d2c
FEISHU_APP_SECRET_2=PCC4nT4DkaXoY26QrO26aeNUM1UGaVBG

# 群组配置
FEISHU_GROUP_CHAT_ID=oc_4abb68c982bf7a487cec7bfe10d13128

# Webhook 服务器配置
WEBHOOK_PORT=8080
WEBHOOK_HOST=0.0.0.0
```

7. **启动 Webhook 服务器**
   ```bash
   python -m agents_debate.server.webhook_server
   ```

8. **运行飞书群辩论**
   ```bash
   python examples/feishu_debate.py
   ```

#### 在飞书群中使用的命令

- `/pause` - 暂停辩论
- `/resume 你的观点` - 恢复辩论并注入人类输入
- `/stop` - 停止辩论

### English

Agent Debate supports integration with Feishu groups for AI agent debates.

#### Quick Start

For detailed configuration steps, see: [Complete Feishu Setup Guide](./feishu_setup_guide.md)

#### Key Steps Overview

1. **Create Feishu Apps**
   - Visit https://open.feishu.cn/
   - Create "Enterprise Self-Built Apps" (2-4 apps for different agent stances)

2. **Configure App Permissions**
   - Enable `im:message` permission
   - Publish permission version

3. **Get Credentials**
   - App ID, App Secret, Encrypt Key, Verification Token

4. **Subscribe to Events**
   - Subscribe to `im.message.receive_v1` event

5. **Add Apps to Group**
   - Add all bots to Feishu group
   - Get group Chat ID

6. **Configure Environment Variables** (in `.env` file)

```bash
# Feishu App Configuration
FEISHU_APP_ID_1=cli_aae370da8bf89d06
FEISHU_APP_SECRET_1=p1a5zf18ZkZKZQIJhxe8Rfeihqevmdpp

# More apps...
FEISHU_APP_ID_2=cli_aae3710855fa5d2c
FEISHU_APP_SECRET_2=PCC4nT4DkaXoY26QrO26aeNUM1UGaVBG

# Group Configuration
FEISHU_GROUP_CHAT_ID=oc_4abb68c982bf7a487cec7bfe10d13128

# Webhook Server Configuration
WEBHOOK_PORT=8080
WEBHOOK_HOST=0.0.0.0
```

7. **Start Webhook Server**
   ```bash
   python -m agents_debate.server.webhook_server
   ```

8. **Run Feishu Group Debate**
   ```bash
   python examples/feishu_debate.py
   ```

#### Commands in Feishu Group

- `/pause` - Pause debate
- `/resume your point` - Resume debate with human input
- `/stop` - Stop debate

---

## 常见问题 / FAQ

### Q: 如何更改端口？ / How to change port?

**A**: 使用以下命令更改端口：

```bash
streamlit run gui/app.py --server.port 8502
```

或 Docker 方式：

```bash
docker run -p 8502:8501 agents-debate:latest
```

---

### Q: 如何配置多语言支持？ / How to configure multi-language support?

**A**: GUI 默认支持中文和英文，可在界面左侧语言选择器中切换。

GUI supports Chinese and English by default, switch in the language selector on the left sidebar.

---

### Q: Docker 镜像大小是多少？ / What's the Docker image size?

**A**: 约 500MB - 1GB，取决于基础镜像和依赖。

About 500MB - 1GB, depending on base image and dependencies.

---

### Q: 如何在生产环境部署？ / How to deploy in production?

**A**:
1. 使用 Docker Compose 配置反向代理（Nginx）
2. 配置 SSL 证书
3. 设置环境变量
4. 使用 `--server.headless true` 运行

---

## 许可证 / License

本项目采用 Apache License 2.0 许可证。

This project is licensed under Apache License 2.0.
