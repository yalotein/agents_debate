# 33 · Frontend spec: lineage, archive, memory, agents, members, keys, settings

Parts: [30 overview and information architecture](30-frontend-spec.md) (sections 0, 1, 6) · [31 tokens and rules](31-frontend-tokens-and-rules.md) (2 to 5) · [32 core pages](32-frontend-pages-core.md) (7.0 to 7.6) · [33 more pages](33-frontend-pages-more.md) (7.7 to 7.16) · [34 components, live updates, accessibility, parity](34-frontend-components-live-parity.md) (8 to 10) · [tokens.css](tokens.css) · [contrast_check.py](contrast_check.py)

### 7.7 Lineage: follow-ups and what changed

- Route: `/w/:ws/debates/:id/lineage`.
- Job: show how the understanding of a topic changed from one debate to its follow-up.
- Who: every workspace member; starting a follow-up needs a moderator.
- Ships in slice 5. It needs a parent link on a debate and a carried-items list in the report, neither of which is in the service yet (section 10.3, [34-frontend-components-live-parity.md](34-frontend-components-live-parity.md)).

```
+------------------------------------------------------------------------------------------------+
| [REPORT] [CLAIMS 14] [EVIDENCE 9] [TRANSCRIPT 17] [MEMORY] [LINEAGE]                           |
| LINE OF DEBATES                                              [ START A FOLLOW-UP DEBATE ]##    |
| 1  20 Nov 2026  Should Kimi K3 enter the next round?     [FINISHED]  Not enough evidence (LOW) |
|    |                                                     9 claims: 2 defended 4 untested ...   |
| 2  21 Nov 2026  THIS DEBATE - carried Q1, Q3, A2         [FINISHED]  Bounded trial (MEDIUM)    |
|    |                                                     14 claims: 6 defended 2 untested ...  |
| 3  (draft)      Follow-up on Q5                          [DRAFT]                               |
|                                                                                                |
| WHAT WAS CARRIED INTO THIS DEBATE, AND WHAT HAPPENED TO IT                                     |
| Q1  What does adapter training cost?     OPEN in debate 1   ->  ANSWERED in S6                 |
| Q3  Is the licence compatible?           OPEN in debate 1   ->  UNANSWERED                     |
| A2  K3 is cheaper to serve than baseline UNTESTED           ->  ATTACKED, then DEFENDED        |
+------------------------------------------------------------------------------------------------+
```

- 390px: each debate is a card; each carried item stacks "before" above "after".
- Components: list rows, badge, claim card (compact), button, empty state.
- Data per debate in the line: order, date, topic, status, verdict with confidence word, claim counts by status, what it carried from its parent. Per carried item: its id and text, its state at the end of the parent, its state at the end of this debate, and a link to where it was settled.
- Actions: a row opens that debate; Start a follow-up opens the dialog of section 7.6 ([32-frontend-pages-core.md](32-frontend-pages-core.md)).
- States. Empty: "This debate has no parent and no follow-up yet." with Start a follow-up for moderators. Loading: skeleton rows. Error: standard. Offline: standard; start is disabled. Permission denied: standard.

### 7.8 Archive and search

- Route: `/w/:ws/archive?q=&in=`.
- Job: find a past debate, claim, source or open question by what it said, and land on the exact row.
- Who: owner and member.
- Ships in slice 5. Until the search capability exists (10.3) this destination is not shown, and the debates list's topic search and FINISHED filter do the job.

```
+------------------------------------------------------------------------------------------------+
| ARCHIVE                                                                                        |
| [ search topics, claims, sources and open questions...                           ] [ SEARCH ]  |
| IN [DEBATES 3] [CLAIMS 11] [SOURCES 6] [QUESTIONS 2]                                           |
| DATE [any v]  SEAT [any v]  CLAIM STATUS [any v]  LINK STATUS [any v]  LANGUAGE [any v]        |
| 22 results for "LoRA"                                                     [ CLEAR FILTERS ]    |
| +--------------------------------------------------------------------------------------------+ |
| | CLAIM C2 [DEFENDED]  in "Should Kimi K3 enter the next round?"   21 Nov 2026               | |
| | Fireworks lists K3 with LoRA fine-tuning.      C [=] Agent_3     [ OPEN IN THE REPORT ]    | |
| +--------------------------------------------------------------------------------------------+ |
| | DEBATE [FINISHED] Is the codon model overfit?  Hold (MEDIUM)  20 Nov 2026  [ OPEN ]        | |
| +--------------------------------------------------------------------------------------------+ |
| 1 record could not be read and is not searchable.                              [ DETAILS ]    |
+------------------------------------------------------------------------------------------------+
```

- 390px: the search field and the "In" chips stay; filters open in a sheet; results are full-width cards.
- Components: search input, chips with counts, select, result card, badge, pagination, warning banner, empty state.
- Data per result: type; the matching text with the match marked by a 2px textPrimary underline and weight 700, not by colour; the debate it belongs to; date; author with stance; status. Debates: topic, status, verdict and confidence, date. Sources: number, title, domain, link status, citing seats. Questions: text, state, whether a follow-up settled it.
- Actions: Search (Enter or the button) updates the query string. A result opens the report at that claim, source or question. "Details" on the unreadable-records banner lists them with their request ids (owners only).
- States. Empty (no query): the 20 most recent ended debates and the line "Search to look inside claims and sources". Empty (no match): "Nothing matches 'LoRA'" with "Search all types" and "Clear filters". Loading: six skeleton cards; the query stays editable and the previous results stay until the new ones arrive. Error: standard. Offline: standard; search is disabled and the last results stay. Permission denied: standard.

### 7.9 Memory

- Routes: `/w/:ws/debates/:id/memory` (one debate) and `/w/:ws/memory` (the workspace).
- Job: show what a debate was told from the past, what it added for the future, and what is still waiting to be published.
- Who: owner and member read. Moderators of a debate publish it.
- Ships in slice 4.
- This page shows and publishes. It does not edit memory: the Memory Workbench does that, and a second editor would drift. A link opens the same workspace there.

Debate Memory tab:

```
| [REPORT] [CLAIMS 14] [EVIDENCE 9] [TRANSCRIPT 17] [MEMORY] [LINEAGE]                           |
| +-RECALLED INTO THIS DEBATE (3)---------------+ +-PUBLISHED FROM THIS DEBATE-------------------+|
| | Unverified claims from earlier debates.     | | Not in memory yet.                           ||
| | Given to A, B. Not sent to remote agents.   | | Publishing would write:                      ||
| | "Is model X ready?"           02 Oct 2026   | |   6 findings (agreed claims, verdict)        ||
| |   FOR Agent_1: vendor benchmarks did not    | |   3 open items (questions, blind spots)      ||
| |   hold on our tasks [CONCEDED]              | |   2 ruled out (conceded claims)              ||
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

- 390px: on the debate tab the two columns become a segmented control, Recalled and Published; workspace rows are cards.
- Components: card, badge, list rows, table, filter chips, search input, button, dialog (publish), empty state.
- Data, recalled: the recall state (given, nothing matched, memory unavailable, recall off); each earlier investigation with title and date; under it the recalled lines, each with speaker, stance and final status; which seats received them.
- Data, published: not yet, or who published and when, the investigation id, and the counts of findings, open items, ruled-out items and sources.
- Data, workspace row: debate, ended date, how many items it recalled, its publication.
- Actions: Publish to memory (the dialog of 7.6); open an earlier debate from a recalled line; Open the Memory Workbench (new tab, same workspace).
- States. Empty, recalled: "Nothing was recalled into this debate" plus the reason. Empty, published, before the end: "Nothing is published until the debate ends." Empty, workspace: "No ended debates yet. A finished debate can be published to memory, and later debates recall it." Memory not connected: "Memory is not connected for this workspace" with, for owners, a link to workspace settings. Loading: skeleton rows in each column. Error: an error block inside the column whose service failed, with the note "The debate and its report do not depend on memory", so a memory outage never hides a report. Offline: standard; publish is disabled. Permission denied: standard; members who are not moderators see "Only the moderators of this debate can publish it".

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
| MEMBERS   Yalotein Lab                                                  [ INVITE PEOPLE ]##    |
| [MEMBERS 8] [INVITES 2]                                                                        |
| +--------------------------------------------------------------------------------------------+ |
| | NAME              EMAIL               ROLE        SEATS IN OPEN DEBATES             ..     | |
| | [DW] Diana Wu (you) diana@example.com [OWNER v]   moderator in 4                           | |
| | [LN] Lin          lin@example.com     [MEMBER v]  debater in 1                      ..     | |
| +--------------------------------------------------------------------------------------------+ |
| INVITES                                                                                        |
| | ana@example.com   MEMBER   sent 20 Nov by Diana   expires 27 Nov       [ RESEND ] [ REVOKE ] |
+------------------------------------------------------------------------------------------------+
```

- 390px: rows become cards; the role select is in the card; the row menu becomes a full-width "Manage" button.
- Components: tabs, table, select, badge, menu, dialog, button, destructive button, toast.
- Data per member: name, email, workspace role, seats held in debates that have not ended. Per invite: email, role, invited by, sent, expires, state (pending, accepted, declined, expired).
- Actions:

| Action | Who | Result |
|---|---|---|
| Invite people | owner | A dialog (emails, one per line or comma-separated; role). It lists the result per address. An address with no account gets one, and a mailed link to set a password. |
| Change role | owner | Saves on change, with a toast that names the person. The last owner cannot be demoted, and the control says why. |
| Remove member | owner | A destructive dialog that names the person and states that their seats in open debates become empty. |
| Resend, Revoke an invite | owner | Resend sends a new link and expiry. Revoke is a destructive dialog. |
| Transfer ownership | owner | A dialog: pick a member and type the workspace name. |
| Leave the workspace | member | A destructive dialog; returns to `/w`. |

- A personal workspace shows no table: "This is your personal workspace. Create a team to add people."
- States. Empty: a team with only its owner shows the owner row and the hint "Invite the people you debate with"; the invites tab shows "No pending invites". Loading: skeleton rows. Error: standard; a failed role change reverts the select and says why. Offline: standard; every change is disabled. Permission denied: members see the list without selects, menus or the Invite button, under the line "Only owners can change members".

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
|                          | [ DECLINE ]              [ ACCEPT ]##    |                         |
|                          +------------------------------------------+##                        |
+------------------------------------------------------------------------------------------------+
```

- 390px: the card is full width; the buttons stack with Accept first.
- Components: card, badge, button.
- Data: workspace name, inviter, role offered, expiry.
- Actions: Accept adds the membership and opens the workspace. Decline asks once and shows "Invite declined". Signed out, the one button reads "Sign in to accept".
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
| Rotate | A new key is shown once; the old one stops working at once. |
| Copy | The button reads "Copied" for 2 seconds. Where the browser refuses, the text is selected and the button reads "Select and copy by hand". |
| Connect tabs | Each tab is three or four numbered commands with Copy. The MCP tab gives the server entry for a client configuration and the tool list. The HTTP tab gives the base URL, the authorization header, one `curl` that lists debates and one that follows a debate's event stream. The connected-agent tab points to the Agents page, because a seat uses a seat token, not an access key. Snippets contain the real workspace id and the placeholder `<key>`, never a real key. |

- States. Empty: "No access keys yet" with the primary button; the Connect section is shown anyway. Loading: skeleton rows. Error: standard. Offline: standard; the connection help stays readable and copyable. Permission denied: not applicable.

### 7.14 Settings

- Routes: `/account/settings` and `/w/:ws/settings`.
- Job: set how the product looks and speaks for you, see where you are signed in, and see a workspace's state.
- Who: any signed-in person for the account page. Owners act on the workspace page; members read it.
- Ships in slice 1; the sessions list in slice 5.

```
+------------------------------------------------------------------------------------------------+
| SETTINGS   [ACCOUNT] [WORKSPACE: Yalotein Lab]                                                 |
| +--------------------------------------------------------------------------------------------+ |
| | PROFILE              Diana Wu    diana@example.com                                         | |
| | INTERFACE LANGUAGE   (o) English  ( ) 中文         Debate language is set per debate.      | |
| | THEME                ( ) Light  ( ) Dark  (o) System                                       | |
| | ROOM                 [x] Follow the newest speech when I open a room                       | |
| |                      [x] Keyboard shortcuts in the room                                    | |
| |                      Speech text size (o) 16  ( ) 18  ( ) 20                               | |
| | PASSWORD             [ CHANGE PASSWORD ]                                                   | |
| | SESSIONS             This browser - Chrome on macOS - now                                  | |
| |                      Safari on iPhone - 2 days ago                           [ SIGN OUT ]  | |
| |                                                    [ SIGN OUT EVERYWHERE ELSE ]            | |
| +--------------------------------------------------------------------------------------------+ |
+------------------------------------------------------------------------------------------------+

Workspace tab
| WORKSPACE     Yalotein Lab   TEAM   You are an OWNER   8 members                               |
| SERVER        [ok] Runner online, seen 10 s ago: Claude Code CLI                               |
|               [ok] Memory connected     [ok] Remote agents: A2A 1.0                            |
| DANGER ZONE   [ TRANSFER OWNERSHIP ]   [ DELETE THE WORKSPACE ]                                |
```

- 390px: tabs become a select; each group is a full-width card with the label above the control.
- Components: tabs, radio group, checkbox, table, button, destructive button, dialog, checklist.
- Data: account: name, email, language, theme, room preferences, sessions (device and browser, last active, "this browser"). Workspace: name, kind, your role, member count, the server's own check (runners and the products they offer, memory, remote-agent protocol).
- Behaviour: language, theme and room preferences are stored in this browser and apply the moment they are chosen. There is no Save button anywhere on the page.
- Actions: Change password (a dialog: current, new, confirm). Sign out one session; Sign out everywhere else (confirmation). Transfer ownership and Delete the workspace (owners; the workspace name must be typed; delete is blocked while a debate is live).
- States. Empty: with no other session, "No other sessions". Loading: skeleton rows; language and theme render from the browser at once. Error: standard, per group. Offline: standard; language and theme still change; everything else is disabled. Permission denied: members see the workspace tab without the danger zone, under "Only owners can change this workspace".

### 7.15 Integrations: Feishu

- Route: `/w/:ws/integrations/feishu`.
- Job: show whether debates can be followed and steered from a Feishu group, and what is missing if not.
- Who: owners; members read the status.
- Ships in slice 5, with the Feishu bridge.

```
+------------------------------------------------------------------------------------------------+
| INTEGRATIONS / FEISHU                                   [NOT READY]         [ CHECK AGAIN ]    |
| A Feishu group can follow a debate and send messages to it. Optional.                          |
| CHECKS                                                                                         |
| [ok] 2 bots configured (at least 2 are needed)                                                 |
| [  ] Group chat id is not set                                                                  |
| [ok] Verification tokens are set for 2 bots                                                    |
| [  ] Operator ids are not set: the bridge refuses commands until they are                      |
| SET-UP STEPS   1 Create the apps  2 Enable the bot  3 Permissions  4 Events  5 Server variables |
| [ SHOW THE SERVER VARIABLES ]   (names and meaning only; values are never displayed)           |
|                                                             [ OPEN THE ILLUSTRATED GUIDE ]     |
+------------------------------------------------------------------------------------------------+
```

- 390px: checks and steps stack; the variables table becomes a definition list.
- Components: status badge, checklist, static numbered stepper, drawer (variable names and what each is for), button, link.
- Data: overall readiness; per check, presence only (bot count against the minimum, chat id set or not, verification tokens set or not, operator ids (`DEBATE_OPERATOR_OPEN_IDS`) set or not). No secret value, chat id or app id is ever shown.
- An integration that is simply not set up is NOT READY in a neutral outlined badge with unticked boxes. It is not an error and uses no error colour.
- Actions: Check again re-reads the server's status. Show the server variables opens the reference drawer. Nothing on this page edits a secret; they are set on the server. Reason: the same rule as for model keys, and the page stays safe to show on a shared screen.
- States. Empty: nothing configured shows every check unticked and the steps expanded. Loading: skeleton checks. Error: standard, when the status cannot be read. Offline: standard; the last status with its time. Permission denied: members see the status and the checks without the variables drawer.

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
