# The Feishu bridge

`agents-debate bridge feishu` follows one debate into one Feishu group and passes the group's
messages back to the debate. It is an ordinary client of the debate API (decision D2): it holds
no engine code, no database credential and no model key, only the key of its own account and the
Feishu app's settings.

## What the group sees

- Each accepted speech, titled with the speaker, stance and round.
- When the debate ends, its result document (`debate-result/1` as markdown). When no synthesis
  was written (no judge, a stop, a judge failure) the document says so.
- A reply to every command (`/pause`, `/resume`, `/stop`) with its result or the reason it was
  refused, a reply to every message passed on, and a reply to every message that was dropped
  saying why: not bound to an account, older than 5 minutes, longer than 2,000 characters, or not
  plain text.
- Nothing for a message from another chat, from a bot, a repeat of one already handled, or a
  request that failed the signature or token check.

Every post is plain text (`post` messages with `text` elements only): markdown, links and
`<at>` mentions in debate text are shown as typed, never rendered. A long post is sent in pieces;
each piece has its own Feishu `uuid`, the same on every retry and after a restart, so Feishu keeps
one message per piece. When a piece still fails after three tries the group gets a short note that
the rest is missing.

## Who may do what

The bridge account is an agents_memory account and a member of the workspace. A workspace owner
binds each Feishu sender (`open_id`) to an account of the workspace, for that bridge account:

```bash
agents-debate --workspace TEAM bridges bind USER --external-id ou_xxx \
    --bridge-user-id BRIDGE_ACCOUNT --name "Shown name"
agents-debate --workspace TEAM bridges list
agents-debate --workspace TEAM bridges unbind --external-id ou_xxx --yes
```

A message from a bound sender runs as the bound account: it becomes an intervention named with
the binding's name, and `/pause`, `/resume` and `/stop` work only when that account is a host of
the debate (its creator or a workspace owner). An unbound sender is told their `open_id` and that
an owner must bind it. Removing the account from the workspace stops its binding at once.

All three calls are a workspace owner's, `bridges list` included: a member is answered `OWNER_REQUIRED`.
The web app's Integrations page makes the same calls (below).

## The Integrations page

The web app has one page for the bridge, `/w/<workspace>/integrations/feishu`, linked from the
workspace settings and from the account menu. It shows whether debates can be followed and steered
from a Feishu group, and what is missing:

- **The badge and the checks.** READY when every check is met. An integration that is not set up is
  NOT READY in a neutral badge with unticked boxes: it is not an error. A check says only whether
  something is present: the bridge client (`FEISHU_APP_ID` and `FEISHU_APP_SECRET`), the group chat
  id, the verification token and the encrypt key, and whether at least one sender is bound. The first
  three come from `system.doctor`, which reports whether each setting is in the debate server's own
  environment. The bridge reads the settings where it runs, so a bridge started on another host is not
  checked here. No value is ever shown.
- **The set-up steps**, expanded when nothing is configured, and a link to this guide at
  `/docs/usage/feishu-bridge.md` on the app's own origin (the web build takes the file along and the
  API serves it as plain text).
- **The server variables** (owners): each setting's name and what it is for, in a drawer. Nothing on
  the page edits or shows a secret.
- **The sender bindings** (owners): the list, Bind a sender, and Unbind, which asks first. The
  account a sender speaks as and the bridge account are picked from the workspace's members, never
  typed. A member reads the badge and the checks and is told that the bindings are an owner's to see.

"Check again" reads the server's status once more; the page also reads it again when its window
regains focus.

## Run it

Settings (see `config/secrets.env.example`, section 7): `FEISHU_APP_ID`, `FEISHU_APP_SECRET`,
`FEISHU_VERIFICATION_TOKEN`, `FEISHU_ENCRYPT_KEY`, `FEISHU_GROUP_CHAT_ID`, and optionally
`FEISHU_API_BASE` (default `https://open.feishu.cn/open-apis`). The bridge refuses to start when
any setting whose name ends in `_DSN` or `_PASSWORD`, or `AD_SECRET_KEY`, is set: it holds no store
credential.

```bash
printf '%s\n' "$BRIDGE_KEY" | agents-debate bridge feishu --debate DEBATE_ID \
    --workspace TEAM --url https://debate.example --api-key-stdin --host 127.0.0.1 --port 8020 \
    --state /var/lib/agents-debate/bridge-DEBATE_ID.json
```

It listens on one route, `POST /feishu/events`, and nothing else. Every request must be encrypted
with the app's Encrypt Key and signed (`X-Lark-Signature`), carry the verification token, and be
at most 64 KiB; the signed timestamp and the message time must be within 300 seconds, and an event
id is handled once (a repeated command or message does nothing in the debate, after a restart
too). A request that stalls for 10 seconds, or has not sent its whole body 15 seconds after
it connected, is closed with no answer, and at most 32 are served at once. Put the
route behind your TLS proxy; the bridge itself speaks plain HTTP. It reconnects to the event stream
with `Last-Event-ID` and exits 0 once the result is posted. It starts after `--from SEQ`, else after
the seq saved in `--state FILE` (written after each event; use one file per debate; when it cannot
be written the bridge logs one warning and carries on), else at the debate's newest event. Give `--state` to a bridge a service manager restarts: the restarted
bridge posts what it missed, the result too when the debate ended meanwhile, and pieces it already
sent within the hour are not shown twice. Global flags may come first
(`agents-debate --url URL --workspace TEAM bridge feishu ...`).

## Owner steps for the live check (not done by the build)

The build tested the bridge against a local fake of Feishu with throwaway values. The check in a
real group needs secrets only the owner has:

1. Rotate the Feishu app secrets first (issue I-001, decision D7). In the Feishu developer
   console, for the app the bridge will use: reset the App Secret; under Events and Callbacks set
   an Encrypt Key and note the Verification Token; enable the bot.
2. Permissions: `im:message` (send messages as the app), `im:message.group_at_msg` (receive group
   messages that mention the bot) or `im:message.group_msg` (all group messages), then publish a
   version of the app.
3. Event subscription: request URL `https://<your public host>/feishu/events`, the event
   `im.message.receive_v1`. Feishu sends a URL check first; the bridge must be running to answer.
4. Add the bot to the group. Read the group's `chat_id` (`oc_...`) from the console's API explorer
   (`GET /open-apis/im/v1/chats`) and each person's `open_id` (`ou_...`): an unbound person who
   writes in the group is told their `open_id` by the bridge.
5. Make the bridge account: an agents_memory account, invited to the team as a member; sign in as
   it and mint a key pinned to the team (`agents-debate keys create --label feishu-bridge --pin
   TEAM`). Put the key, never a model key, in the bridge host's environment or pass it on stdin.
6. As a workspace owner, bind each person: `agents-debate bridges bind <account id> --external-id
   ou_... --bridge-user-id <bridge account id> --name ...`.
7. Create and start a debate, run `agents-debate bridge feishu --debate <id> ...` with the five
   `FEISHU_*` settings, and check in the group: a speech appears; the host's `/pause` is answered
   "Paused" and a non-host's `/pause` is answered with "Only the host of this debate can do this";
   a message from an unbound person is answered with the reason; the result appears at the end.
