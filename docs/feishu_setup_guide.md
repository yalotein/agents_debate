# Feishu Debate Bot - Complete Setup Guide from Scratch

This document provides complete step-by-step instructions for building a Feishu multi-agent debate system from scratch.

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Step 1: Create Feishu App](#step-1-create-feishu-app)
3. [Step 2: Configure App Permissions](#step-2-configure-app-permissions)
4. [Step 3: Get App Credentials](#step-3-get-app-credentials)
5. [Step 4: Subscribe to Events](#step-4-subscribe-to-events)
6. [Step 5: Add App to Group](#step-5-add-app-to-group)
7. [Step 6: Deploy Webhook Server](#step-6-deploy-webhook-server)
8. [Step 7: Configure Environment Variables](#step-7-configure-environment-variables)
9. [Step 8: Configure Webhook Callback](#step-8-configure-webhook-callback)
10. [Step 9: Run Test](#step-9-run-test)
11. [Common Issues](#common-issues)

---

## Prerequisites

### Required Resources

- ✅ Feishu account (enterprise or personal account)
- ✅ Server with internet access (or local development environment)
- ✅ Python 3.8+ environment

### Install Project Dependencies

```bash
cd /home/xiaozhou/Projects/agents_debate
pip install -r requirements.txt
```

---

## Step 1: Create Feishu App

### 1.1 Visit Feishu Open Platform

Open your browser and visit: https://open.feishu.cn/

If not logged in, log in with your Feishu account.

### 1.2 Create Enterprise Self-Built App

1. Click **"Create Enterprise Self-Built App"** in the upper right corner
2. Select app type: **Enterprise Self-Built App** (this is the correct option!)
   - ⚠️ Don't select "Agent Template" - that's for connecting existing AI platforms
   - ✅ Select "Enterprise Self-Built App" - We write our own code, only need Feishu's messaging channel
3. Click **"Create App"**

### 1.3 Fill App Information

For each bot app, fill in the following information:

| Field | Description | Example |
|-------|-------------|---------|
| App Name | Name of the debate bot | "DebateBot-Technical Expert" |
| App Description | Brief description of app purpose | "Agent participating in AI topic debates" |
| App Icon | Upload or select icon | Recommend using different icons to distinguish |

**Repeat**: Create multiple apps based on your needs (recommend 2-4)

### Why Not Use "Agent Template"?

Feishu's "Agent Template" is a shortcut for connecting **existing AI platforms** (like OpenClaude, Hermes Agent).

Our project **writes debate logic ourselves**, only using Feishu as a messaging channel, so "Enterprise Self-Built App" is more flexible and appropriate.

### 1.4 Record App Information

After creation, you will see the app's **App ID** and **App Secret**.

⚠️ **Important**: Please record this information immediately, format as follows:

```
App 1:
- App ID: cli_xxxxxxxxxxxx
- App Secret: xxxxxxxxxxxxxxxxxxxxxxxx

App 2:
- App ID: cli_yyyyyyyyyyyyyy
- App Secret: yyyyyyyyyyyyyyyyyyyyyyy

...
```

---

## Step 2: Configure App Permissions

### 2.1 Enter App Management

1. In the app list, click the app you just created
2. Go to **"App Features"** → **"Permission Management"**

### 2.2 Enable Required Permissions

Search and enable the following permissions:

| Permission Name | Permission ID | Description |
|----------------|---------------|-------------|
| Get and Send Messages | `im:message` | Send and receive messages |

> 💡 **Tip**: Receiving group messages is mainly implemented through **event subscription**, see Step 4.

### 2.3 Publish Permissions

1. After configuring permissions, click **"Publish Version"** or **"Save and Publish"**
2. Fill version description, e.g.: "Initial version"
3. Click publish

---

## Step 3: Get App Credentials

### 3.1 Get Credential Information

On the app management page, find the **"Credentials & Basic Information"** page.

You need to record the following information:

| Credential | Description | Location |
|------------|-------------|----------|
| App ID | App unique identifier | Displayed at top of page |
| App Secret | App secret | Click **"View"** or **"Generate"** |
| Encrypt Key | Encryption key | For event verification, optional but recommended |
| Verification Token | Verification token | For Webhook verification |

### 3.2 Generate Encrypt Key (Optional but Recommended)

1. On the **"Event Subscription"** page
2. Find **"Encrypt Key"** settings
3. Click generate or manually enter (43-character random string)

---

## Step 4: Subscribe to Events

### 4.1 Enter Event Subscription

1. On the app management page, find **"Event Subscription"** → **"Subscribe to Events"**
2. Or find **"Add Event"** in the left menu

### 4.2 Subscribe to Message Events

Search and subscribe to the following events:

| Event Name | Event ID | Description |
|------------|----------|-------------|
| Receive Messages | `im.message.receive_v1` | Receive messages sent in groups |

### 4.3 Configure Event Callback Address (Configure Later)

**Do not fill in** the callback address now, configure after Webhook server starts.

---

## Step 5: Add App to Group

### 5.1 Create Feishu Group

1. Open Feishu client (PC or mobile)
2. Create a new group
3. Set group name, e.g., "AI Debate Test Group"

### 5.2 Add App to Group

1. In group settings, select **"Group Bots"** or **"Add Bot"**
2. Search and add the apps you created
3. **Repeat this step**, add all apps to the group

### 5.3 Get Group Chat ID

Method 1: Through Webhook (Recommended)
- When someone speaks in the group, Webhook will receive an event containing `chat_id`

Method 2: Through API
```bash
# Use Feishu API to get conversation list
# Need to get access_token first
curl -X GET "https://open.feishu.cn/open-apis/im/v1/chats" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

Record your group Chat ID, format like: `oc_xxxxxxxxxxxxxxxxxxxxxx`

---

## Step 6: Deploy Webhook Server

### 6.1 Local Development Mode (For Testing)

```bash
# Enter project directory
cd /home/xiaozhou/Projects/agents_debate

# Method 1: Run directly
python -m agents_debate.server.webhook_server

# Method 2: Use example script
python examples/feishu_debate.py webhook
```

Server defaults to running at: `http://0.0.0.0:8080`

### 6.2 Using Tunneling (For Local Testing)

Since Feishu needs a public address to access your Webhook, local development needs a tunneling tool:

**Using ngrok:**

```bash
# Install ngrok
# Visit https://ngrok.com/ to register and download

# Start tunneling
ngrok http 8080

# You will get a public address, like: https://abc123.ngrok.io
```

Record your public address: `https://your-domain.ngrok.io`

### 6.3 Server Deployment Mode

If you have a cloud server:

```bash
# Upload code to server
scp -r agents_debate user@your-server:/path/to/

# SSH login to server
ssh user@your-server

# Install dependencies
cd /path/to/agents_debate
pip install -r requirements.txt

# Start service (run in background)
nohup python -m agents_debate.server.webhook_server > webhook.log 2>&1 &
```

---

## Step 7: Configure Environment Variables

### 7.1 Create .env File

```bash
# Copy template
cp .env.example .env

# Edit configuration
nano .env
# Or use other editors: vim .env, vscode .env
```

### 7.2 Fill Feishu Configuration

Fill the credentials you obtained from Feishu Open Platform in the `.env` file:

```bash
# ===== Feishu App Configuration =====
# App 1 (e.g., Technical Expert Bot)
FEISHU_APP_ID_1=cli_abc123def456
FEISHU_APP_SECRET_1=xyz789xyz789xyz789xyz789xyz789xyz789
FEISHU_ENCRYPT_KEY_1=abcdefghijklmnopqrstuvwxyz1234567
FEISHU_VERIFICATION_TOKEN_1=token_abcdefghijklmnopqrstuvwxyz

# App 2 (e.g., Ethics Scholar Bot)
FEISHU_APP_ID_2=cli_def456ghi789
FEISHU_APP_SECRET_2=uvw123uvw123uvw123uvw123uvw123uvw123
FEISHU_ENCRYPT_KEY_2=bcdefghijklmnopqrstuvwxyz2345678
FEISHU_VERIFICATION_TOKEN_2=token_bcdefghijklmnopqrstuvwxy

# App 3 (Optional)
FEISHU_APP_ID_3=cli_ghi789jkl012
FEISHU_APP_SECRET_3=rst456rst456rst456rst456rst456rst456
FEISHU_ENCRYPT_KEY_3=cdefghijklmnopqrstuvwxyz3456789
FEISHU_VERIFICATION_TOKEN_3=token_cdefghijklmnopqrstuvwxyza

# App 4 (Optional)
FEISHU_APP_ID_4=cli_jkl012mno345
FEISHU_APP_SECRET_4=opa789opa789opa789opa789opa789opa789
FEISHU_ENCRYPT_KEY_4=defghijklmnopqrstuvwxyz4567890
FEISHU_VERIFICATION_TOKEN_4=token_defghijklmnopqrstuvwxyzabcde

# ===== Feishu Group Configuration =====
FEISHU_GROUP_CHAT_ID=oc_a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6

# ===== Webhook Server Configuration =====
WEBHOOK_PORT=8080
WEBHOOK_HOST=0.0.0.0

# ===== AI Provider Configuration (For Debate) =====
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-xxxxx
AI_MODEL=claude-3-5-sonnet-20241022

# ===== Debate Configuration =====
DEBATE_TOPIC=AI will surpass human intelligence within 10 years
DEFAULT_MAX_ROUNDS=3
SHUFFLE_SPEAKERS=true
```

### 7.3 Configuration Description

| Configuration | Description | Required |
|--------------|-------------|----------|
| FEISHU_APP_ID_N | App ID for Nth app | ✅ |
| FEISHU_APP_SECRET_N | Secret for Nth app | ✅ |
| FEISHU_ENCRYPT_KEY_N | Encryption key for Nth app | ⭕ Recommended |
| FEISHU_VERIFICATION_TOKEN_N | Verification token for Nth app | ⭕ Recommended |
| FEISHU_GROUP_CHAT_ID | Target group ID | ✅ |
| WEBHOOK_PORT | Webhook service port | ✅ |
| AI_PROVIDER | AI service provider | ✅ |
| ANTHROPIC_API_KEY | Claude API key | ✅ |

---

## Step 8: Configure Webhook Callback

### 8.1 Determine Callback Address

Based on your deployment method, callback address format is as follows:

| Deployment Method | Callback Address Format | Example |
|-------------------|------------------------|---------|
| Local+ngrok | `https://your-domain.ngrok.io/webhook/feishu/bot_0` | `https://abc.ngrok.io/webhook/feishu/bot_0` |
| Cloud Server | `http://your-server-ip:8080/webhook/feishu/bot_0` | `http://123.45.67.89:8080/webhook/feishu/bot_0` |

**Note**: `bot_0` corresponds to the first app (`FEISHU_APP_ID_1`), `bot_1` corresponds to the second, and so on.

### 8.2 Configure Callback in Feishu Platform

1. Return to Feishu Open Platform
2. Enter App → **"Event Subscription"**
3. Find **"Request Address"** settings
4. Fill in callback address and save

### 8.3 Verify Configuration

After saving, Feishu will send a verification request to your server. If configured correctly, status should show:

✅ **Verified** or **Normal**

---

## Step 9: Run Test

### 9.1 Start Webhook Server

```bash
# Terminal 1: Start Webhook server
python -m agents_debate.server.webhook_server
```

You should see:

```
Starting webhook server on 0.0.0.0:8080
Webhook endpoint: http://0.0.0.0:8080/webhook/feishu/<bot_id>
Control API: http://0.0.0.0:8080/api/control/
Initialized N Feishu bots
INFO:     Started server process [xxxxx]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080
```

### 9.2 Run Feishu Debate

```bash
# Terminal 2: Start debate
python examples/feishu_debate.py
```

You should see:

```
Starting Feishu debate...
Initialized N Feishu bots
Created N agents (AI: N, Human: 0)
Debate setup complete
Starting debate on: AI will surpass human intelligence within 10 years
Agents: Bot_1, Bot_2, Bot_3, Bot_4
Feishu group: oc_xxxxxxxxxxxxxx
...
```

### 9.3 Observe in Feishu Group

1. Open Feishu group
2. You should see each Bot automatically start speaking and debating
3. Send `/pause` in the group to pause the debate
4. Send `/resume Your point` to inject human input
5. Send `/stop` to stop the debate

---

## Common Issues

### Q1: Webhook Verification Failed

**Symptom**: Feishu platform shows verification failed

**Solution**:
1. Check if server is running normally: `curl http://localhost:8080/health`
2. Check if firewall allows the port
3. Confirm Encrypt Key and Verification Token are configured correctly
4. Check server logs to confirm verification request was received

### Q2: Bot Not Speaking in Group

**Symptom**: Debate runs normally, but no messages in Feishu group

**Solution**:
1. Check if `FEISHU_GROUP_CHAT_ID` is correct
2. Confirm Bot has been added to the group
3. Check if app permissions are published
4. Check error messages in server logs

### Q3: Not Receiving Group Messages

**Symptom**: Speaking in group, but Webhook receives no events

**Solution**:
1. Confirm subscribed to `im.message.receive_v1` event
2. Check event callback address configuration
3. Confirm Webhook server is running normally
4. @mention the bot in Feishu group to trigger message

### Q4: How Many Feishu Apps Are Needed?

**Answer**: Based on your debate needs

- Minimum: 2 (1 pro, 1 con)
- Recommended: 3-4 (add neutral perspectives)
- More: 5+ (complex multi-stance debates)

**Key**: However many are configured in environment variables, that many will be enabled. Not forced to be 4.

### Q5: Can I Use Different AI Models?

**Answer**: Yes

Configure in `.env`:

```bash
# Use Claude
AI_PROVIDER=anthropic
AI_MODEL=claude-3-5-sonnet-20241022

# Or use OpenRouter (supports multiple models)
AI_PROVIDER=openrouter
AI_MODEL=anthropic/claude-3-opus

# Or use OpenAI
AI_PROVIDER=openai
AI_MODEL=gpt-4
```

### Q6: How to Customize Bot Personas?

**Answer**: Configure in code

```python
# Edit examples/feishu_debate.py or create your own script

from agents_debate.core.config import AgentConfig

agents = [
    AgentConfig(
        name="Technical Expert",
        stance="support",
        role="You are a tech-optimist AI expert who believes technological progress will benefit humanity"
    ),
    AgentConfig(
        name="Ethics Scholar",
        stance="oppose",
        role="You are an AI ethics researcher concerned with potential risks of AI development"
    ),
    AgentConfig(
        name="Economist",
        stance="neutral",
        role="You are an economist analyzing the impact of AI development from an economic perspective"
    ),
    # Add more...
]
```

---

## 🎯 Quick Checklist

After completing the following checks, the system should run normally:

- [ ] Created apps on Feishu Open Platform (2 or more)
- [ ] Configured and published app permissions
- [ ] Obtained App ID and Secret for all apps
- [ ] Subscribed to message events
- [ ] Added apps to Feishu group
- [ ] Obtained group Chat ID
- [ ] Installed project dependencies
- [ ] Configured .env file
- [ ] Webhook server running normally
- [ ] Configured Webhook callback address
- [ ] Feishu platform shows verification passed
- [ ] Can see Bot in group (even if not speaking yet)

---

## 📞 Need Help?

If you encounter problems, please check:

1. **Server Logs**: View webhook server output
2. **Feishu Platform Logs**: View event subscription logs on Feishu Open Platform
3. **Environment Variables**: Confirm `.env` configuration is correct
4. **Network Connection**: Confirm server can be accessed by Feishu

---

## Next Steps

After configuration is complete, you can:

1. Try running a simple 2-person debate
2. Gradually increase bot count and complexity
3. Customize different persona roles
4. Try human intervention (/pause, /resume)
5. Enable speaker shuffling (shuffle)

Happy debating! 🎉
