# 33 · Frontend spec: lineage, archive, memory, agents, members, keys, settings

Parts: [30 overview and information architecture](30-frontend-spec.md) (sections 0, 1, 6) · [31 tokens and rules](31-frontend-tokens-and-rules.md) (2 to 5) · [32 core pages](32-frontend-pages-core.md) (7.0 to 7.6) · [33 more pages](33-frontend-pages-more.md) (7.7 to 7.16) · [34 components, live updates, accessibility, parity](34-frontend-components-live-parity.md) (8 to 10) · [tokens.css](tokens.css) · [contrast_check.py](contrast_check.py)

### 7.7 Lineage: follow-ups and what changed

- Route: `/w/:ws/debates/:id/lineage`.
- Job: show how the understanding of a topic changed from one debate to its follow-up.
- Who: every workspace member; starting a follow-up needs the host.
- Ships with Wave 8: `debates.create` gains `from_debate_id` and `debate-result/1` gains `carried[]` (35 B7, B8; section 10.3, [34-frontend-components-live-parity.md](34-frontend-components-live-parity.md)). The follow-up recalls the earlier result through memory.

```
+------------------------------------------------------------------------------------------------+
| [REPORT] [CLAIMS 14] [EVIDENCE 9] [TRANSCRIPT 17] [MEMORY] [LINEAGE]                           |
| LINE OF DEBATES                                              [ START A FOLLOW-UP DEBATE ]##    |
| 1  20 Nov 2026  Should Kimi K3 enter the next round?     [FINISHED]  Not enough evidence (LOW) |
|    |                                                     9 claims: 2 defended 4 open ...       |
| 2  21 Nov 2026  THIS DEBATE - carried Q1, Q3, A2         [FINISHED]  Bounded trial (MEDIUM)    |
|    |                                                     14 claims: 6 defended 2 open ...      |
| 3  (draft)      Follow-up on Q5                          [DRAFT]                               |
|                                                                                                |
| WHAT WAS CARRIED INTO THIS DEBATE, AND WHAT HAPPENED TO IT                                     |
| Q1  What does adapter training cost?     OPEN in debate 1   ->  ANSWERED in S6                 |
| Q3  Is the licence compatible?           OPEN in debate 1   ->  UNANSWERED                     |
| A2  K3 is cheaper to serve than baseline OPEN               ->  CONTESTED: DEFENDED            |
+------------------------------------------------------------------------------------------------+
```

- 390px: each debate is a card; each carried item stacks "before" above "after".
- Components: list rows, badge, claim card (compact), button, empty state.
- Data per debate in the line: order, date, topic, status, verdict with confidence word, claim counts by status, what it carried from its parent. Per carried item: its id and text, its state at the end of the parent, its state at the end of this debate, and a link to where it was settled.
- Actions: a row opens that debate; Start a follow-up opens the dialog of section 7.6 ([32-frontend-pages-core.md](32-frontend-pages-core.md)).
- States. Empty: "This debate has no parent and no follow-up yet." with Start a follow-up for the host. Loading: skeleton rows. Error: standard. Offline: standard; start is disabled. Permission denied: standard.

### 7.8 Archive

- Route: `/w/:ws/archive?status=&q=`.
- Job: find a past debate by its topic and land on its report.
- Who: owner and member.
- Ships in slice 1. It is the debates list of 7.3 for ended debates: `debates.list` with `status` (completed, stopped or failed) and `q` (the topic contains it). There is no second capability (35 B6). Searching inside claims, sources and questions is not built.

```
+------------------------------------------------------------------------------------------------+
| ARCHIVE                                                                                        |
| Past debates of this workspace, found by their topic.                                          |
| [FINISHED] [STOPPED] [FAILED]                     [ search the topic...            ] [MINE v]  |
| +--------------------------------------------------------------------------------------------+ |
| | STATUS      TOPIC                           SEATS         ROUNDS  UPDATED      OUTCOME     | |
| | [FINISHED]  Is the codon model overfit?     3 LOCAL       5/5     20 Nov 2026  Hold        | |
| | [STOPPED]   Pricing model for v2            3 LOCAL       2/5     18 Nov 2026  Partial     | |
| +--------------------------------------------------------------------------------------------+ |
| Rows 1-25                                                               [ PREVIOUS ] [ NEXT ]  |
+------------------------------------------------------------------------------------------------+
```

- 390px: the chips scroll; results are full-width cards.
- Components: the table, chips, search input, select and pagination of 7.3; empty state.
- Data and actions: those of 7.3, one status chip at a time (FINISHED first). A row opens the report. The outcome column fills in Wave 7 (`outcome`).
- States. Empty (no ended debate): "No ended debates yet." Empty (no match): "No ended debate has 'LoRA' in its topic" with "Clear the search". Loading: eight skeleton rows; the query stays editable. Error: standard. Offline: standard; search is disabled and the last rows stay. Permission denied: standard.

### 7.9 Memory

- Routes: `/w/:ws/debates/:id/memory` (one debate) and `/w/:ws/memory` (the workspace).
- Job: show what a debate was told from the past, what it added for the future, and what is still waiting to be published.
- Who: owner and member read. The host of a debate publishes it.
- Ships in slice 4.
- This page shows and publishes. It does not edit memory: the Memory Workbench does that, and a second editor would drift. A link opens the same workspace there.

Debate Memory tab:

```
| [REPORT] [CLAIMS 14] [EVIDENCE 9] [TRANSCRIPT 17] [MEMORY] [LINEAGE]                           |
| +-RECALLED INTO THIS DEBATE (3)---------------+ +-PUBLISHED FROM THIS DEBATE-------------------+|
| | Unverified claims from earlier debates.     | | Not in memory yet.                           ||
| | Given to A, B. Not sent to remote agents.   | | Publishing would write:                      ||
| | "Is model X ready?"           02 Oct 2026   | |   6 findings (agreed claims, verdict)        ||
| |   SUPPORT Agent_1: vendor benchmarks did    | |   3 open items (questions, blind spots)      ||
| |   not hold on our tasks [CONCEDED]          | |   2 ruled out (conceded claims)              ||
| | "Move memory to halfvec?"     20 Nov 2026   | |   9 sources                                  ||
| |   ...                                       | |                  [ PUBLISH TO MEMORY ]##     ||
| +---------------------------------------------+ +----------------------------------------------+|
```

Workspace memory page:

```
+------------------------------------------------------------------------------------------------+
| MEMORY   Yalotein Lab                                           [ OPEN THE MEMORY WORKBENCH ]  |
| [ALL 21] [PUBLISHED 14] [NOT PUBLISHED 7]                                  [search topic...]   |
| +--------------------------------------------------------------------------------------------+ |
| | DEBATE                              ENDED        RECALLED  PUBLISHED                       | |
| | Should Kimi K3 enter the next r...  21 Nov 2026  3         Not yet          [ PUBLISH ]    | |
| | Is the codon model overfit?         20 Nov 2026  0         6 findings, 2 ruled out, 5 src  | |
| |                                                            by Lin, 20 Nov 2026             | |
| +--------------------------------------------------------------------------------------------+ |
+------------------------------------------------------------------------------------------------+
```

The workspace page as built (row K.5; its chips, topic search and row's action since K:WEB-8, ADFIX-9):

- The chips are All (every debate of the workspace), Published and Not published (a debate that has ended and is not in memory yet), each with its count of the whole workspace; the chosen one lists what it names, so a live debate or a draft is under All alone.
- The topic search narrows the rows as the reader types: the debate's topic holds the words, any case. A chip or a search that leaves out every debate says so, and clears both.
- The row's action reads "Publish to memory", the app's one word for it. It is the host's (the debate's creator or a workspace owner), on a row that has ended and is not in memory yet, and opens the dialog of 7.6 on that debate's result; the row and the chips then say what was stored. An imported archive has no action (no result document to publish, as on its report), a debate that failed has none either (no result is written for it, and its Published cell says "No report was written for this debate.", the report's own sentence, where a row that waits says "Not in memory yet"), and a member who is not the host sees none.
- The list is read whole (`debates.list`, 200 rows at a time as its cursor leads), since the chips count every debate, and its rows are paged 25 at a time.
- The page lists every debate of the workspace, not the ended ones alone, so its empty state is "No debates yet." with the sentence the states below give.

- 390px: on the debate tab the two columns become a segmented control, Recalled and Published; workspace rows are cards.
- Components: card, badge, list rows, table, filter chips, search input, button, dialog (publish), empty state.
- Data, recalled: the recall state (given, nothing matched, memory unavailable, recall off); each earlier investigation with title and date; under it the recalled lines, each with speaker, stance and final status; which seats received them.
- Data, published: not yet, or who published and when, the investigation id, and the counts of findings, open items, ruled-out items and sources.
- Data, workspace row: debate, ended date, how many items it recalled, its publication.
- Actions: Publish to memory (the dialog of 7.6); open an earlier debate from a recalled line; Open the Memory Workbench (new tab, same workspace).
- States. Empty, recalled: "Nothing was recalled into this debate" plus the reason. Empty, published, before the end: "Nothing is published until the debate ends." Empty, workspace: "No debates yet. A finished debate can be published to memory, and later debates recall it." Memory not connected: "Memory is not connected for this workspace" with, for owners, a link to workspace settings. Loading: skeleton rows in each column. Error: an error block inside the column whose service failed, with the note "The debate and its report do not depend on memory", so a memory outage never hides a report. Offline: standard; publish is disabled. Permission denied: standard; members who are not the host see "Only the host of this debate can publish it".

### 7.10 Agents directory

- Routes: `/w/:ws/agents` and `/w/:ws/agents/:agentId`.
- Job: make an agent seatable: register it, prove the connection works, and show whether it answers now.
- Who: owner and member read and test. A member registers a connected agent; only an owner registers an endpoint agent. An agent is removed by an owner or by the member who registered it.
- Ships in slice 1 (local products, from `system.doctor`), slice 2 (connected agents and seat tokens, Wave 5), slice 4 (endpoint agents, Wave 9).

```
+------------------------------------------------------------------------------------------------+
| AGENTS                                         [ REGISTER A REMOTE AGENT ]##  [ CHECK ALL ]    |
| LOCAL AGENTS (run on the debate server)                                                        |
| +--------------------------------------------+ +--------------------------------------------+ |
| | [>_] Claude Code CLI          [READY]      | | [>_] Codex CLI               [NOT ENABLED] | |
| | 1 runner online, seen 10 s ago             | | Not enabled on this server.                | |
| +--------------------------------------------+ +--------------------------------------------+ |
| REMOTE AGENTS                                                                                  |
| +--------------------------------------------------------------------------------------------+ |
| | NAME            CONNECTION   HOST                HEALTH          CHECKED     BY       ..   | |
| | lab-b reviewer  ENDPOINT     lab-b.example       [READY] 212 ms  1 min ago   Diana    ..   | |
| | lin-laptop      CONNECTED    (dials in)          [OFFLINE]       seen 3 h ago  Lin    ..   | |
| | partner critic  ENDPOINT     critic.partner.ex.. [CARD CHANGED]  2 min ago   Diana    ..   | |
| +--------------------------------------------------------------------------------------------+ |
+------------------------------------------------------------------------------------------------+
```

Register dialog (640 wide; full screen at 390px):

```
| REGISTER A REMOTE AGENT                                                   [x] |
| CONNECTION   (o) Endpoint: we call the agent   ( ) Connected: the agent dials in |
| NAME         [ lab-b reviewer            ]                                    |
| AGENT CARD URL [ https://lab-b.example/.well-known/agent-card.json        ]  |
|              HTTPS only. Private addresses and redirects are refused.         |
| CREDENTIAL   [ ****************************                          (eye) ]  |
|              Stored on the server. It is never shown again.                   |
| Debate text will be sent to this agent, outside this workspace.               |
|                                         [ CANCEL ]  [ REGISTER AND CHECK ]## |
| +---------------------------------------------------------------------------+ |
| | [ok] Card read                          lab-b reviewer, 3 skills          | |
| | [ok] Probe turn answered                640 ms                            | |
| +---------------------------------------------------------------------------+ |
```

- Connected mode replaces the URL and credential fields with the next step: the dialog shows a seat token once, in a mono box with Copy, the line "This is the only time the token is shown", and the command to run on the agent's machine (`agents-debate seat --agent lin-laptop --provider claude_code`, which reads the token from `AGENTS_DEBATE_SEAT_TOKEN` or `--seat-token-stdin`). It closes only on "I saved it". The row then reads "Waiting for the agent to connect" until it does.
- A new agent counts as ready only after one probe turn is answered. A failed check shows which step failed and the server's reason.
- Agent page: name; connection mode and host; the agent card (description, skills with their descriptions, protocol version); who registered it and when; health now and the last check; and the actions Check now, Accept the changed card (owners; a dialog shows what changed), Remove.
- Seat tokens, on the page of a connected agent (35, closing note): a table from `seat_tokens.list` (prefix `sk_ad_seat_...`, created, last used, expires, revoked), "New token" (`seat_tokens.create`, shown once as above), and Revoke on each live token (`seat_tokens.revoke`: a destructive dialog that names the prefix and says the agent's next call is refused). Who: the member who registered the agent, or an owner.
- 390px: the two local cards stack; the remote table becomes cards.
- Components: card, table, badge, dialog, input, radio group, checklist, code block with copy, button, destructive button.
- Data per local product: name, readiness and its reason, runners online and when last seen. Per remote agent: name, connection mode, host, health (READY, OFFLINE, NOT CHECKED, CARD CHANGED, FAILED with the reason), latency, last check or last seen, who registered it.
- Actions: Check and Check all re-run the checks and update badges in place. Register as described. Remove is a destructive dialog; it is refused while the agent is seated in a debate that has not ended, and the dialog lists those debates. To change a URL or a credential, remove the agent and register it again.
- States. Empty (no remote agents): "No remote agents yet. Register one to seat an agent that runs somewhere else." with the primary button. Local cards are always present. Loading: skeleton cards and rows. Error: standard; a failed check is a badge with its reason, not a page error. Offline: standard; badges show the last known health with "as of 15:02"; check, register and remove are disabled. Permission denied: a member sees "Endpoint" disabled in the dialog with the reason "Only an owner can register an agent that receives debate text outside this workspace"; another member's agent is read-only with "Registered by Lin. Only Lin or an owner can remove it."

### 7.11 Members and roles

- Route: `/w/:ws/members`.
- Job: control who is in the workspace and what they may do.
- Who: owners manage; members read.
- Ships in slice 1.

```
+------------------------------------------------------------------------------------------------+
| MEMBERS   Yalotein Lab                               [ ADD A MEMBER ]   [ INVITE PEOPLE ]##    |
| [MEMBERS 8] [INVITES 2]                                                                        |
| +--------------------------------------------------------------------------------------------+ |
| | NAME              EMAIL               ROLE        SEATS IN OPEN DEBATES             ..     | |
| | [DW] Diana Wu (you) diana@example.com [OWNER]     host of 4                    [ LEAVE ]  |  |
| | [LN] Lin          lin@example.com     [MEMBER]    debater in 1                 [ REMOVE ] |  |
| +--------------------------------------------------------------------------------------------+ |
| INVITES                                                                                        |
| | ana@example.com   MEMBER   sent 20 Nov by Diana   expires 27 Nov       [ RESEND ] [ REVOKE ] |
+------------------------------------------------------------------------------------------------+
```

- 390px: rows become cards; Remove or Leave is a full-width button in the card.
- Roles, ownership transfer and workspace delete are not in this app: the page links to the memory Workbench, "Manage roles in the memory Workbench" (35 B2).
- Components: tabs, table, badge, dialog, button, destructive button, link, toast.
- Data per member: name, email, workspace role, seats held in debates that have not ended. Per invite: email, role, invited by, sent, expires, state (pending, accepted, declined, expired).
- Actions:

| Action | Who | Result |
|---|---|---|
| Add a member | owner | `members.add`: a dialog with one email or account id and a role, for a person who already has an account. The row appears in place, or the dialog says why not. |
| Invite people | owner | A dialog (emails, one per line or comma-separated; role). It lists the result per address. An address with no account gets one, and a mailed link to set a password. |
| Remove member | owner | A destructive dialog that names the person and states that their seats in open debates become empty. |
| Resend, Revoke an invite | owner | Resend is Revoke then Invite again (`invites.revoke`, `invites.create`): a new link and expiry. Revoke is a destructive dialog. |
| Leave the workspace | any member, owners too | `members.remove` with your own id (35 B3): a destructive dialog; returns to `/w`. The last owner cannot leave (`LAST_OWNER`), and the dialog says so before it is sent. |

- A personal workspace shows no table: "This is your personal workspace. Create a team to add people."
- States. Empty: a team with only its owner shows the owner row and the hint "Invite the people you debate with"; the invites tab shows "No pending invites". Loading: skeleton rows. Error: standard. Offline: standard; every change is disabled. Permission denied: members see the list without Add, Invite or Remove, under the line "Only owners can change members"; Leave stays.

### 7.12 Accept an invite

- Route: `/invites/:inviteId`.
- Job: turn a link into membership.
- Who: the invited person; sign-in is required to accept.
- Ships in slice 1.

```
+------------------------------------------------------------------------------------------------+
|                                                                           EN|中   [theme]     |
|                                    AGENTS DEBATE                                               |
|                          +------------------------------------------+                         |
|                          | Join Yalotein Lab                        |                         |
|                          | Invited by Diana Wu as MEMBER            |                         |
|                          | Expires 27 Nov 2026                      |                         |
|                          |                          [ ACCEPT ]##    |                         |
|                          +------------------------------------------+##                        |
+------------------------------------------------------------------------------------------------+
```

- 390px: the card and the button are full width.
- Components: card, badge, button.
- Data: workspace name, inviter, role offered, expiry.
- Actions: Accept adds the membership and opens the workspace. There is no Decline in the first build (35 B4): an unused invite expires. Signed out, the one button reads "Sign in to accept".
- States. Empty: not applicable. Loading: a skeleton card. Error: "Error: this invite has expired", "was revoked", or "was sent to a different address", each with "Ask Diana Wu for a new one". Offline: standard. Permission denied: the wrong-address case, with "Sign out and switch account".

### 7.13 Access keys and connection help

- Route: `/account/keys`.
- Job: let a person's CLI, MCP client or script act as them, and tell them exactly how to connect.
- Who: any signed-in person, for their own keys. The page never lists another person's keys, including for owners.
- Ships in slice 1.

```
+------------------------------------------------------------------------------------------------+
| ACCESS KEYS                                                              [ CREATE A KEY ]##    |
| Keys let the CLI, an MCP client or a script act as you. People sign in with email.             |
| +--------------------------------------------------------------------------------------------+ |
| | NAME          KEY              WORKSPACE      CREATED    LAST USED    EXPIRES   STATE  ..  | |
| | laptop cli    sk_am_...9f2c    Yalotein Lab   12 Nov     2 min ago    90 days   ACTIVE ..  | |
| | old script    sk_am_...0b22    Personal       1 Sep      14 Sep       -         REVOKED    | |
| +--------------------------------------------------------------------------------------------+ |
| CONNECT                                                                                        |
| [CLI] [MCP] [HTTP API] [CONNECTED AGENT]                                                       |
| +--------------------------------------------------------------------------------------------+ |
| | 1. Install     pip install agents-debate                                         [ COPY ]  | |
| | 2. Sign in     agents-debate auth login                                          [ COPY ]  | |
| | 3. List        agents-debate debates list --workspace <workspace-id>             [ COPY ]  | |
| | 4. Watch       agents-debate debates watch <debate-id>                           [ COPY ]  | |
| +--------------------------------------------------------------------------------------------+ |
| Every action in this app has the same name in the CLI, the HTTP API and MCP.  [ PARITY TABLE ] |
+------------------------------------------------------------------------------------------------+
```

- 390px: the table becomes cards; code blocks scroll inside their own box and never widen the page; Copy stays visible.
- Components: table, dialog, tabs, code block with copy, badge, button, input, select, destructive button.
- Data per key: name, masked key (prefix and last four), the workspace it is pinned to, created, last used, expiry, state.
- Actions:

| Action | Result |
|---|---|
| Create a key | A dialog with name, workspace and expiry (30, 90, 365 days). It asks for the password every time: `keys.create` carries the password on every call, which is stricter than the five-minute window of README ruling B3. The next dialog shows the key once, in a mono box with Copy and the line "This is the only time the key is shown". It closes only on "I saved it", and survives a language or theme switch. |
| Revoke | A destructive dialog; the key's name must be typed. A toast confirms. |
| Rotate | Not in this app: a link to the memory Workbench, where a key is rotated (35 B2). Here a key is revoked and a new one created. |
| Copy | The button reads "Copied" for 2 seconds. Where the browser refuses, the text is selected and the button reads "Select and copy by hand". |
| Connect tabs | Each tab is three or four numbered commands with Copy. The MCP tab gives the server entry for a client configuration and the tool list. The HTTP tab gives the base URL, the authorization header, one `curl` that lists debates and one that follows a debate's event stream. The connected-agent tab points to the Agents page, because a seat uses a seat token, not an access key. Snippets contain the real workspace id and the placeholder `<key>`, never a real key. |

- States. Empty: "No access keys yet" with the primary button; the Connect section is shown anyway. Loading: skeleton rows. Error: standard. Offline: standard; the connection help stays readable and copyable. Permission denied: not applicable.

### 7.14 Settings

- Routes: `/account/settings` and `/w/:ws/settings`.
- Job: set how the product looks and speaks for you, sign out, and see a workspace's state.
- Who: any signed-in person for the account page. Owners act on the workspace page; members read it.
- Ships in slice 1. The sessions list and signing out one session or every other one wait for a memory-platform route in Wave 10 (35 B1); the page has Sign out only.

```
+------------------------------------------------------------------------------------------------+
| SETTINGS   [ACCOUNT] [WORKSPACE: Yalotein Lab]                                                 |
| +--------------------------------------------------------------------------------------------+ |
| | PROFILE              Diana Wu    diana@example.com                                         | |
| | INTERFACE LANGUAGE   (o) English  ( ) 中文         Debate language is set per debate.      | |
| | THEME                ( ) Light  ( ) Dark  (o) System                                       | |
| | ROOM                 [x] Follow the newest speech when I open a room                       | |
| |                      Speech text size (o) 16  ( ) 18  ( ) 20                               | |
| | PASSWORD             Change it with a mailed reset link.   [ SEND ME A RESET LINK ]        | |
| | SESSION              This browser                                            [ SIGN OUT ]  | |
| +--------------------------------------------------------------------------------------------+ |
+------------------------------------------------------------------------------------------------+

Workspace tab
| WORKSPACE     Yalotein Lab   TEAM   You are an OWNER   8 members                               |
| SERVER        [ok] Runner online, seen 10 s ago: Claude Code CLI                               |
|               [ok] Memory connected     [ok] Remote agents: A2A 1.0                            |
| OWNERSHIP     Transfer ownership or delete the workspace in the memory Workbench.  [ OPEN ]    |
```

- 390px: tabs become a select; each group is a full-width card with the label above the control.
- The ROOM group holds the follow switch and the text size only: the "Keyboard shortcuts in the room" switch drawn here before 2026-11-24 is out with the room keys (F79).
- Components: tabs, radio group, checkbox, button, link, checklist.
- Data: account: name, email, language, theme, room preferences. Workspace: name, kind, your role, member count, the server's own check (runners and the products they offer, memory, remote-agent protocol).
- Behaviour: language, theme and room preferences are stored in this browser and apply the moment they are chosen. There is no Save button anywhere on the page.
- Actions: Send me a reset link (`auth.reset_request` with your own email; the mailed link opens `/auth/reset`), because a password change with the current password stays in the memory platform (35 B5). Sign out (`auth.logout`). Transfer ownership and Delete the workspace link to the memory Workbench (35 B2).
- States. Empty: not applicable. Loading: skeleton rows; language and theme render from the browser at once. Error: standard, per group. Offline: standard; language and theme still change; everything else is disabled. Permission denied: members see the workspace tab without the ownership line, under "Only owners can change this workspace".

### 7.15 Integrations: Feishu

Built in the join row (J.9). Revised 2026-11-24 for rulings F65, F76 and F77: the text before them named operator ids, three checks read from the debate server's own settings and five set-up steps.

- Route: `/w/:ws/integrations/feishu`.
- Job: show whether debates can be followed and steered from a Feishu group, and what is missing if not.
- Who: owners bind, list and unbind senders. A member sees the badge and the check and is told the bindings are an owner's (F77).
- Ships in the join row, with the Feishu bridge (row 10.1). The debate server holds none of the Feishu settings ([50-keys-and-secrets.md](50-keys-and-secrets.md) section 3.3), so `system.doctor` reports no setting: it says only that the Feishu bridge is an API-client channel (F76, which replaces 35 B10).

```
+------------------------------------------------------------------------------------------------+
| INTEGRATIONS / FEISHU                                   [NOT READY]         [ CHECK AGAIN ]    |
| A Feishu group can follow a debate and send messages to it. Optional.                          |
| CHECKS                                                                                         |
| [  ] No sender is bound: the bridge answers every message with the reason until one is         |
| The debate server holds none of the Feishu settings: the bridge reads them where it runs.      |
| SET-UP STEPS                                                        [ SHOW WHAT EACH STEP SAYS ]  |
| 1 Create the app  2 Enable the bot  3 Permissions  4 Events  5 Server variables                  |
| 6 Bind senders  7 Run the bridge                                                                |
| [ SHOW THE SERVER VARIABLES ]   (names and meaning only; values are never displayed)           |
|                                                             [ OPEN THE SET-UP GUIDE ]           |
| SENDER BINDINGS                                                         [ BIND A SENDER ]     |
| Diana Wu  ou_...  speaks as diana · through bridge account feishu-bot · bound 23 Nov by Ada Wu  |
|                                                                                   [ UNBIND ]   |
+------------------------------------------------------------------------------------------------+
```

- 390px: checks, bindings and steps stack; the variables table becomes a definition list.
- Components: status badge, checklist, list with a confirm dialog, bind dialog, static numbered stepper, drawer (variable names and what each is for), button, link.
- Data: the badge (READY or NOT READY for an owner); one check, whether at least one sender is bound, read from `bridges.list` (F65 replaced the operator ids the design named); the sender bindings (name, Feishu `open_id`, the account it speaks as, the bridge account, when and by whom it was bound); the set-up steps; the six setting names (the five the bridge needs and the optional `FEISHU_API_BASE`) with what each is for. No secret value, app id or setting value is ever shown. A sender's `open_id` is the bridge's own identifier of a chat member and is shown because the page exists to bind it.
- An integration with no sender bound is NOT READY in a neutral outlined badge with an unticked box. It is not an error and uses no error colour. A member's badge says only owners can check, and reads neither READY nor NOT READY.
- Actions: Check again re-reads the server's report and, for an owner, the bindings; a failed re-check keeps the last status with its time. Bind a sender opens a dialog whose accounts are picked from the members, never typed; a sender always has a name (the typed one, else the member's own). Unbind asks first. A refused call shows its reason where it happened. Show the server variables opens the reference drawer, for owners. Open the set-up guide opens `docs/usage/feishu-bridge.md` from the app's own origin, as Markdown text. Nothing on this page edits a secret; they are set where the bridge runs. Reason: the same rule as for model keys, and the page stays safe to show on a shared screen.
- States. Empty: no sender bound shows the one check unticked; the steps are open when the page arrives. Loading: a skeleton. Error: standard, when the report or the bindings cannot be read, with Retry. Offline: standard; the last status with its time. Permission denied: a member sees the badge and the check without the bindings and without the variables drawer.

### 7.16 Not found and error

- Routes: any unknown path, and the application error boundary.
- Job: say plainly what happened and give one way forward.
- Who: anyone, signed in or not.
- Ships in slice 1.

```
+------------------------------------------------------------------------------------------------+
| AGENTS DEBATE                                                            EN|中   [theme]      |
|                                                                                                |
|                          404                        (display, textPrimary)                     |
|                          This page does not exist, or you do not have access to it.            |
|                          [ GO TO MY DEBATES ]##     Sign in with a different account           |
+------------------------------------------------------------------------------------------------+
```

- The error page uses the same layout with the `octagon-alert` icon, the title "Error: something went wrong on our side", the request id in mono with Copy, and the buttons "Try again" and "Go to my debates". 390px: the same, with 16px margins and full-width buttons.
- A 404 and "no access from outside the workspace" look the same. A member of the workspace who opens a deleted debate sees "This debate was deleted on 20 Nov 2026 by Diana Wu" instead.
- Components: button, link, code text.
- States. Empty, loading and permission denied: not applicable; this page is those states. Error: this is the error state. Offline: when the failure is the network, the title is "You are offline" with the `wifi-off` icon, and the page retries by itself when the connection returns. Signed out: no account menu, and the action is "Go to sign in".
