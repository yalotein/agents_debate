# Feishu Group Debates — Step-by-Step Setup Guide (with screenshots)

Run agents_debate inside a Feishu (Lark) group: debaters appear as bots, the moderator and judge post through bots too, and group members **@ a bot** to make that specific agent respond mid-debate.

This guide walks through the whole setup on the [Feishu Open Platform](https://open.feishu.cn/) with a screenshot for every step. The screenshots show an existing app named 反对者 ("Opponent") — yours will look the same once you create one.

> **Time needed**: ~15 minutes per bot. For a full debate you need **at least 2 bots** (e.g. 支持者/Pro, 反对者/Con, 中立者/Neutral, plus an optional 主持人/Moderator), so budget ~30–60 minutes total.

---

## What you'll end up with

By the end of this guide you will have:

1. **N Feishu custom apps**, each acting as one debate bot in your group
2. Their `App ID` / `App Secret` pairs in your `.env`
3. The group's `chat_id`
4. A running debate in your group where members **@ a bot** to intervene

---

## Step 1 — Log in and open the developer console

Open [open.feishu.cn](https://open.feishu.cn/) and log in with your Feishu account (scan the QR code with the Feishu mobile app). Then click **Developer Console** (top right) and go to the app page: [open.feishu.cn/app](https://open.feishu.cn/app).

You'll see your custom apps list (empty at first):

![App list](assets/feishu/01-app-list.png)

The screenshot above shows three existing debate bots (反对者 / 中立者 / 支持者). For a new setup this page will be empty — the blue **Create Custom App** button is what you'll click.

## Step 2 — Create the first bot app

Click **Create Custom App**. In the dialog:

- **Name**: your bot's debate persona, e.g. `支持者` (Pro), `反对者` (Con), `中立者` (Neutral) — group members will @ this name
- **Description**: the persona shown on the app page, e.g. "你的任务：寻找问题和漏洞来反驳辩题，指出逻辑谬误、举例反例、强调负面impact"
- **Icon**: pick any — it becomes the bot's avatar in the group

![Create dialog](assets/feishu/02-create-dialog.png)

Click **Create**. Repeat for each debate bot (2–4 total).

> **Naming and slot mapping**: the documented `examples/feishu_debate.py` entrypoint assigns configured apps in numeric order to `Bot_1`…`Bot_4`. Its default mention aliases are `支持者` (Bot_1), `反对者` (Bot_2), `中立者` (Bot_3), and `研究员` (Bot_4). For the documented setup, name each Feishu app to match its alias and configure slots contiguously starting at `_1`; custom app names need a matching code-level `bot_name_mapping` change. Group members can then @mention the corresponding bot to route to that debate agent.

## Step 3 — Enable the bot capability

Open your new app → **Add Features** (left sidebar) → add **Bot** 机器人.

After enabling, the **Bot** page looks like this:

![Bot feature](assets/feishu/08-bot.png)

This is what makes the app appear as an addable bot in group settings.

## Step 4 — Grant API permissions

Open **Permissions & Scopes** (权限管理) and add these scopes (click **Add permission scopes to app**, search by name):

| Scope | Name | Why |
|---|---|---|
| Read and send direct messages and group chat messages | `im:message` | Send bot messages to the group |
| Read all messages in associated group chats (sensitive) | `im:message.group_msg` | Long-polling mode reads group messages |
| Receive users' mentions | `im:message.group_at_msg:readonly` | Detect @mentions for interrupts |
| Obtain and update group information | `im:chat` | Resolve the group chat_id |

![Permissions](assets/feishu/04-permissions.png)

Each granted scope shows **✅ Added** as in the screenshot above.

> **Tip**: the search box on this page accepts scope names — type `im:message` to filter the messaging scopes quickly.

## Step 5 — Configure event subscription (long-polling mode)

agents_debate supports two transports. **Long-polling is the default and easiest** — no public domain, no TLS, no webhook configuration:

Open **Events & Callbacks** (事件与回调). In **Event configuration**, select the subscription mode **Receive events as persistent connection** (long polling, marked "Recommended"):

![Events](assets/feishu/05-events.png)

Then under **Events added**, click **Add Events** and subscribe to:

- `im.message.receive_v1` — receive group messages (required for @mention interrupts)

> **Webhook mode (alternative)**: if you prefer webhooks you need a public HTTPS endpoint; set the request URL in the **Callback Configuration** tab and run `python examples/feishu_debate.py webhook --confirm-live`. The embedded receiver and debate must run in the same process for @interrupt to stop the active Claude process. Do not run the standalone webhook module in a separate process for debate controls: gateway state is process-local. Long-polling avoids public ingress — prefer it unless you have a reason.

## Step 6 — Get the App ID and App Secret

Open **Credentials & Basic Info** (凭证与基础信息):

![Credentials](assets/feishu/06-credentials.png)

Copy the **App ID** (`cli_...`) and **App Secret** for this app — you'll paste them into `.env` in Step 8. Repeat for every bot app and keep the pairs straight (bot 1 ↔ `FEISHU_APP_ID_1`, etc.).

## Step 7 — Publish the app

A bot only works in groups after its first version is **released and approved**.

Open **Version Management & Release** (版本管理与发布) → **Create Version**:

![Version management](assets/feishu/07-version.png)

Fill in the version notes (anything), submit, and have your organization admin **approve** the release. In the screenshot above, version 1.0.0 shows **Released** — that's the state you need (the app card in the app list will show **Enabled**).

> **Approval**: in your own tenant you are often both developer and admin; in a company tenant ping your Feishu admin. Until approved, the bot can't be added to groups.

## Step 8 — Configure `.env`

Add one block per bot to your project root `.env` (copy from `.env.example`):

```bash
# Bot 1 — 支持者 (Pro)
FEISHU_APP_ID_1=cli_xxxxxxxxxxxxx
FEISHU_APP_SECRET_1=xxxxxxxxxxxxxxxxxxxxxxxx

# Bot 2 — 反对者 (Con)
FEISHU_APP_ID_2=cli_yyyyyyyyyyyyy
FEISHU_APP_SECRET_2=yyyyyyyyyyyyyyyyyyyy

# Bot 3 — 中立者 (Neutral)   (optional)
FEISHU_APP_ID_3=cli_zzzzzzzzzzzzz
FEISHU_APP_SECRET_3=zzzzzzzzzzzzzzzzzzzz

# Group to debate in
FEISHU_GROUP_CHAT_ID=oc_xxxxxxxxxxxxxxxxx
```

`FEISHU_VERIFICATION_TOKEN_*` authenticates webhook events and URL verification; long-polling does not use it. When `FEISHU_ENCRYPT_KEY_*` is configured, the webhook receiver verifies Feishu's raw-body SHA-256 signature and decrypts AES-256-CBC event envelopes. Install the `server` extra, which includes the crypto implementation. Public webhook use still requires an authorized HTTPS callback route and a live handshake/event test; the local crypto and route tests alone do not qualify a deployment. Use long-polling when no callback ingress is available.

## Restart and duplicate-delivery behavior

Both transports act only on messages from the `FEISHU_GROUP_CHAT_ID` group created in the last five minutes; other chats, older messages and messages without a creation time are ignored, and with no group configured nothing is trusted. Webhook replay detection, long-poll processed-message IDs, and pending gateway controls are process-local and reset on restart; the default long-poll mode ignores messages older than the new process's startup timestamp. Do not treat restarts as exactly-once delivery or debate resume. See the detailed [Feishu delivery/restart limitations](../FEISHU_PERMISSIONS.md#delivery-deduplication-and-restart-behavior) before deploying multiple workers.

## Step 9 — Add the bots to your group

In the Feishu group: **Settings (⚙️) → Group bots (群机器人) → Add bot (添加机器人)**, and add each debate bot you created. This requires group owner/admin rights.

## Step 10 — Get the group `chat_id` and run

With at least one bot in the group:

```bash
python examples/get_chat_id.py --confirm-live
```

This lists the groups your bot has joined with their `chat_id` (`oc_...`). Put it in `.env` as `FEISHU_GROUP_CHAT_ID`, then start the debate:

```bash
python examples/feishu_debate.py longpoll --confirm-live
```

The bots will debate in the group. Any member can **@ a bot** mid-debate — that agent is promoted to speak next and answers the question. See [FEISHU_MENTION_GUIDE.md](FEISHU_MENTION_GUIDE.md) for the interrupt mechanics.

## In-app guide

The same steps are summarized inside the web UI: from an agents_debate source checkout, start `streamlit run gui/app.py` at the repository root and open the **📱 飞书** page — it auto-detects your current `.env` state and links back to this document. The GUI files are not included in the wheel or sdist.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Bot doesn't appear in "Add bot" list | App version not released/approved, or bot capability missing | Step 3 + Step 7; check the app card shows **Enabled** |
| `230027` permission error in logs | Missing `im:message.group_msg` scope | Add the scope (Step 4), then **create and release a new version** — permission changes only take effect after a release |
| Bot added but silent | Wrong `FEISHU_GROUP_CHAT_ID` or bot not in that group | Re-run `examples/get_chat_id.py` with a bot that's in the target group |
| @mentions not detected | `im.message.receive_v1` event not subscribed (long-polling) | Step 5, then release a new version |
| Multiple bots, one speaks for all | `FEISHU_APP_ID_N` pairs mixed up between bots | Re-check Step 8 pairs; each bot needs its own app |
| 401 / invalid access token | Wrong `App Secret` or secret rotated | Re-copy from Step 6 |
