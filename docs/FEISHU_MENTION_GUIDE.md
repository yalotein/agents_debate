# Feishu @Mention Feature Setup Guide

This guide details how to configure the Feishu bot's @mention feature, enabling bots to respond to @mentions in group chats.

## Feature Description

When users @mention in a Feishu group, the bot will:
1. Detect the @mention
2. If a debate is running, the current speaker will stop
3. The @mentioned bot will immediately respond
4. The debate then continues normal flow

Plain-text messages and rich-text `post` messages are accepted in both webhook
and long-poll modes. Rich-text paragraphs are flattened in display order, and
`at` elements are resolved using Feishu mention metadata plus the configured
`bot_name_mapping`. When a mapping is configured, only mapped participant
names are targeted; unknown names do not select an arbitrary debate agent.
Without a mapping, legacy internal-name/role aliases remain available.

## Prerequisites

- Feishu bot configured (see `ENVIRONMENT.md`)
- Feishu bot added to the group
- Webhook server can receive Feishu events

## Setup Steps

### 1. Get Feishu App Credentials

1. Visit [Feishu Open Platform](https://open.feishu.cn/app)
2. Create or select your custom app
3. Record the following:
   - **App ID** (format: `cli_xxxxxxxxxxxxx`); use your own value and never publish it with credentials
   - **App Secret** (found on Credentials & Basic Info page)

### 2. Configure Event Subscription

1. Go to app details page
2. Click "Event Subscription" on the left
3. Add the following event:
   - `im.message.receive_v1` - Receive group messages
4. Configure **Request URL**:

```
https://your-domain.example/webhook/feishu/bot_0
```

The final path segment is this application's internal bot ID, **not** the
Feishu App ID: use `bot_0` for `FEISHU_*_1`, `bot_1` for `FEISHU_*_2`, and so
on. Configure the matching `FEISHU_VERIFICATION_TOKEN_n` for every bot: a bot
without one answers 503 on every bind, loopback included. The receiver acts only
on messages from `FEISHU_GROUP_CHAT_ID` (required: without it every message is
refused) and drops events created more than 300 seconds ago or with no creation
time; with an encrypt key, a signature timestamp more than 300
seconds off is refused.

Use a domain with valid TLS. Do not expose the webhook over plain HTTP.

5. Click "Verify" to complete URL verification

### 3. Configure the Verification Token (Required)

1. On the event subscription page, click "Verification Token"
2. Copy the verification token
3. Add it to your `.env` file:

```bash
FEISHU_VERIFICATION_TOKEN_1=your_verification_token
```

### 4. Configure Environment Variables

Add to `.env` file:

```bash
# Feishu app credentials (replace placeholders locally; do not commit real values)
FEISHU_APP_ID_1=cli_yourAppID
FEISHU_APP_SECRET_1=yourAppSecret
FEISHU_VERIFICATION_TOKEN_1=your_verification_token

# Group ID
FEISHU_GROUP_CHAT_ID=oc_yourGroupID

# Webhook server port
WEBHOOK_PORT=8080
WEBHOOK_HOST=127.0.0.1
```

Keep the application bound to loopback behind a TLS-terminating, access-controlled
reverse proxy. If binding to a non-loopback interface is required, configure a
verification token for every bot first. The control API remains disabled unless
`DEBATE_CONTROL_TOKEN` is set; protect it with the same authenticated ingress.

### 5. Ensure Server Accessibility

**Option A: Using ngrok (Development/Testing)**

```bash
# Install ngrok
# Download: https://ngrok.com/download

# Start ngrok
ngrok http 8080

# Copy the HTTPS URL provided by ngrok
# Example: https://abc123.ngrok.io
```

Then configure in Feishu Open Platform:
```
Request URL: https://abc123.ngrok.io/webhook/feishu/bot_0
```

For additional bots, use their corresponding `bot_1`–`bot_3` route. Keep the
verification token configured; the tunnel's HTTPS URL does not replace bot
authentication. The control API remains disabled unless its separate token is
configured.

**Option B: Using Cloud Server**

Ensure:
- Server has public IP
- Port 8080 is open
- HTTPS configured (required by Feishu)

### 6. Add Bot to Group

1. In Feishu group, click "Settings"
2. Click "Group Bots" → "Add Bot"
3. Select your created app
4. Confirm addition

### 7. Start Service

```bash
# Start webhook receiver and debate together in ONE process
python3 examples/feishu_debate.py webhook --confirm-live
```

Do not start `agents_debate.server.webhook_server` as a separate process and
expect it to interrupt a debate in another process: the message gateway and
active Claude process are process-local. This example embeds the authenticated
webhook receiver in the same process as the debate. Keep `WEBHOOK_HOST`
loopback-bound behind a TLS-terminating, access-controlled reverse proxy, or
use the recommended `longpoll` mode instead.

### 8. Test @Mention

Send in Feishu group:
- `@支持者 你好`
- `@反对者 说说你的看法`
- `@中立者 你认为呢？`

## Bot Name Mapping

Chinese alias mapping configured in code:

| Chinese Name | Internal Name |
|--------------|---------------|
| @支持者 | Bot_1 |
| @反对者 | Bot_2 |
| @中立者 | Bot_3 |

You can modify this mapping in `examples/feishu_debate.py`:

```python
bot_name_mapping = {
    "Bot_1": "支持者",
    "Bot_2": "反对者",
    "Bot_3": "中立者"
}
```

## Workflow

```
User @支持者 你好
    ↓
Feishu sends webhook to server
    ↓
Same-process webhook receiver parses message
    ↓
Detected @支持者 (Bot_1)
    ↓
Current Claude process group is stopped → interrupt triggered
    ↓
Message queued for Bot_1
    ↓
Moderator selects Bot_1 as next speaker
    ↓
Bot_1 processes @mention message and responds
    ↓
Debate continues normal flow
```

## Troubleshooting

### Issue 1: No response to @mention

**Possible causes:**
1. Webhook URL configured incorrectly
2. Server not accessible from Feishu
3. Verification token mismatch

**Solutions:**
- Check webhook URL is correct
- Test connection using ngrok
- Check server logs

### Issue 2: Webhook verification fails

**Possible causes:**
- VERIFICATION_TOKEN configured incorrectly

**Solutions:**
- Confirm VERIFICATION_TOKEN in `.env` matches Feishu Open Platform

### Issue 3: Mentioned bot doesn't speak

**Possible causes:**
1. Bot name mapping mismatch
2. Debate already ended
3. Message format issue

**Solutions:**
- Check webhook server logs
- Confirm bot name mapping is correct
- Ensure debate is in progress

## Debug Logs

Webhook server outputs detailed logs:

```
[@mention] Received message event for bot cli_...
[@mention] Content: @支持者 你好
[@mention] Mentions: [{'type': 'user', 'user_name': '支持者'}]
[@mention] Current speaker: Bot_2
[@mention] Bot name mapping: {'Bot_1': '支持者', ...}
[@mention] Queuing message for Bot_1 (display: 支持者)
[@mention] Requesting interrupt for @支持者
```

Check these logs to help diagnose issues.

## Code Structure

Related files:
- `agents_debate/server/webhook_server.py` - Webhook server
- `agents_debate/nodes/moderator_node.py` - Speaker selection
- `agents_debate/nodes/agent_node.py` - Handle @mentions
- `agents_debate/core/message_gateway.py` - Message queue and interrupts

## Security Recommendations

1. Use VERIFICATION_TOKEN to verify requests
2. Don't hardcode secrets in code
3. Use environment variables for sensitive information
4. Use HTTPS in production
