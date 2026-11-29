# 32 · Frontend spec: pages from sign-in to the result

Parts: [30 overview and information architecture](30-frontend-spec.md) (sections 0, 1, 6) · [31 tokens and rules](31-frontend-tokens-and-rules.md) (2 to 5) · [32 core pages](32-frontend-pages-core.md) (7.0 to 7.6) · [33 more pages](33-frontend-pages-more.md) (7.7 to 7.16) · [34 components, live updates, accessibility, parity](34-frontend-components-live-parity.md) (8 to 10) · [tokens.css](tokens.css) · [contrast_check.py](contrast_check.py)

## 7. Page specs

Wireframe legend: `[#]` SUPPORT tile, `[/]` OPPOSE tile, `[=]` NEUTRAL tile, `##` hard shadow, `[ LABEL ]` button, `[LABEL]` badge or chip, `[value v]` select, `(o)` radio, `[x]` checkbox. The example debate has three seats: A Agent_1 (SUPPORT, local), B Dr. Lin (OPPOSE, human), C Agent_3 (NEUTRAL, remote), five rounds, and follows protocol v2 (35 A4): blind openings in round 1, cross-examination in round 2, rebuttal in rounds 3 and 4, closing in round 5, then the judge. The first speaker moves one seat each round.

### 7.0 Shared rules for states

Every page has one `h1` title and, under it, one sentence that says what the page is for (DUI-14); the browser tab reads "<title> - <workspace> - Agents Debate". The keys are `page.<name>.title` and `page.<name>.purpose`. A control or field whose capability or request field does not exist yet is not drawn: a page never offers what the service cannot do (35 B).

Every page lists its own five states. Where a page says "standard", it means this:

- **Loading**: the page frame and headings render at once. Data areas show static skeleton blocks (bgTertiary, square, no shimmer) with `aria-busy="true"`. After 10 seconds the area adds "Still loading" and a Retry button. There is no full-page spinner.
- **Empty**: the empty-state component: a 24px icon, a title, one sentence, at most one primary button and one link. No illustrations.
- **Error**: an error block (section 2.4, [31-frontend-tokens-and-rules.md](31-frontend-tokens-and-rules.md)) at the top of the area that failed, with the sentence for the server code, the request id in mono with Copy, and Retry. The rest of the page stays usable.
- **Offline**: a warning banner under the app bar, "Offline. Showing what was loaded at 15:02." Loaded data stays readable. Every control that writes is disabled with the reason "You are offline". Unsaved form input is kept in the browser and restored.
- **Permission denied**: the page frame stays and the content is replaced by a block with the `lock` icon, "You do not have access to this", the role needed, the names of the workspace owners, and a button back to the debates. A person who is not a member of the workspace gets the not-found page instead (section 7.16, [33-frontend-pages-more.md](33-frontend-pages-more.md)), so the page does not confirm that a private debate exists.
- **Signed out** on any private route: redirect to `/signin?next=<path>` and return there after sign-in.

### 7.1 Account entry

- Routes: `/signin`, `/signin/code`, `/reset-password`, and the mailed-link landings `/workbench#/auth/invite`, `/auth/reset`, `/auth/magic` on the shared origin (README ruling B4).
- Job: get a person into their last workspace, or into the debate they were sent a link to, in one step.
- Who: signed out. A signed-in person is redirected to `next` or `/`.
- Ships in slice 1.

```
+------------------------------------------------------------------------------------------------+
|                                                                           EN|中   [theme]     |
|                                                                                                |
|                                    AGENTS DEBATE            (display, accent)                  |
|                                    YALOTEIN                 (label, textMuted)                 |
|                                                                                                |
|                          +------------------------------------------+                         |
|                          | Sign in                                  |                         |
|                          | EMAIL                                    |                         |
|                          | [ you@example.com                      ] |                         |
|                          | PASSWORD                                 |                         |
|                          | [                                  (eye)] |                         |
|                          | [              SIGN IN                  ]## |  primary, 4px shadow  |
|                          +------------------------------------------+##                        |
|                             Email me a code instead      Forgot password?                     |
|                          No account? Ask a workspace owner to invite you.                     |
+------------------------------------------------------------------------------------------------+
```

- 390px: the card is full width with 16px margins; the two links stack.
- Components: card, input, button (primary), link, error block, language and theme switch.
- Data shown: nothing about any workspace or debate before sign-in.
- Actions:

| Action | Result |
|---|---|
| Sign in | Creates the session, then goes to `next` if it is inside the app, else the last workspace. Wrong credentials: one error block above the fields, "Email or password is not correct"; the email stays filled and focus moves to the block. |
| Email me a code instead | The password field is replaced by "Send code". Then `/signin/code` shows a six-box code input with paste support and "Send again" after 60 seconds. The link in the same email opens `/auth/magic` and signs in. |
| Forgot password | `/reset-password`: one email field; it always answers "If that address has an account, a reset link is on its way." The mailed link opens `/auth/reset` with a new-password form. |
| Invited by email | The mailed link opens `/workbench#/auth/invite`: set a password (rules listed under the field), then the accept page (7.12). |
| Show password | The eye button toggles the field type and its `aria-pressed`. |

- There is no sign-up page: the platform has no sign-up route, and an invite by email creates the account ("Decisions the owner should confirm", item 2, in [30-frontend-spec.md](30-frontend-spec.md)).
- States. Empty: the form is the empty state. Loading: the submit button reads "Signing in" and is disabled; fields stay readable. Error: field errors under the field; too many attempts shows the wait time; an expired or used code or link says so and offers "Send a new one". Offline: standard banner, submit disabled. Permission denied: not applicable.

### 7.2 Workspace switcher

- Route: `/w`. Also the select in the app bar.
- Job: choose which team's debates you are looking at and see where something is live.
- Who: any signed-in person.
- Ships in slice 1.

```
+------------------------------------------------------------------------------------------------+
| AGENTS DEBATE                                                    EN|中  [theme]  [DW]          |
+------------------------------------------------------------------------------------------------+
| WORKSPACES                                                              [ CREATE A TEAM ]      |
| +---------------------------+  +---------------------------+  +---------------------------+   |
| | Personal                  |  | Yalotein Lab              |  | Antibody Group            |   |
| | PERSONAL - OWNER          |  | TEAM - MEMBER - 8 people  |  | TEAM - OWNER - 3 people   |   |
| | 4 debates                 |  | 27 debates  [LIVE 2]      |  | 6 debates                 |   |
| | Last: 21 Nov 2026         |  | Last: 3 min ago           |  | Last: 02 Nov 2026         |   |
| | [ OPEN ]                  |  | [ OPEN ]                  |  | [ OPEN ]                  |   |
| +---------------------------+  +---------------------------+  +---------------------------+   |
+------------------------------------------------------------------------------------------------+
```

- 390px: cards stack in one column; "Create a team" becomes a full-width button under the title; the app-bar switcher opens a bottom sheet.
- Components: card, badge (role, LIVE), button, dialog (create a team: one name field, 480 wide), toast.
- Data per workspace: name, kind (personal or team), your role, member count, debate count, live count, last activity. An invite arrives as a mailed link and opens 7.12; the list of invites sent to you and Decline wait for Wave 10 (35 B4).
- Actions: Open goes to `/w/:ws` and stores it as the last workspace for this browser. A switcher item does the same and stays on the equivalent page when one exists. Create a team opens the dialog and, on success, the new workspace's Members page.
- States. Empty: cannot be empty, because a personal workspace always exists; with no team a hint card says "Create a team to debate with other people". Loading: three skeleton cards. Error: standard. Offline: standard; the last loaded list is shown; create is disabled. Permission denied: not applicable.

### 7.3 Workspace home: debates

- Route: `/w/:ws`.
- Job: show what is live now so you can walk into it, find a debate by its outcome, and start a new one.
- Who: owner and member.
- Ships in slice 1. The Outcome column fills in Wave 7, when `debates.list` returns `outcome` (35 B6).

```
+------------------------------------------------------------------------------------------------+
| app bar                                                                                        |
+------------------------------------------------------------------------------------------------+
| LIVE NOW (2)                                                                                   |
| +--------------------------------------------+ +--------------------------------------------+ |
| | [LIVE] ROUND 3/5 - REBUTTAL      00:41:07  | | [PAUSED] ROUND 1/3 - OPENING     00:07:12  | |
| | Should Kimi K3 enter the next round?       | | 抗体亲和力数据是否足以支持二期?             | |
| | TURN: [#] SUPPORT Agent_1    14 here       | | Paused by Lin 2 min ago    3 here          | |
| | [ ENTER THE ROOM ]##                       | | [ ENTER THE ROOM ]##                       | |
| +--------------------------------------------+ +--------------------------------------------+ |
|                                                                                                |
| DEBATES      [ What should the debate decide?                  ]     [ NEW DEBATE ]##          |
| [ALL] [LIVE] [PAUSED] [DRAFT] [FINISHED] [STOPPED] [FAILED]   [search the topic...] [MINE v]  |
| +--------------------------------------------------------------------------------------------+ |
| | STATUS      TOPIC                           SEATS         ROUND  UPDATED      OUTCOME      | |
| | [LIVE]      Should Kimi K3 enter the ne...  1 LOCAL 1 REMOTE 1 HUMAN  2/5  3 min ago  -    | |
| | [FINISHED]  Is the codon model overfit?     3 LOCAL       5/5    20 Nov 2026               | |
| |             Run a bounded trial (MEDIUM) - 2 agreed, 4 defended, 2 open, 1 unanswered      | |
| | [DRAFT]     (no topic yet)                  -             -      19 Nov 2026  -            | |
| | [FAILED]    Pricing model for v2            3 LOCAL       2/5    18 Nov 2026  Partial      | |
| +--------------------------------------------------------------------------------------------+ |
| Rows 1-25                                                               [ PREVIOUS ] [ NEXT ]  |
+------------------------------------------------------------------------------------------------+
```

- 390px: live cards stack; the table becomes a list of cards (status badge, topic, one outcome line); filters become a horizontally scrolling chip row; the question box and "New debate" sit above the live cards, and "New debate" stays as a fixed button above the bottom tab bar.
- Components: live card, filter chips, search input, select, table, badge, button, pagination, empty state.
- Data per debate: status; topic and short title; debate language; seats by kind; round done of maximum; updated time; your role; creator; whether it is a follow-up. Finished debates add an outcome line (Wave 7, `outcome`): the judge's recommendation in one line with the confidence word, claim counts by status with their icons, and the open-question count. Live cards add: stage, elapsed time, who has the turn with stance, people here, who paused it.
- Actions:

| Action | Result |
|---|---|
| Enter the room, or a row click | Opens `/w/:ws/debates/:id`, which resolves to setup, room or report. |
| New debate | Opens `/w/:ws/debates/new`, step 1, with the question already filled when one was typed in the box (DUI-11). It is the one primary action of the page. |
| Filter chips, search, Mine or All | Update the list and the query string, so a filtered list can be shared. One status chip at a time (`status`); search sends `q`, which matches text inside the topic in any case (35 B6). |
| Previous, Next | Page by `cursor`, 25 rows a page. The service returns no total, so the pager names the rows shown and Next is disabled when `next_cursor` is empty; Previous goes back through the cursors this page has seen. |
| Row menu: Duplicate as a draft | Wave 8 (`from_debate_id`, 35 B7): a new draft with the same topic, brief, roster and protocol. |
| Row menu: Delete (the host) | A destructive dialog that names the topic. Drafts and ended debates only. |

- Live behaviour: the live cards, the status column and the app bar's LIVE counter refresh every 15 seconds while the page is visible, and on window focus. (Shortcut: this is polling; move to a workspace event stream if polling becomes a cost.)
- Nothing live: the LIVE NOW band is one line, "No debate running", with the question box and New debate beside it, not empty cards or zero counters (DUI-14).
- States. Empty (no debates): the title "No debates yet", the sentence "A debate puts agents and people in one room to test a question from opposing sides, and ends in a vetted report.", the primary button "New debate", and the link "Connect an agent first". Empty (filter matches nothing): "No debates match these filters" and "Clear filters". Loading: two skeleton live cards and eight skeleton rows. Error: standard. Offline: standard; live cards show "Last known" beside the time; New debate, Duplicate and Delete are disabled. Permission denied: standard, for a person removed from the workspace.

### 7.4 New debate: guided flow, and the lobby

- Routes: `/w/:ws/debates/new` and `/w/:ws/debates/:id/setup/:step` with step `topic`, `roster`, `protocol`, `review`.
- Job: turn a question into a debate that is ready to run, in four guided steps with the question first. Per-seat rules sit behind one "Advanced" panel in the seat drawer; there is no engine settings page, because the product has no model key field (35 A7). The review step is also the lobby where people gather before the start.
- Who: owner and member create. The debate's host edits. Every other member sees the review step read-only.
- Ships in slice 1. Start, seat assignment and who is here in the lobby need Wave 5 and arrive with slice 2.
- The draft is saved on the server from the first "Next", so the flow can be resumed on another device, a colleague can read it, and `agents-debate debates create` produces the same object.
- The request today carries topic (2,000), title (200), brief (20,000), language, seats (name, stance, kind, role, model, agent) and `config` (rounds, web_search, interventions, limits). Per-seat rules and web research, early stop and the memory switches are drawn when their request fields exist (7.0).

Frame shared by all four steps:

```
+------------------------------------------------------------------------------------------------+
| app bar                                                                                        |
+------------------------------------------------------------------------------------------------+
| NEW DEBATE                                              Saved 15:02      [ SAVE AND CLOSE ]    |
| [1 QUESTION]====[2 ROSTER]----[3 PROTOCOL]----[4 REVIEW]                                       |
| +-------------------------------------------------------------+ +----------------------------+ |
| | step content (max 720 wide)                                 | | SUMMARY SO FAR             | |
| |                                                             | | Topic: Should Kimi K3...   | |
| |                                                             | | Language: English          | |
| |                                                             | | Seats: 3 of 8, and a judge | |
| |                                                             | | Rounds: 5 - up to 15       | |
| |                                                             | |   speeches, 15-75 min      | |
| +-------------------------------------------------------------+ +----------------------------+ |
| [ BACK ]                                                                    [ NEXT: ROSTER ]## |
+------------------------------------------------------------------------------------------------+
```

- 390px: the stepper shows "Step 2 of 4: Roster" with a progress bar; the summary collapses into a "Summary" bar above Back and Next, which are a sticky bottom bar.
- Stepper rules: completed steps are clickable; any step may be visited; a step with a problem shows `triangle-alert` in its label; the review step lists what is missing.
- Autosave: each field saves on blur; "Saved 15:02" confirms it. Leaving never loses input.
- Components: stepper, input, textarea, select, segmented control, seat row, drawer (seat editor, 480 wide; full screen at 390px), checkbox, number input, button, warning banner, error block.

Step 1, The question and the brief:

```
| THE QUESTION                                                         0/2000 |
| [ State the question in one sentence.                                     ] |
| SHORT TITLE (optional, shown in lists)                                0/200 |
| [                                                                         ] |
| DECISION BRIEF (every participant sees this)                       0/20000  |
| [ Purpose of this discussion: ...                                         ] |
| [ Known context or materials: ...                                         ] |
| [ Scope or limits: ...   What I want answered: ...                        ] |
| [ INSERT THE TEMPLATE ]  [ SHOW AN EXAMPLE BRIEF ]                          |
| DEBATE LANGUAGE   [Auto: English v]   Auto, English, 中文                    |
| PRIVACY  The topic, brief and speeches are sent to each seated agent and    |
|          stored in this workspace. With web research on, agents send        |
|          search queries to the search service.                              |
```

- Fields: the question, stored as `topic` (required, one sentence, counter; helper "A specific question makes evidence easier to compare"); short title; decision brief (optional; the template lines are a placeholder and "Insert the template" writes them in); debate language, a select with Auto first, then English and 中文 (35 A6). Auto names the language the server will settle from the topic ("Auto: 中文" once the question holds a Han character). The privacy note is always visible.
- Actions: Show an example brief opens a drawer with the worked example; "Use this example" copies it in. Next validates the topic and creates the draft.

Step 2, Roster:

```
| DEBATERS (3 of 8)                                                               |
| +-----------------------------------------------------------------------------+ |
| | A [#] SUPPORT  Agent_1   LOCAL   Claude Code - default model   [READY]  [..] | |
| | B [/] OPPOSE   Dr. Lin   HUMAN   lin@example.com               [SEATED] [..] | |
| | C [=] NEUTRAL  Agent_3   REMOTE  lab-b reviewer (endpoint)     [READY]  [..] | |
| +-----------------------------------------------------------------------------+ |
| [ + LOCAL AGENT ]  [ + REMOTE AGENT ]  [ + HUMAN SEAT ]                         |
| [ USE THE DEFAULT THREE: SUPPORT, OPPOSE, NEUTRAL ]                             |
| JUDGE        [Claude Code CLI v]  Writes the synthesis. Web research is off.    |
| HOST         Diana Wu (creator) and the owners of this workspace.               |
| OBSERVERS    Every member of this workspace may watch.                          |
```

- A seat is edited in a drawer: display name (required, unique in the debate, 80 characters); stance (a segmented control of the three tiles with their labels); role description ("Describe what to examine, not what to conclude"); a closed "Advanced" panel with the fixed rules for this seat (agents only; shows the default text; "Reset to default") and web research on or off (agents only); and the part that depends on the kind:
  - Local agent: the CLI products the server's runners offer, each with its readiness. Claude Code has a model choice (default, sonnet, opus, haiku). A product the server has not enabled is listed disabled with the line "Not enabled on this server".
  - Remote agent: a select of the agents registered in 7.10 with their health, or "Register a new one", which opens the 7.10 dialog and returns.
  - Human: pick a workspace member, or leave the seat open ("Any member may take this seat"). To seat a person who has no account, invite them on the Members page first; the drawer links there.
- Rules checked live: 2 to 8 debaters; unique names; a warning (not an error) when every seat has the same stance, "All seats are on one side. An adversarial debate needs at least two sides."; a warning when every agent seat is the same product and model, "All agents are the same model. They may share blind spots."
- Seat badges: READY, NOT READY (with the reason), SEATED, OPEN SEAT, CARD CHANGED (a remote agent whose card differs from the one registered). "Check all" re-runs the checks.
- Judge: a select of the local CLI products, or "No judge". With no judge a warning says "The report will have every computed section and no written synthesis."

Step 3, Protocol and limits:

```
| STAGES                Opening (blind) > Cross-examination > Rebuttal > Closing > Judge |
| MAX ROUNDS            [ - ] 5 [ + ]     3 to 20                                       |
| SPEECH LIMITS         local agent 180 s - connected or remote agent 300 s - human 900 s |
| SPEAKERS              The first speaker moves one seat each round.                    |
| STOP EARLY            [x] End when no claim is open or under attack for two rounds    |
| WEB RESEARCH          [x] On for agent seats (a seat can turn it off)                 |
| MESSAGES TO THE ROOM  (o) The host only  ( ) Every member                             |
| MEMORY                [x] Recall findings from earlier debates                        |
|                       [ ] Also give recalled memory to remote agents                  |
| TIME LIMIT            The debate ends after 120 minutes.                              |
```

- Every field has a one-line helper under it. Stages are read-only: they follow from the round count (3 rounds: opening, rebuttal, closing; 4 to 20: opening, cross-examination, rebuttal in the middle rounds, closing), then the judge (35 A3). There is no speaker-order control: the first speaker rotates (35 A5). Speech limits are read-only (35 A9). The limits shown (seats, rounds, seconds, minutes) come from the API schema the client types are generated from, not from numbers typed into components.
- Messages to the room sets `config.interventions`: `hosts` (preselected) or `all`.
- Web research helper: "A found link does not mean the source supports the claim."
- Memory is shown only when the workspace has memory; otherwise one line says "Memory is not connected for this workspace." There is no preview before the start (35 B9): once the debate runs, the room shows what was recalled (`memory.recalled`), under the heading "Unverified claims from earlier debates".
- The estimate in the summary panel updates as values change: "Up to 15 speeches (3 seats by 5 rounds). A local agent speech takes up to 3 minutes, a remote one up to 5."

Step 4, Review and start (the lobby):

```
| TOPIC      Should Kimi K3 enter the next evaluation round?              [ EDIT ] |
| BRIEF      Purpose: decide whether K3 joins the candidate list...       [ EDIT ] |
| ROSTER     A [#] Agent_1 LOCAL READY     C [=] Agent_3 REMOTE READY              |
|            B [/] Dr. Lin HUMAN SEATED, not here yet                     [ EDIT ] |
|            JUDGE Claude Code CLI                                                 |
| PROTOCOL   5 rounds, 4 stages - 180 s a local speech - order rotates    [ EDIT ] |
| MEMORY     Recall on. What was recalled shows in the room.                       |
| CHECKS     [ok] Topic  [ok] 3 seats  [ok] Agents answer  [!] Dr. Lin is not here |
| HERE NOW   Diana Wu (host), Chen, Ana                                            |
| [ COPY THE LINK ]                                          [ START THE DEBATE ]## |
```

- Blocking checks: topic present; 2 to 8 debaters; unique names; every local product available on a runner; every remote agent answered its last check and its card is unchanged. Warnings that do not block: a seated person is not here; an open human seat is still empty (it is skipped until someone takes it); no judge; web research off. Warnings are listed again in the start dialog.
- Actions:

| Action | Who | Result |
|---|---|---|
| Next, Back, stepper click | the host | Saves and moves; the URL step changes. |
| Add, edit or remove a seat; Check all | the host | The seat drawer opens or the seat goes; checks re-run. |
| Take this seat (on an open human seat) | any member | The member is assigned and becomes a debater. "Leave the seat" releases it. |
| Copy the link | all | Copies the debate URL; the toast says who can open it ("Anyone in Yalotein Lab"). |
| Start the debate | the host | Enabled when no blocking check fails. The debate is queued and everyone on this page moves to the room. If two debates are already running in the workspace it waits its turn and the room says so. Dated 2026-11-28: the room did not say so: since migration `0009_claim_running_cap.sql` a queued debate also waits while its workspace's two places are held, and the room showed one line for every queued debate, `Waiting for a runner to start the debate.` (`web/src/pages/room/TurnStrip.vue`), because the API did not say why a queued debate waits (NEW-697, I-088). Dated 2026-11-29: the room says so now (wave L row L.3). The debate's output names why it waits, `waiting_for`: `workspace_running_cap` behind the workspace's two places, `runner` with a place free, null for a debate that is not queued, on HTTP, the CLI and MCP alike; the strip shows `Waiting its turn: two debates are already running in this workspace.` for the cap and keeps `Waiting for a runner to start the debate.` for a missing runner, in both languages. The reason is read from the workspace's other debates, which write no event of this one, so the strip has the room read the debate again every 15 seconds while the debate is queued (design 34 section 9.2) |
| Save and close | the host | Returns to the debates list; the draft stays. |
| Delete the draft | the host | Destructive dialog; the draft is removed. |

- States. Empty: step 1 with empty fields; the roster with no seats shows "No seats yet" with "Use the default three" as the primary action. Loading: a skeleton for the step content; the stepper renders at once. Error: a save failure shows "Error: not saved" beside the "Saved" stamp with "Try again" and keeps the typed text; a refused start shows the server's reason at the top of the review step (for example "Error: this workspace already has 10 debates waiting"). Offline: standard banner; fields stay editable and are held locally with "Saved on this device"; Next and Start are disabled; on reconnect the held edits are saved. Permission denied: a member who is not the host sees the review step read-only under the line "Waiting for the host to start. Only Diana Wu and the workspace owners can change the setup."

### 7.5 Debate room (the core page)

- Routes: `/w/:ws/debates/:id/room`, and `/w/:ws/debates/:id` while the debate is starting, live or paused.
- Job: let many people in different places watch one debate, see who has the turn and what is under attack, and step in according to their role.
- Who: every workspace member. Controls depend on the role (section 6.4, [30-frontend-spec.md](30-frontend-spec.md)).
- Ships in slice 2. The Claims and Questions tabs arrive in slice 3 and the Memory tab in slice 4.

Desktop, 1280 and wider:

```
+----------------------------------------------------------------------------------------------------------+
| [<] Should Kimi K3 enter the next evaluation round?                DEBATE: EN      [ SHARE ]  [ ... ]     |
| [LIVE]  OPENING > CROSS-EXAM > [REBUTTAL] > CLOSING > JUDGE  ROUND 3/5  00:41:07   CONNECTED   14 HERE    |
|                                                                 [ PAUSE ]  [ STOP ]   (the host only)     |
+----------------------------------------------------------------------------------------------------------+
| TURN  A [#] SUPPORT Agent_1 LOCAL Claude Code  WRITING 01:12 / 03:00 [#########.....]  NEXT: B Lin, C Ag_3  |
+----------------------------------------------------------+-----------------------------------------------+
| STREAM                                  [ALL SEATS v]    | [CLAIMS 9] [EVIDENCE 7] [QUESTIONS 3] [PEOPLE 14] [MEMORY 3]
| -- ROUND 1 - OPENING --------------------------------    | [ALL] [OPEN 2] [CONTESTED 5] [AGREED 1] [CONCEDED 1] [UNANSWERED 0]
| |#| A [#] SUPPORT  Agent_1  LOCAL   00:02:06   S1  [link]| +-------------------------------------------+ |
| |#| Yes. K3 deserves a place in the next round. The      | | A1  A [#] Agent_1  [CONTESTED: DEFENDED]  | |
| |#| strongest evidence is its fit with software work     | | K3 fits software work: 77.8 on            | |
| |#| (A1) [1] ...                                         | | ProgramBench.                             | |
| |#| CLAIMS A1 A2    SOURCES [1 RESPONDED] [2 NOT CHECKED]| | 2 replies   1 source   made in R1         | |
| |#| SEARCH 3 sources returned                            | |  > B [/] Dr. Lin REBUTS, R2               | |
|                                                          | |    The score measures harness plus model. | |
|     B [/] OPPOSE  Dr. Lin  HUMAN   00:04:40   S2      |/|| |  > A [#] Agent_1 CLARIFIES, R2            | |
|     I would hold K3 out until we know why this        |/|| |    The harness was the public default.    | |
|     checkpoint deserves scarce evaluation time. (B1)  |/|| | [ ASK ABOUT THIS ]  [ SHOW IN STREAM ]    | |
|     CLAIMS B1    SOURCES none    (blind: no replies)  |/|| +-------------------------------------------+ |
|                                                          | +...........................................+ |
| -- ROUND 2 - CROSS-EXAMINATION: 3 speeches ---------     | : A2  A [#] Agent_1            [OPEN]       : |
| == HOST Diana Wu - QUESTION TO B Dr. Lin - 00:31:10      | : K3 is cheaper to serve than baseline.     : |
|    What would change your mind on cost?    [DELIVERED]   | : Nobody has replied to this claim.         : |
| -- ROUND 3 - REBUTTAL -------------------------------    | +...........................................+ |
| +======================================================+ | +- - - - - - - - - - - - - - - - - - - - - -+ |
| |#| A [#] SUPPORT Agent_1 LOCAL  WRITING 01:12 / 03:00 | | | B1  B [/] Dr. Lin   [CONTESTED: ATTACKED] | |
| |#| Must answer: Q1 (asked by seat B).               _ | | | Hold K3 until the screen is done.         | |
| +======================================================+ | | Rebutted by C in R3, not answered yet     | |
|                                 [ JUMP TO LIVE - 2 NEW ] | +- - - - - - - - - - - - - - - - - - - - - -+ |
+----------------------------------------------------------+-----------------------------------------------+
| YOU ARE THE HOST     [COMMENT v] to [EVERYONE v]   [ type a message to the room...          0/2000 ]      |
|                      Delivered to the next speaker. It does not interrupt a speech.           [ SEND ]##  |
+----------------------------------------------------------------------------------------------------------+
```

Layout rules:

- Three fixed bands (room bar, turn strip, composer) and one scrolling band split in two: the stream (flexible, at least 560) and the side panel (480). Built 2026-11-25 for I-046: where the window leaves the bands enough height (from 1024px wide and 640px high, or from 768px wide and 800px high) the room is a column as high as the viewport under the app bar, and the band between those three is the one that scrolls, the window never; the side panel stays at the band's top and is never taller than the band, so its list scrolls under its tabs and the tabs are on screen at the live end. Below that the page scrolls, with the turn strip and the composer pinned, as before.
- 768 to 1279: the side panel becomes a drawer opened by its tab buttons, which sit at the right end of the turn strip.
- 390px: one column, and one part of the room at a time. Below 1024px a two-way switch under the turn strip changes between STREAM and LEDGER, and the ledger panel has its own tabs (Claims, Evidence, Questions, People, Memory). The room bar is two rows (back, topic, overflow menu; then status badge, round, elapsed time, connection icon and the here count). The turn strip stays pinned, with a late joiner's catch-up card under it. The tabs carry their totals; the stream's "Jump to live (n new)" is the room's one unseen count. The composer is the full form, drawn with the stream only, so a ledger tab has the screen to itself; the room shows no bottom tab bar. At 640px and narrower the overflow menu also carries Copy link and the host's Pause or Resume and Stop, each with its confirmation. (Revised 2026-11-24 for rulings F79 to F81: the four-segment control, the unseen count on a segment and the composer that opens a sheet are out.)

Room bar, field by field:

| Field | Content | Behaviour |
|---|---|---|
| Back | `[<]` | Returns to the workspace home. |
| Topic | One line, truncated, full text in a tooltip | A click opens a drawer with the topic, brief, protocol and roster as configured. |
| Debate language | Chip, "DEBATE: EN" | Read-only. |
| Status badge | STARTING, LIVE, PAUSED, with icon | PAUSED adds "by Lin". |
| Stage rail | The enabled stages in order, then JUDGE; the current one boxed | Done stages are textSecondary with `square-check`; later ones textMuted. |
| Round | "ROUND 2/5" | |
| Elapsed | `hh:mm:ss`, tabular | Counts while live; frozen and labelled PAUSED when paused. |
| Connection | CONNECTED, RECONNECTING, OFFLINE, with icon | Section 9.6 ([34-frontend-components-live-parity.md](34-frontend-components-live-parity.md)). A click opens connection details and "Reconnect now". |
| Here | "14 HERE" | A click opens the People tab. |
| Controls | Pause or Resume, and Stop | The host only. Others see no controls and no gap. |
| Share | Copies the debate URL | The toast says who can open it. |
| Overflow | The People, Questions and Memory panels, Export so far, Text size; at 640px and narrower also Copy link and the host's Pause or Resume and Stop. "Keyboard shortcuts" was listed here until 2026-11-24 and is out (F79) | |

Turn strip, field by field: seat letter, stance tile and label; display name; kind and product ("LOCAL Claude Code", "REMOTE lab-b reviewer", "HUMAN"); phase; time used of the limit (local agent 180 s, connected or remote agent 300 s, human 900 s; 35 A9), with a bar that fills left to right and, in the last 30 seconds, adds `triangle-alert` and the word "ENDING"; the next two speakers (35 A8).

Phases, because a speech takes one to five minutes and arrives whole: OFFERED (the seat has been given the turn and has not picked it up; for a human, "Waiting for Dr. Lin" / 等待 Dr. Lin), SEARCHING, WRITING, then the speech appears. Between turns the strip reads "Between turns." (回合之间。) and, under "Next" (接下来), the next two speakers by letter and name, "A Dr. Lin, B Agent_3". When paused: "Paused by Lin." (Lin 暂停了辩论。) and "Dr. Lin speaks next." (接下来由 Dr. Lin 发言。). While starting, why the debate waits (I-088): "Waiting for a runner to start the debate." (等待运行器启动辩论。), or, when the workspace's two running places are held, "Waiting its turn: two debates are already running in this workspace." (等待轮到：本空间已有两场辩论正在运行。). During the judge stage: "Claude Code is writing the synthesis." (Claude Code 正在撰写综合结论。). Dated 2026-11-29 (wave M row M.5; I-096, NEW-717; ruling F107): every quoted line of this paragraph is now the built one, the English of `web/src/locales/en.room.json` and the Chinese of `zh.room.json` (`room.waiting_for`, `room.between_turns`, `room.next`, `room.paused_by`, `room.speaks_next`, `room.waiting_runner`, `room.waiting_cap`, `room.judging`), as `web/src/pages/room/TurnStrip.vue` shows them. The sample copy the line kept read "NEXT: Dr. Lin, then Agent_3", "PAUSED by Lin at 00:41:07. Dr. Lin speaks next.", "Waiting for a runner. 2 debates are running in this workspace." and "JUDGE Claude Code is writing the synthesis": the waiting line did not say which of two reasons a debate waits (the two built lines are wave L row L.3's), and the other three differed from the built lines in their words, the paused one naming a time the strip does not show.

Stream, element by element:

- **Round divider**: "ROUND 2 - REBUTTAL", sticky at the top of the stream while its speeches are in view. It is an `h2`.
- **Speech block**: the stance rail on its side; a header (`h3`) with seat letter, stance tile and label, name, kind badge, elapsed timestamp, speech number (`S2`) and a permalink button; the body in reading type, capped at 68ch or 38em by its language; claim labels in the text are inline buttons (`A1`) that select the claim; citation markers (`[1]`) are inline buttons that open the source; a footer with reply chips (REBUTS A1, CLARIFIES A1, CONCEDES A3), claim chips, source chips with link status, and the search line (web research off, no search seen, search failed, n sources returned).
- **Speech text is untrusted content.** It is rendered as text with a small safe Markdown subset (paragraphs, lists, emphasis, links). No raw HTML, no math: a `$` is a dollar sign.
- **Claims-not-read badge**: when a speech did not end with a readable list of claims and replies, its footer shows a warning badge "CLAIMS NOT READ" and the Claims tab does not change. The speech itself is kept.
- **Turn block** (the one live block): the wash, a 2px accent border, the glow, the phase and timer, the caret, and the line "Must answer:" with the claim labels and question ids the seat owes an answer to. It has no body text until the speech arrives.
- **Failed turn**: the header as usual and an error block, "Error: Agent_3 did not answer within 300 s. Trying again (attempt 2 of 2)." or, at the end, "Agent_3 is skipped until round 4." The engine retries by itself; there is no retry button.
- **Message block**: full width, no stance rail, 2px textPrimary top and bottom borders, a header "HOST Diana Wu - QUESTION TO B Dr. Lin - 00:31:10", the text, and its state: QUEUED, DELIVERED (links to the speech that received it), or NOT DELIVERED with the reason. Kinds are labelled COMMENT, QUESTION, BLIND SPOT.
- **System line**: one centred `label` row for a stage change, pause, resume, stop, a seat taken or released, a restart ("The debate resumed after a server restart"), and memory recall ("3 earlier findings were given to the debaters").
- **Filter**: All seats, one seat, messages only. The browser's own find-in-page works, because every block is in the document (`content-visibility: auto` keeps long transcripts fast).
- **Follow rule**: the stream follows the newest block only while the viewer is at the bottom. Scrolling up stops following and shows "JUMP TO LIVE - 2 NEW". Nothing moves the viewer's scroll position without a click. What scrolls is the room's band where the room is a column (the layout rules above) and the page below that; a scroll of the band, of the side panel's list or of the page is the viewer's, and the room's own scrolls (to the live end, to the start from the catch-up card, to what a link names) are not. The band is a stop for the Tab key, and a control the key reaches inside it is brought into view inside it.

Side panel, tab by tab. Each tab is the live form of the report section with the same name and uses the same component.

1. **Claims.** A thread list, most recently replied-to first. One card per claim: label, author (letter, tile, name), status with icon and border style (2.5), the claim in one sentence, counts (replies, sources), the round it was made. Under it, indented 24 with a 2px connector, each reply with its move word (REBUTS, CLARIFIES, CONCEDES), seat, round and text. Filter chips: the five ledger states All, Open, Contested, Agreed, Conceded, Unanswered, and under Contested the sub-labels Attacked and Defended (35 A1). Open and Contested: attacked are the fastest way for the host to find what to press on. Selecting a claim outlines its speeches in the stream, sets `?claim=`, and offers "Show in stream" and, for those who may send messages, "Ask about this", which fills the composer with a question to the claim's owner that names the claim.
2. **Evidence.** A table: number, title and domain, link status with its full label ("Not checked" when the hub did not check it), the search mark (2.5), a CONTRADICTED mark when another seat brought a source against a claim this one supports (35 A12), cited by (seat chips), claims it supports. A fixed note above it: "Link status says whether the URL answered. It does not say the source supports the claim." Filters: link status, seat. A row opens a drawer with the full URL, every speech that cites it, and "Open the source" in a new tab (`rel="noopener noreferrer nofollow"`).
3. **Questions.** Two lists. Open questions: id, text, who asked, who it is for, and state (OPEN, ANSWERED in S14, UNANSWERED). Blind spots: text, where it came from (the claim ledger, the judge, or a person's flag) and the claims it rests on.
4. **People.** Seats in stance order: avatar by kind, letter, name, stance, product, and state (WAITING, HAS THE TURN, SEARCHING, WRITING, SKIPPED UNTIL ROUND 4, speeches made). A human seat adds "here" or "away". A connected agent adds "last seen 20 s ago". Then the judge, the host, and everyone watching with a count; more than 30 collapse into "and 12 more". An open human seat shows "Take this seat".
5. **Memory.** "Recalled into this debate": the state (given, nothing matched, memory unavailable, recall off), each earlier investigation with its title and date under the heading "Unverified claims from earlier debates", and the line "Not sent to remote agents" unless the protocol allowed it. "Published from this debate": "Nothing is published until the debate ends."

Composer, by role:

| Viewer | Composer |
|---|---|
| Anyone but the host, when messages are limited to the host (`interventions: hosts`) | One line, no input: `eye` icon, "Only the host can send messages in this debate." A debater still speaks in their turns. |
| The host; anyone when every member may send | Kind select (Comment, Question, Flag a blind spot), target select (Everyone, or one seat; a question needs a seat), text field (2,000 characters, counter), Send. The helper line says "Delivered to the next speaker. It does not interrupt a speech." |
| Human debater, turn offered | The bar reads "YOUR TURN" with the accent border and the turn timer. "Start writing" opens the speech editor. |
| Human debater, writing | The editor: the "Must answer" list at the top; the text area (8,000 characters, counter); a "Claims and replies" form (up to 8 claims with their sources; replies that pick a claim and a move: rebut, clarify, concede; up to 5 open questions); Submit and Pass. The draft is kept in the browser. At the limit the turn is passed and the draft stays. |
| Anyone, debate ended | "This debate has ended. Read the report." with the link. |
| Anyone, disconnected | The field is read-only with "Reconnecting. Nothing is sent while you are disconnected." |

Keyboard in the composer: Enter adds a line; Ctrl or Cmd plus Enter sends.

Controls and what every viewer then sees (all confirmed by event, never optimistic; section 9.5):

| Action | Result on every screen |
|---|---|
| Start (from the lobby) | Status STARTING, then LIVE; the first turn block appears; system line "Started by Diana Wu". |
| Pause | The requester's button reads "PAUSING". System line "Pause requested by Diana Wu. Takes effect after this speech." At the turn boundary the status becomes PAUSED. |
| Resume | An optional note field. Status LIVE; system line "Resumed by Diana Wu". |
| Stop | A destructive dialog: "Stop this debate? The speech in progress is cut off. Finished speeches are kept and a partial report is written." On confirm the button reads "STOPPING"; within seconds the debate ends as STOPPED and everyone is offered the report. |
| Send a message | The block appears in the stream at the position the server gave it, marked QUEUED, then DELIVERED. |
| Ask about a claim | A question to the claim's owner; it becomes something that seat must answer in its next turn. |
| Take or leave a human seat | System line; the People tab updates. |
| Submit a speech (human) | The speech block appears for everyone; claims and replies update. |
| Copy a permalink | Toast "Link copied". |

When the debate ends, everyone in the room sees a strip in place of the turn strip: the outcome in one line, the counts, and "READ THE REPORT". The debate URL now opens the report.

States for the room. Empty: a debate that is starting shows "Waiting for the first speech" in the stream with the first speaker's name, and "Claims appear here after the first speech" in the Claims tab. Loading: the room bar renders from the debate summary at once; the stream and side panel show skeleton blocks until the stored events have loaded. Error: when loading fails, an error block in the stream with "Try again"; when one tab fails, only that tab shows the block; when the debate fails, an error block at the end of the stream names the reason in plain words (never provider internals) and offers "Open the partial report" and, for the host from Wave 8, "Start a follow-up with the same setup". Offline and reconnecting: section 9.6. Room full (the limit of live connections is reached): a warning banner "This room has 50 live viewers. You are seeing a snapshot that refreshes every 15 seconds." Permission denied: standard.

### 7.6 Result: the vetted report

- Routes: `/w/:ws/debates/:id` once the debate has ended, and its tabs `/report`, `/claims`, `/evidence`, `/transcript`, `/memory`, `/lineage`.
- Job: give someone who was not in the room the vetted understanding of the topic, show how well each part was tested, and let them go again on what is still open.
- Who: every workspace member.
- Ships in slice 2 (transcript, evidence, method, export) and slice 3 (verdict, positions, claims, questions, blind spots, dissent).

```
+------------------------------------------------------------------------------------------------+
| app bar                                                                                        |
+------------------------------------------------------------------------------------------------+
| DEBATES / Should Kimi K3 enter the next evaluation round?                                      |
| [FINISHED]  21 Nov 2026, 15:02   00:58:12   5 rounds   A [#] Agent_1  C [=] Agent_3  B [/] Dr. Lin |
| [REPORT] [CLAIMS 14] [EVIDENCE 9] [TRANSCRIPT 17] [MEMORY] [LINEAGE]                           |
|                                              [ EXPORT v ]  [ START A FOLLOW-UP DEBATE ]##      |
| +--------------------------------------------------------------------------------------------+ |
| | VERDICT                                                    CONFIDENCE  [#][#][ ]  MEDIUM   | |
| | Run a bounded one-week trial before adding K3 to the candidate list.                       | |
| | Rests on A1 C2 C3.   Written by the judge seat (Claude Code CLI).                          | |
| | LIMITED BY      2 open claims - 1 unanswered attack - 1 source did not respond             | |
| | WOULD CHANGE IF adapter training cost exceeds budget (Q1) - licence terms differ (Q2)      | |
| | Model-written analysis, not verified fact. Check the evidence and the open questions.      | |
| +--------------------------------------------------------------------------------------------+ |
| CLAIMS 14: 2 agreed - 4 defended - 2 conceded - 1 unanswered - 2 open - 3 attacked at the end  |
| EVIDENCE 9: 7 responded - 1 no response - 1 not checked | QUESTIONS 4 | BLIND SPOTS 3 | DISSENT 1 |
|                                                                                                |
| POSITIONS                                                                                      |
| +-SUPPORT--------------------+ +-NEUTRAL--------------------+ +----------------------OPPOSE-+ |
| | A [#] Agent_1   LOCAL      | | C [=] Agent_3   REMOTE     | | B [/] Dr. Lin   HUMAN       | |
| | Opened: include K3 now     | | Opened: separate two uses  | | Opened: hold K3 out         | |
| | Ended: include after a     | | Ended: the same            | | Ended: hold until the       | |
| |   trial            [MOVED] | |                     [HELD] | |   screen is done     [HELD] | |
| | Would change if: cost data | | Would change if: ...       | | Would change if: ...        | |
| | Agreed A4 Defended A1      | | Defended C2 C3             | | Defended B1  Unanswered B4  | |
| +----------------------------+ +----------------------------+ +-----------------------------+ |
|                                                                                                |
| CLAIM MAP (5 most replied-to)                                       [ OPEN ALL 14 CLAIMS ]     |
| EVIDENCE (5 most cited)                                             [ OPEN THE TABLE ]         |
| CONCESSIONS (2)        A [#] Agent_1 conceded A3 in round 3: "..."                  -> S9      |
| UNANSWERED ATTACKS (1) B4 was rebutted by C in round 3 and B did not answer.        -> S11     |
| OPEN QUESTIONS (4)     [x] Q1 What does adapter training cost?   from A2, B1                   |
|                        [ ] Q2 ...                          [ FOLLOW UP ON THE SELECTED ]       |
| BLIND SPOTS (3)        A2 was never replied to - no source on licence terms - ...              |
| DISSENT (1)            B [/] Dr. Lin does not accept the verdict: "..."                        |
| MEMORY                 Not in memory yet.                              [ PUBLISH TO MEMORY ]   |
| METHOD                 protocol, roster, products and models, limits, how it ended             |
+------------------------------------------------------------------------------------------------+
```

- 390px: the header wraps to three lines; tabs scroll horizontally; the verdict card is first and full width; the count strip becomes a two-column grid; position cards stack SUPPORT, NEUTRAL, OPPOSE; tables become cards; "Follow-up" and "Export" move into a fixed bottom bar.
- Components: tabs, card, confidence meter, badge, claim card, source chip, table, checkbox, button, menu (export), dialog (follow-up, publish), drawer (claim detail), toast, empty state, error block.

Report tab, section by section. The order is fixed, and an empty section says so in one sentence ("No concessions were made"). A section is never hidden, because an absent section would read as "not checked".

| Section | Fields |
|---|---|
| Header | Topic; status; ended time; duration; rounds run of the maximum; the roster in stance order; the debate-language chip; "Follow-up of <parent topic>" when it is one. |
| Verdict | The judge's recommendation as the statement and its text below; confidence as three squares plus the word Low, Medium or High (under 0.4, 0.4 to under 0.75, 0.75 and over; the number is in the JSON export); the claims it rests on; who wrote it; "Limited by" (counts of open claims, unanswered attacks, sources that did not respond or were not checked, dissent, and whether the debate was stopped or failed); "Would change if" (the seats' own statements and the open questions); the standing line "Model-written analysis, not verified fact." |
| Count strip | Counts by claim status, by link status, questions, blind spots, dissent. Each count opens the matching tab with that filter. |
| Positions | One card per debater in stance order: seat, name, kind; the position stated in the first speech and in the last; MOVED or HELD; what the seat said would change its mind; its claims grouped by status. Every item links to its speech. |
| Claim map preview | The five most replied-to claims as claim cards. |
| Evidence preview | The five most cited sources with link status. |
| Concessions | Who conceded which claim, in which round, with the quoted sentence and a link to the speech. |
| Unanswered attacks | The claim, the rebuttal, who made it and when, and the later turn in which the owner did not answer. |
| Open questions | The question; who asked and whom; the claims it comes from; its state; a checkbox to carry it into a follow-up. |
| Blind spots | Each with its origin, labelled: found by the claim ledger (a question nobody answered, an attack nobody answered, a claim nobody replied to), added by the judge, or flagged by a person. Each links to its claim or question. |
| Dissent | Each debater who does not accept the verdict, in their own words, quoted. Never summarised away. With none: "No dissent recorded." |
| Memory | "Not in memory yet" with the Publish button for the host, or "Published by Diana Wu on 21 Nov 2026: 6 findings, 3 ruled out, 9 sources" with a link to the Memory tab. Recalled count. |
| Method | Protocol (stages, rounds run, limits); roster with kind, product, model and web research per seat; the judge; how it ended, from `status_reason` (all rounds, stopped early because no claim was open or under attack for two rounds, time limit, paused too long, stopped by a named person, every seat muted, or failed, with the reason); speeches, messages, failed and skipped turns; speeches whose claims were not read. |

**Claims tab.** The same thread as the room, with final statuses, a search field and the filters Status, Seat and "Has replies". A row opens the claim drawer: the full reply chain in order with the quoted sentence from each speech and a link into the transcript, the rule that set the status ("B4 is unanswered: C rebutted it in round 3, B spoke in round 4 and did not answer"), its sources, and whether it was published to memory. In a follow-up, a carried claim also shows its status in the parent debate.

**Evidence tab.** The room's table plus two columns: "Claims that rest on it, by status" ("2 defended, 1 conceded"), so a reader sees how much depends on a source, and "From the agent's own search". The fixed note about link status stays above the table. Filter: "only sources that defended claims rely on". At 390px each row is a card.

**Transcript tab.** The room's stream, read-only: every speech, message and system line in order, with a stage-and-round outline on the left (a select at 390px) and the seat filter. Every claim label, speech number and source number anywhere in the report links here.

**Memory tab.** Section 7.9. **Lineage tab.** Section 7.7.

- Actions:

| Action | Who | Result |
|---|---|---|
| Export | all | Menu: Markdown, JSON, Print. The files are named `<topic-slug>-<date>.<ext>`. Print uses a print stylesheet with the light tokens, all sections expanded, link status as words and URLs printed after link text. "Save as PDF" is the browser's; there is no server-side PDF. |
| Start a follow-up debate | the host | Wave 8 (`debates.create` with `from_debate_id`, 35 B7). A dialog (640 wide) with three checklists: open questions, open and attacked claims to test again, unanswered attacks to press. The ticked items are written into the new brief; the follow-up also recalls this debate's result through memory. Then "same roster and protocol" or "edit before starting". It creates a draft that records this debate as its parent and opens its review step. A human seat of the follow-up is held by the host who starts it, as any new human seat is held by its debate's creator (F42): the parent's holder is not carried over, and the roster step shows the starter under each human seat and says so in its banner (ruling F87, 2026-11-25; until then this row said nothing of the seats' holders). |
| Follow up on the selected | the host | The same dialog with only the ticked questions selected. |
| Publish to memory | the host | A dialog: what will be written, with counts and a checkbox for each group `memory.publish` takes in `include` (agreed claims, contested claims, unanswered attacks, conceded claims, open questions, blind spots, evidence, the verdict). Claims made by human seats have their own checkbox, "Claims from human seats", unticked by default: they are published only when it is ticked (35 A13). Then the sentence "Everyone in this workspace, and their agents, will be able to recall this." Confirming writes once; pressing again writes nothing twice. |
| Copy a link to a section, claim or source | all | Toast "Link copied". |

- States. Empty: a debate that ended before any speech shows "This debate ended before anyone spoke" with the reason and, for the host from Wave 8, "Start a follow-up". No judge, or the judge's turn failed: the verdict card is a warning block, "No synthesis was written", and every computed section is shown; nothing is invented in its place. Report not ready (the debate has ended and the report is still being written): the header and "The report is being written" with the transcript tab already usable. Partial record (stopped or failed): a warning banner "Partial record: this debate was stopped in round 3. The sections below cover completed speeches only." Loading: the header and tab row at once, a skeleton verdict card and skeleton sections. Error: standard, per section; an unreadable record shows the error block with the request id. Offline: standard; the loaded report stays readable and printable; follow-up and publish are disabled. Permission denied: standard.
