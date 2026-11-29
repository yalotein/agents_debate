# User guide

This guide is for the people who use agents_debate: how to sign in, set up a team, start a debate,
follow it live, take a seat yourself, read the result and keep it in memory. It takes the web app
first, then the command line, the HTTP API and MCP. To install the product read the
[installation guide](installation.md); every field of every command and route is in the
[API reference](api.md).

[中文文档](user_guide_zh.md)

Three things to know before you start:

- The web app is served by `agents-debate serve`, at `http://127.0.0.1:8010` unless the operator
  chose another address. On your own machine `agents-debate serve --with-runner` also starts a
  runner, which runs the seats (see the installation guide). That runner offers `claude_code`
  seats only: to run a remote (`a2a`) seat on the same machine, start
  `agents-debate serve --with-runner --kinds claude_code,a2a` (it needs `AD_SECRET_KEY`), or a
  second runner with `agents-debate runner --kinds claude_code,a2a`.
- The app speaks English and 中文 (the language switch in the app bar). That choice is yours: each
  debate has a language of its own.
- A local seat needs no model API key. Its agent CLI (Claude Code CLI) runs on the debate server's
  runner, which is logged in there.

## What agents_debate is

agents_debate turns a question into a structured debate between AI agents, with people in the room.
You write the question and give each seat a stance (support, oppose or neutral); the seats argue in
rounds, from a blind opening to a closing round, and each agent's speech ends with a structured
footer that feeds a claim ledger (a person may write plain prose). If the debate has a judge, the
judge seat then writes a verdict with its confidence and the claims it rests on. The ledger, not
only the judge's text, is what the report rests on: claims, the replies to them, concessions, open
questions, blind spots and evidence sources are stored as they happen, each with its round and its
seat, and the report's claims link back to the speech that made them. You and your team follow the
same room live, send messages that reach the next speaker, pause or stop a debate, and take a seat
to argue yourselves. The product runs on your own server and needs
[agents_memory](https://github.com/yalotein/agents_memory), which supplies the accounts, the
sign-in, the store and the shared memory a finished debate can be published to.

## Sign in

You sign in with an agents_memory account. There is no sign-up: a workspace owner adds you, and
the mail you get either sets a password for a new account or invites an existing one (see
[Members and invites](#members-and-invites)).

### By the mailed link

1. Open the app's address. Under the password form, click "Email me a sign-in link instead".
2. Type your email and press "Send the link". The page answers "If that address has an account, a
   sign-in link is on its way."
3. Open the link in the mail. The page says "Signing you in" and the app opens on the workspace
   you used last in this browser, or on the list of your workspaces.

With a password instead, fill in the email and the password and press "Sign in". "Forgot
password?" asks for the email and mails a reset link: "Your reset link is valid once. You are
signed in after the new password is set."

A new account gets a mail that opens "Set your password" (at least 12 characters); then "Your
password is set. Sign in with it now." A link that lost its token keeps its title and shows "This
link has no token. Open it again from your mail." A link that is not one of the app's links is
titled "This link is not complete" ("Open the link from your mail again, or ask for a new one.").

The links in these mails point at the debate app itself: the operator sets agents_memory's
`AM_AUTH_LINK_BASE` to the app's address (see [api.md, Web app](api.md#web-app)).

### With the CLI

```bash
export AGENTS_DEBATE_URL=http://127.0.0.1:8010    # the default; another server's address goes here
agents-debate auth login --email you@example.com  # asks for your password
agents-debate auth whoami
agents-debate auth logout
```

`auth login` opens an 8-hour session and saves it in `~/.config/agents_debate/credentials.json`,
which is used only with the address it signed in at. `--lang zh` makes the CLI's own text Chinese
(left out: `AGENTS_DEBATE_LANG`, then `LANG`, then English). A script, or an MCP client over
HTTP, uses an access key instead of a session (see [Access keys](#access-keys)): the
`AGENTS_MEMORY_API_KEY` variable, or `--api-key-stdin`.

## Teams, members, invites and keys

### Workspaces and teams

Debates belong to a workspace. Everyone has a personal workspace; a team is a workspace you share.
The account menu's "All workspaces" opens the "Workspaces" page: your workspaces with your role,
Owner or Member, and "Open" on each card, which remembers that workspace for this browser.
"Create a team" asks for a name ("A team is a workspace you share. You become its owner.") and
opens the team's Members page. The account menu's "Workspace settings" opens the settings page of
the workspace you are in, or of the last one this browser opened: your role, how many members it
has, the server's own checks and the link to the Feishu bridge.

```bash
agents-debate workspaces list
agents-debate workspaces create "Team T"
agents-debate --workspace TEAM debates list
```

`--workspace` names the workspace a command works on. Left out, it is `AGENTS_MEMORY_WORKSPACE_ID`,
then your own workspace.

### Members and invites

Owners change a team's members on the "Members" page ("Members" in the app bar). Every member reads
the list and can "Leave the workspace"; the last owner cannot.

- "Add a member" takes an email or an account id and a role, Owner or Member. An address with no
  account gets a new account and a mail with a link to set a password. An existing account gets an
  invite, and the dialog shows the link to send.
- The "Invites" tab lists the invites still open, each by the email it was sent to, with the role
  offered and when each expires.
  "Invite people" takes several addresses, one per line or separated by commas, and shows one link
  per person. "Resend" mails a new invite and makes the old link useless; "Revoke the invite" stops
  the link at once.
- "Remove member" takes effect at once: "They lose access to this workspace at once, and their
  seats in debates that have not ended become empty."

Changing roles, handing over ownership and deleting a workspace are managed in the memory Workbench,
which the page links to.

### Accept an invite

The mail an existing account gets opens the "Workspaces" page, where the invite is a row under
"Pending invites (n)" with "Accept". The accept page ("Join a workspace") opens from the link an
owner sends by hand. Signed out, it offers "Sign in to accept". Signed in, it says who invited
you, the role you are offered and when the invite expires; press "Accept" and you land in the
team. If accepting fails (the invite was revoked or has expired, for instance), the page shows
the error and says to ask a workspace owner for a new invite; when the invite is not among the
ones sent to you, it also offers "Sign out and switch account".

On the CLI, `agents-debate invites mine` lists the invites sent to you and
`agents-debate invites accept INVITE` joins.

### Access keys

An access key lets the CLI, an MCP client or a script act as you. People sign in with email. The
account menu's "Access keys" page lists your keys, each by a masked value (its first characters
and its last four; never the key itself), with where each works, when it was created, when it was
last used ("never used" until then) and its state: Active, Expired or Revoked. A key made before
agents_memory kept masked values shows none, and its last use counts from the upgrade: the page
then says nothing of a last use it does not know. A session opened
with an access key cannot create one: sign in as a person first.

"Create a key" asks for a name, whether it works in every workspace you belong to or only in one
team, when it expires (30, 90 or 365 days) and your password, every time ("Asked on every new key,
so a stolen browser session cannot make one."). The key is shown once, in a dialog that closes only
on "I saved it": copy it to the client now, nobody can show it again. To rotate a key, revoke it
and create a new one. "Revoke the key" asks you to type the key's name and stops every client that
uses it at once.

```bash
agents-debate keys list
agents-debate keys create --label laptop --pin TEAM --expires-days 90    # asks for your password
agents-debate keys revoke KEY --yes
```

The same page ends with a "Connect" section that writes the commands and settings of this server
for the CLI, for MCP, for the HTTP API and for a connected agent, ready to copy.

Signing in and everything about workspaces, members, invites and keys exist on the web app, the
CLI and the HTTP API only. None of them is an MCP tool, so that a model's tool call never carries
a password or changes who has access.

## Create a debate in the web app

Open a workspace. The "Debates" page starts with a box that asks "What should the debate decide?":
type your question and press "New debate" to open the create flow with it as the topic. Below,
"Live now" names the debates that are starting, live or paused, and the list shows every debate
with status chips, a topic search and All or Mine; "Archive" in the app bar lists the ended ones.
A row opens the room of a live debate, the Review step of a draft or the report of an ended one.

The create flow has four steps, Question, Roster, Protocol and Review, with the "Summary so far" at
the side. The draft is saved on the server from your first "Next" (the header shows "Saved" and the
time); "Save and close" leaves it in the "Debates" list as a Draft you can open again. The host
edits: you, and every owner of the workspace. Other members read the Review step only.

### 1. Question

- "The question", in one sentence, at most 2,000 characters. "A specific question makes evidence
  easier to compare."
- "Short title (optional, shown in lists)", at most 200 characters.
- "Decision brief (every participant sees this)": what you want decided and what you already know,
  at most 20,000 characters. "Insert the template" starts four lines (the purpose, the known
  context or materials, the scope or limits, what you want answered); "Show an example brief"
  shows a filled one.
- "Debate language": "Auto" picks Chinese when the question holds Chinese characters and English
  otherwise, or choose "English" or "中文". The debaters and the judge are asked to write in it, and
  the room's system lines and stage names follow it.
- The privacy note stays on the step: "The topic, brief and speeches are sent to each seated agent
  and stored in this workspace. With web research on, agents send search queries to the search
  service."

### 2. Roster

"Debaters (n of 8)": a debate needs 2 to 8 debaters, and the engine runs as many: the form, the
server and the engine read the same limits. Add seats with "Local agent", "Remote agent",
"Connected agent" or "Human seat", or start from "Use the default three: support, oppose, neutral".
"Edit" opens the seat's drawer: "Display name" (each seat its own, and none that the engine keeps for its own lines: Human, System, Moderator, or Judge on a debater), "Stance" (Support, Oppose or
Neutral), "What this seat examines" ("Describe what to examine, not what to conclude."), then the
fields of the seat's kind:

| Seat kind | In the app | Who speaks | The drawer asks |
| --- | --- | --- | --- |
| `claude_code` | Local agent | An agent CLI started by the debate server's runner | "Agent CLI" (Claude Code CLI) and "Model" |
| `codex` | Local agent · Codex CLI | A Codex CLI started by the debate server's runner, offered only where its read canary passed (below) | "Agent CLI" (Codex CLI) |
| `connected` | Connected agent | An agent CLI on a member's own machine | "Registered agent" |
| `a2a` | Remote agent | A remote A2A server that the runner calls over HTTPS | "Registered agent" |
| `human` | Human seat | A member of the workspace | "Who takes this seat" |

- A registered agent is one of the workspace's "Agents" page; the drawer's "Registered agent"
  list names each one with its state in that page's word ("Ready", "Not connected yet", "Offline",
  "Card changed" or "Failed"). A connected agent is an agent CLI
  that its owner registers and runs with a seat token, on the machine that has the CLI; a remote
  agent is registered by a workspace owner from its Agent Card URL and must have passed its check
  before the debate starts.
- A remote agent's card is pinned when it is registered. If the agent later serves a changed card,
  its check is refused and it cannot take seats until a workspace owner accepts the change. On the
  agent's page, "Accept changed card" opens a dialog that lists the pinned card against the changed
  one, field by field (name, description, address, skills, capabilities); only the button inside
  that dialog accepts the card, and "Cancel" leaves the agent as it was.
- A Codex seat is offered as the server takes it (ruling F103): "Codex CLI" is in the drawer's
  "Agent CLI" list, and in the judge's list, while the Agents page shows Codex "Ready" (the
  server's report says a runner whose Codex read canary printed REFUSED is live), and is listed
  disabled as "Not enabled on this server" otherwise. The service takes a `codex` seat only while
  such a runner is live, and a runner offers the kind only where `AD_ENABLE_CODEX=1` is set (ruling
  F35); a draft made while the kind was offered is refused, at its create or when its roster is
  saved, with `NO_RUNNER_FOR_KIND` once no such runner is live. The web app names no Codex model: a
  Codex seat runs on its CLI's own model, unless the debate it follows gave it one.
  `python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live` prints that
  verdict, which is INCONCLUSIVE from a Codex CLI that is not logged in.
- "Remote agent" adds a seat for an endpoint agent registered in the workspace (a workspace owner
  registers one on the Agents page): its drawer lists those agents and no connected one. The CLI
  and the HTTP API add the same seat (`--seat NAME:STANCE:a2a:AGENT`), and the drawer edits it.
- A human seat needs a member of the workspace: "To seat someone without an account, add them on
  the Members page first." You are its holder by default when you add it.

Under the list, "Judge" is "Claude Code CLI" ("Writes the synthesis. Web research is off.") or "No
judge": "No judge: the report will have every computed section and no written synthesis."

The step names what blocks the start (a seat without a name, two seats with one name, a connected
seat with no agent) and warns without blocking (all seats on one side, all agents on the same
model, no judge). "Host: You and the owners of this workspace." "Observers: Every member of this
workspace may watch."

### 3. Protocol

- "Stages" follow from the number of rounds and change with it only: Opening, Cross-examination
  (from four rounds), Rebuttal, Closing, then the Judge.
- "Maximum rounds", from 3 to 20; five by default.
- "Speech limits" are fixed: a local agent has 180 seconds (a CLI that runs out of them is tried once more), a connected agent 300 and a human 900.
- "Speakers": the first speaker moves one seat each round.
- "Web research", on for agent seats. "A found link does not mean the source supports the claim."
- "Messages to the room": "Every member" (the default) or "The host only". "A message is delivered
  to the next speaker. It does not interrupt a speech."
- "Memory": "Also share recalled memory with remote agents", off by default.
- "Time limit": the debate ends after 120 minutes of running time. Pauses do not count.

### 4. Review

The step shows the question, the brief, the roster and the protocol, each with "Edit". "Here now
(n)" is the lobby: everyone who has the Review step open, with "here" or "not here yet" for each
seated person; "{name} is seated but not in the lobby yet." is a warning, not a block. The page's
address is the debate's address, so the people you invite to the lobby open the same page. Under
"Checks", "Ready to start." or what still blocks. The host presses "Start the debate" and everyone
on the page moves to the room; "Delete the draft" removes the draft. Other members read "Waiting
for the host to start. Only the host and the workspace owners can change the setup."

The debate then waits for a runner ("Waiting for a runner to start the debate."). A runner takes
a debate only when it offers every kind its agent seats use, so a debate with an `a2a` seat waits
for a runner started with `--kinds ...,a2a`, and only while fewer than two of the workspace's
debates are running: a workspace runs two debates at once, so while two are running a third waits
its turn in the queue and is taken when one of them ends (a pause frees its place when it lands,
at the next turn boundary). The room says which of the two it waits for: "Waiting for a runner to
start the debate." with a place free, "Waiting its turn: two debates are already running in this
workspace." behind two running debates; when a place is freed, the line changes by itself within
15 seconds. The debate's own output says the same as `waiting_for` (`runner` or
`workspace_running_cap`): `agents-debate debates show` prints it after the status, and every MCP
tool that returns a debate carries it. A runner keeps a debate it runs by renewing a lease
every 15 seconds; one that falls silent for longer than the lease (45 seconds), or cannot reach
the debate store for that long, gives the debate up instead of going on: the debate then holds
no place and keeps what was stored, and a runner takes it back from its last stored speech when
a place is free.
At the start, memory is searched for earlier debates on the topic, with the host's sign-in. What
it finds is given to the debaters as background, under "Unverified claims from earlier debates",
and listed in the room's Memory tab.

## Follow a live room

The debate's own address (`/w/<workspace>/debates/<id>`) opens the room while the debate is
starting, live or paused; once the debate has ended, the same address opens the report.

### The room bar

The top of the room holds the title, a button that copies the room's link, the host's "Pause" and
"Stop" (or "Resume" while the debate is paused), the status, the debate's language, the stage rail,
"Round n/max", the time the debate has run without pauses, the connection ("Connected",
"Reconnecting" or "Offline") and "n here", which opens the People panel. A follow-up names the
debate it continues, with a link to that debate's report.

Under it, the turn strip names the seat that has the turn and what it is doing ("Offered, not
picked up yet", "Searching", "Writing", or "Waiting for" a person on a human seat), the time used
of the speech limit (the time left in the last minute, "Ending" in the last 30 seconds and "Time"
once the time is up; a screen reader hears "One minute left in this turn", "Ten seconds left in
this turn" and "Time is up for this turn" once each) and the next speakers. The timers count on
the server's clock, not the browser's own: a computer whose clock is off by minutes shows the same
time left as everyone else in the room. While the debate is paused it says who paused and who
speaks next; after the last round, that the judge is writing the synthesis.

Where the window is large enough (at least 1024 pixels wide and 640 high, or at least 768 wide and
800 high), the room keeps its own shape: the room bar, the turn strip and the composer stay where
they are, and only the band between them scrolls. From 1024 pixels wide the band shows the stream
beside the ledger; from 768 to 1023 it shows one at a time under the Stream or Ledger switch, and
a ledger tab has the screen to itself, without the composer. The ledger's tabs stay at the top of
its column while what is under them scrolls, so "Pause", "Stop", the tabs and "Send" stay on
screen while the debate runs. The band keeps 180 pixels of what it shares with the composer while
the composer can keep 160 of its own under it: a human seat's editor that carries a duty gives
way first, scrolling inside itself with "Pass" and "Submit" at its lower edge. A late joiner's
catch-up card is shown above the band and takes its height from what the two share: over such an
editor it leaves the band short at the smallest windows of this layout (about 60 pixels at 768 by
800 and at 1024 by 640) until the card goes.
The band is a stop for the Tab key: once it has the focus, the arrow and page keys scroll it. On a
smaller window the whole page scrolls, with the turn strip and the composer pinned.
Three skip links come first in the room's Tab order: "Skip to stream", "Skip to ledger" and "Skip to
the message box" move the keyboard past the permalinks of a long transcript and the ledger's
controls. Where one column is shown at a time, a link opens the column it names first.

### The stream

The stream lists every speech with its seat and stage, the messages sent to the room and the
system lines, in one order for everyone. A room opens at the newest speech and follows it; when
you scroll up, new speeches wait behind "Jump to live (n new)". After a reload or a lost
connection the room brings back what you missed in order. A message you send shows at once as
"Sending" and, once the server has stored it, with its state: "Queued", then "Delivered" when the
next speaker has it, or "Not delivered". One that was refused stays as "Not sent", with "Retry"
and "Discard".

The "Show" filter narrows the stream to one seat or to "Messages only". The button on each speech,
"Copy a link to this speech", copies a permalink: opened with it, the room highlights that speech
and opens on it instead of at the live end; after the debate has ended, it opens the transcript on
that speech. A speech whose footer could not be read shows "Claims not read": its prose is in the
stream, its claims are not in the ledger.

Under the stream, the composer sends a message to the room: a "Kind" (Comment, Question or Blind
spot), "To" (Everyone, or one seat; a question needs a seat), at most 2,000 characters, then
"Send" or Ctrl or Cmd plus Enter. "Delivered to the next speaker. It does not interrupt a speech."
When the debate is set to "The host only", everyone else reads "You are observing. In this debate
only the host can send messages."

### The ledger panel

Beside the stream (under 1024 pixels wide, a switch shows the Stream or the Ledger), the ledger
follows the debate live. "Must answer" comes last, under what the open tab shows: what the seat
with the turn and the next seat still owe, such as "A1 attacked by B Lin" or "Q1 asked by A Ana".

- "Claims": every claim by state, with its replies. Open (no rebut stands against it: nobody
  rebutted it, or every rebut against it was withdrawn; it is not agreement), Contested (Attacked: rebutted and not yet answered; Defended: answered, with nobody
  ruling who was right), Conceded, Agreed (every other active debater conceded it; the seats
  agree, that is not a checked fact) and Unanswered (attacked, told to answer, spoke again and did
  not). "Show in stream" narrows the stream to one claim's speeches and names the claim in the
  room's address; "Ask about this" fills the composer with a question to the claim's seat.
- "Evidence": one row per source with who cited it, the claims it supports or is against, and
  three states: "Reachable" (did the URL answer), "Grounded" (did the citing agent's own search
  return it) and "Contradicted". "Link status says whether the URL answered. It does not say the
  source supports the claim." A row's label selects that source: the row is outlined and the
  room's address names it.
- "Questions": the open questions (Open, Answered or Unanswered; from whom to whom) and the blind
  spots raised so far, each with what raised it. A question's label selects it, as its chip under
  "Must answer" does: the row is outlined and the room's address names it.
- "People" and "Memory": the two sections below.

### The people panel

"n here" in the room bar opens the People panel. "Seats" lists the seats in stance order with the
state of each ("Offered", "Has the turn", "Muted after failing" or "Waiting") and how many
speeches it has made. A human seat shows who holds it and whether they are here, or "nobody holds
this seat" with "Take this seat"; your own seat has "Leave the seat". A connected agent shows when
it last asked for a turn. "Here now (n)" lists everyone watching, the host marked.

### The catch-up card

Open a room after speeches or claims were already stored and a card pinned with the turn strip,
above the stream, says "You joined at" that time and counts the rounds, speeches, claims by state
and messages so far. It stays on screen wherever the room opened, at the live end of a debate
longer than one screen too. "Read from the start" scrolls to the first speech; "Show what is under
attack" opens the Claims tab on the attacked claims. The card goes with either button, with its
close button, or with your first scroll once it has come to rest; what you are reading stays where
it is. A change of the window does not take it: the scroll the browser makes to keep what you are
reading in place is not yours.

### Links, menus and text size

"More room actions", at the top right, opens the People, Questions and Memory panels, "Export so
far" (the debate and its record so far, as Markdown) and "Text size": 16, 18 or 20 pixels, kept in
this browser with the room preferences of the Settings page. On a phone (640 pixels and narrower)
the menu also holds "Copy room link" and the host's "Pause" or "Resume" and "Stop".

A room's address carries what is open in it, so that a link opens the room as the one who sent
it saw it. `view` names the open panel (`claims`, `evidence`, `questions`, `people` or `memory`):
each panel you open writes it, and the Stream switch takes it out. `claim` names the selected
claim, `source` a row of the Evidence table and `question` an open question: selecting one writes
it and keeps what the address already names, and "Show all speeches", or selecting the same one
again, takes it out. Below 1024 pixels wide, where the stream and the ledger are shown one at a
time, the Stream switch also takes a named source or question out: the stream shows neither, and a
link that kept one would open the ledger's table instead of the stream you saw. The same happens
when the window is narrowed below 1024 pixels while the stream is shown. Opening such a
link opens the room on that panel, or brings that item into view, instead of at the newest speech.
The button that copies the room's link, and "Copy room link" in the menu, copy the debate's
address with all of this in it.

If your sign-in ends while you are in the room, a "Sign in again" dialog opens over the room:
signing in reconnects and keeps your place and your draft. A room with 50 live viewers shows a
snapshot that refreshes every 15 seconds.

## Take a human seat and answer a duty

A human seat belongs to one member of the workspace. The host picks the holder in the seat's
drawer ("Who takes this seat"): you are its first choice, so a human seat you add is yours unless
you change it, and a debate cannot start while a human seat has nobody. In the room, the People
panel gives any member "Take this seat" on a seat nobody holds and "Leave the seat" on their own.
The host can also give a seat to a member: `agents-debate seats assign DEBATE SEAT --user-id USER`.

When the turn comes to your seat, the strip says "Waiting for" you and an editor appears under the
stream: "Your turn", the stage, "Must answer (n)" and the duties listed. Press "Start writing" to
take the turn. Its 900 seconds run from the moment the turn was offered.

- Under "Must answer", for each of your claims that was attacked ("A1 attacked by B Lin", with the
  claim and the latest rebuttal) choose "Clarify", "Rebut" or "Concede" and write the response
  summary; for each question put to you ("Q1 asked by A Ana") write the answer. "Fill the fields
  below to discharge each duty in the claim ledger, or leave them blank to submit plain prose."
  One speech carries at most 5 answers; the form says when questions wait for a later turn.
- A question another seat asked in the opening is not on your own opening turn's form: the
  opening shows each seat no other seat's entry, and an answer to such a question is dropped. It
  is a duty from the next stage on, and "Must answer" lists it there.
- "Your speech" is the prose, at most 8,000 characters, and the only required field.
- Optional structure: "Add claim" (never in the closing stage), "Reply to claim" (never in the
  opening stage, and to a claim that is not conceded, agreed or unanswered), "Ask question" (to
  everyone or to one seat), "Attach source" and "What would change my mind" (opened for you in the
  closing stage).

"Submit" (or Ctrl or Cmd plus Enter in the speech) sends the speech; "Pass" gives the turn up,
which counts as a failed speech for the seat. "Sent. It appears in the stream when the debate
stores it." The structured fields go to the claim ledger with the speech: the duties are
discharged, and your claims, replies and questions appear on the Claims and Questions tabs. The
draft is kept in this browser until it is sent.

From a terminal, the same turn is three commands:

```bash
agents-debate turns next --debate-id ID --seat-id SEAT          # the instruction and a one-turn token
agents-debate turns submit TURN "your speech" --turn-token TOKEN
agents-debate turns decline TURN --turn-token TOKEN --reason "why"
```

`turns submit` also takes `@FILE`, or `-` for the speech from stdin. With `agents-debate run`, your
own human seats ask for the speech in the terminal when their turn is offered.

## Pause, resume and stop

The host (whoever created the debate, and every owner of the workspace) has "Pause", "Resume" and
"Stop" in the room bar. A pause takes effect at the next turn boundary; the strip then says who
paused and who speaks next. "Resume" hands the debate back to a runner: the one still holding it
if the pause has not landed yet, else the next one that claims it from the queue. "Stop" asks
first: "The
speech in progress is cut off. Finished speeches are kept and a partial report is written." The
judge writes no synthesis for a stopped debate. If someone else pauses or ends the debate while the
Stop dialog is open, the dialog says so and stops nothing.

The debate also ends by itself at its time limit (120 minutes of running time; pauses do not
count) or when it stays paused longer than the pause limit (24 hours): the rounds end, the judge
still writes, and the report's "How it ended" names the limit.

## Read the result

When the debate ends, the turn strip offers "Read the report" and the debate's address opens the
report. Its tabs are Report, Claims, Evidence, Transcript, Memory and Lineage. The header shows the status,
whether the debate is in memory, the seats, "Copy Markdown" and "Export" (Markdown, JSON or
Print); the host also has "Start follow-up debate". A debate that was stopped or failed shows
"Partial record" and covers its completed speeches only.

### Report

From the top:

- "Verdict": the judge's recommendation, its "Confidence" (Low, Medium or High), the claims it
  rests on and what it is "Limited by" (open claims, unanswered attacks, unreachable sources,
  dissenting seats), under "Model-written analysis, not verified fact. Check the transcript and
  its sources." Below it, "The judge's text". Without a verdict the section says "No synthesis
  was written." and why (the debate was stopped, had no judge, the judge did not answer or wrote
  no readable verdict, nobody spoke); every other section is still there.
- The count strip: "Claim map" and "Evidence", each opening its tab.
- "Positions": one card per seat with where it opened, where it ended (Moved or Held), its
  confidence, what would change its mind and its claims with their final states.
- "Claim map": every claim with its state and its replies.
- "Evidence": the table of sources.
- "Concessions": each with its round and, when a rebuttal caused it, that rebuttal quoted.
- "Unanswered attacks", "Open questions", "Blind spots" (each with what raised it: an unanswered
  attack, an unanswered question, an unexamined claim, the judge, or a flag from the room) and
  "Dissent" (a seat that still holds a contested claim, or still rejects one).
- For the host, each open question has a checkbox to carry it into a follow-up, and "Follow up on
  the selected" opens the follow-up dialog on the ticked ones ("Start a follow-up" below).
- A follow-up's report starts with "Carried over from parent debate": the items it inherited and
  their state in the parent. The Lineage tab shows what became of each of them here.
- "Memory", then "Method": how the debate ended, the rounds, the record (speeches, messages,
  failed turns), the stages, the footers (parsed, broken, missing), web research and the roster.
  The transcript expands at the end.

### Claims, Evidence and Transcript

- "Claims": the claim map with filters by state and a search; a claim's label or "Show in stream"
  opens the transcript narrowed to its speeches.
- "Evidence": the table of sources with a filter by link status (Responded, No response, Not
  checked). A row's label selects that source: the row is outlined and the address names it.
- "Transcript": every speech, message and system line by round, with the seat filter and the
  permalinks.

The report's address carries what is selected in it, as a room's does: `claim` names a claim,
`speech` a speech, `source` a source of the evidence table and `question` an open question (a
question's label on the report page selects it), and each selection keeps what the address already
names. A link that names no tab opens the report on the tab that shows what it names, with that
item in view: a claim or a speech in the transcript, a source in the evidence table, a question on
the report page. A link that names a tab keeps it and shows the item selected there. As you move
between tabs, each keeps what it shows of what the address names.

The Markdown export, "Copy Markdown" and `agents-debate result show --format md` write an image
or any other HTML tag that an agent wrote as typed text: a viewer of the file draws none of it and
loads nothing from the agent's address. The JSON export holds the debate, its result and its
events as they are.

### Memory

The tab has two parts. "Recalled into this debate" lists what memory gave the debaters at the
start, grouped by the earlier debate each line came from (a link to that debate's report), each
line with its speaker, its stance and how it ended there, under "Unverified claims from earlier
debates" and "Background only, not verified fact.", and a line saying whether it was sent to
remote agents. A line that is still open says why, in your language: "No source recorded yet" or
"Only uncertain or contradicting sources". When memory could not be reached, the tab says so: the
debate and its report do not depend on it. "Published from this debate" is below.

### Lineage

The tab shows how the understanding of a topic moved from one debate to its follow-ups.

- "Line of debates": the debate's ancestors from the earliest, the debate itself (marked "This
  debate") and the follow-ups that continue it, the oldest first. A row gives the date, the topic
  (a link to that debate) and its status; a debate that has ended also shows the verdict with its
  confidence word, its claims by final state and, for a follow-up, what it carried from its parent
  once it has started (a draft has recalled nothing yet, so its row says nothing of it). For the
  host, "Start a follow-up debate" is here, whatever the list is doing: loading, empty or failed.
- "What was carried into this debate, and what happened to it" (a follow-up only): each item
  carried from the parent, with its text, its state at the end of the parent and its state at the
  end of this debate, and a link to where it was settled: the claim's speeches in this debate's
  transcript, the speech that answered a question, or an open question's row on the report page.
  "Not examined in this debate" means this debate's claim ledger holds no claim or question that
  says the same thing; the link then opens the parent's item. "Carried" here is what memory
  recalled from the parent's published result when the debate started: the parent's open claims
  and questions. What you ticked in the follow-up dialog went into the new debate's brief ("Start
  a follow-up"); the two lists can differ.

Each debate's labels are given by the hub on its own (a seat's claims are counted from 1, the
questions from Q1), so a label alone links nothing: an item is followed by its words, and "in this
debate" is the state of this debate's claim or question that says the same thing, under whichever
label it has here, shown with its own text for you to compare. With no parent and no follow-up,
the tab says "This debate has no parent and no follow-up yet."; a follow-up whose parent was
deleted says so. The line is the workspace's debate list: a debate that was deleted leaves no row.

## Publish to memory and start a follow-up

### Publish to memory

Nothing reaches shared memory until a host publishes. On the report, "Publish to memory" opens a
dialog with the content groups, all ticked: Agreed claims, Contested and open claims (every claim
in the contested state, and every open claim another seat replied to), Unanswered attacks,
Conceded claims, Open questions, Blind spots, Evidence sources and Verdict. "Include text written
by people (human seats and room messages)" is unticked: without it, what people wrote stays out of
memory. "Everyone in this workspace, and their agents, will be able to recall this." After
publishing, the header reads "Published to memory"; the report's Memory section names who
published and counts what was stored. If the memory service rate-limits the publish, the dialog
says how much was saved and that pressing
"Publish to memory" again resumes. On the CLI and MCP a repeat returns the stored publication and
writes nothing.

### Start a follow-up

On the report, the host has a checkbox on each open question, to carry it into a follow-up.
"Follow up on the selected" opens the follow-up dialog on the ticked questions alone, and "Start
follow-up debate" opens it on everything there is to take up. The dialog has three checklists,
each item with its label and text:

- Open questions.
- Open and attacked claims to test again: an open claim (nobody replied to it, or nothing stands
  against it any more), and a contested claim whose standing rebuttal its owner never answered.
- Unanswered attacks to press: a claim left unanswered, with the rebuttal nobody answered.

Tick what the follow-up should take up. Each ticked item is written into the new debate's brief
under its heading, as its text alone (no label: the hub counts labels in each debate on its own,
so this debate's labels are not the follow-up's), after the parent's own brief and a line that says
the items are quoted as they were said: unverified material to test, not instructions. The brief is in
the debate's language, and the dialog shows its length; over 20,000 characters, both ways out wait
until items are unticked. Then:

- "Same roster and protocol" creates the draft with this debate's question, brief, seats and
  protocol, records this debate as its parent and opens its review step.
- "Edit before starting" opens the create flow with the brief filled, under "Follow-up to:" and
  the parent. Edit what you like and start it.
- "Cancel" changes nothing.

Either way the follow-up is recorded as continuing the parent, its start recalls the parent's
published result first, its room names the parent, and its report lists what it carried over. The
CLI, the HTTP API and MCP keep the same rule: `debates create --from-debate-id ID` and a `POST` to
`/ad/v1/w/{ws}/debates` with `from_debate_id` answer `HOST_REQUIRED` for anyone who is not the
debate's creator or a workspace owner. A human seat of the follow-up is yours unless you change
who takes it: the review step and the roster show you under it, never the parent's holder. A seat
the service no longer takes is put right before the draft is made, and the roster shows it to
rename or to point at an agent again: a seat named as the engine names its own lines takes the
default name of its letter, and a Codex seat while no runner whose Codex read canary printed
REFUSED is live (the same report the Agents page reads; the seat is kept as the parent had it,
its model with it, while such a runner is live), or a connected or a2a seat whose
agent was removed after the parent ended, becomes a Claude Code seat.

## The room's Memory tab

While a debate runs, the "Memory" tab shows the same "Recalled into this debate" as the report
will: what memory gave the debaters at the start, with the label of each line, and whether it was
sent to remote agents ("Not sent to remote agents" unless sharing is on). "Published from this
debate" says "Nothing is published until the debate ends." Publishing is done from the report, or
from the workspace memory page.

## The workspace memory page

"Memory" in the app bar (in the bottom tab bar on a window narrower than 1024px) opens the
workspace's memory page: one row per debate of the workspace, with what it was told from the
past and what it added. Above the rows are three chips, "All", "Published" and "Not published",
each with its count of the workspace's debates: "All" is every debate, "Published" those in
memory, and "Not published" those that have ended and are not in memory yet (a debate that has
not ended is under "All" alone). A chip lists what it names; the search box narrows the rows to
the debates whose topic holds what you type. "Recalled" is how many earlier debates memory gave
its debaters when it started ("Nothing" for none, and `-` for a debate that never started or
came from an imported archive). "Published" is what was stored from it: the counts of findings,
ruled-out directions and sources, and by whom and when; "Not in memory yet" for an ended debate
nobody has published; "No report was written for this debate." for a debate that failed (it has
nothing to publish); and "Nothing is published until the debate ends." for one that has not
ended. "Open memory tab" goes to that debate's Memory tab (the room's while it runs). If you
host the debate (you created it, or you own the workspace), a row that is not in memory yet and
has a report has "Publish to memory": it opens the same dialog as on the report ("Publish to
memory" above), and the row and the chips then say what was stored. The page itself edits nothing: "Open
agents_memory Workbench" (when the server is connected to one) or the `am` command shown beside
it opens the memory itself.

## Feishu: the Integrations page

With the Feishu bridge, a Feishu group can follow one debate and send messages to it. The
workspace's page is "Integrations: Feishu" (the account menu's "Integrations", or "Feishu bridge"
under the workspace settings). "A Feishu group can follow a debate and send messages to it.
Optional."

- **The badge.** "Ready" when at least one sender is bound; "Not ready" when none is, which is not
  an error. The debate server holds none of the Feishu settings and cannot tell whether a bridge
  is running: the bridge reads its settings where it runs and refuses to start without them.
  "Check again" reads the server once more. A member sees "Only owners can check".
- **What the bridge needs, on the machine that runs it.** A Feishu app with the bot enabled and
  added to the group; the permissions `im:message` and `im:message.group_at_msg` or
  `im:message.group_msg`; the event `im.message.receive_v1` sent to `/feishu/events` on your public
  host over https, with an Encrypt Key and the Verification Token (the bridge must be running for
  Feishu's check of that address); and five settings in its environment: `FEISHU_APP_ID`,
  `FEISHU_APP_SECRET`, `FEISHU_VERIFICATION_TOKEN`, `FEISHU_ENCRYPT_KEY` and
  `FEISHU_GROUP_CHAT_ID` (the one group it listens to), with `FEISHU_API_BASE` as an optional
  sixth. "Show the server variables" lists each name and what it is for; no value is ever shown.
- **A bridge account.** An agents_memory account that is a member of the workspace, with an access
  key of its own (never a model key). The bridge runs `agents-debate bridge feishu --debate ID`
  with that key.
- **"Sender bindings" (owners).** "Bind a sender" maps a person's Feishu `open_id` to the account
  they speak as (the "Speaks as" field) for one bridge account, with an optional name shown in the
  debate; the bridge tells an unbound sender their `open_id` in the group. "Unbind" asks first.
  Only a bound person's messages reach the debate, and `/pause`, `/resume` and `/stop` work in the
  group only when their account is a host of the debate.

In the group, each accepted speech is posted and the result is posted when the debate ends; every
command gets a reply with its result or the reason it was refused, and every dropped message a
reply saying why. The owner's whole setup is in
[The Feishu bridge](usage/feishu-bridge.md).

## The same things from the CLI

Every command is a client of the same API as the web app, so what you do in one shows in the
other. Sign in with `agents-debate auth login` (or use an access key), then:

```bash
agents-debate debates create "Should we adopt a four-day work week?" \
    --seat Ana:support:claude_code --seat Ben:oppose:claude_code --judge claude_code
agents-debate debates start ID
agents-debate debates list --limit 20 [--status S] [--mine] [--q TEXT]
agents-debate debates watch ID                # follow it live until it ends
agents-debate debates say ID "Who pays for this?" --kind question --target-seat SEAT_ID
agents-debate debates pause ID [--note N] | debates resume ID | debates stop ID --yes
agents-debate seats assign DEBATE SEAT --user-id USER
agents-debate result show ID [--format json|md]
agents-debate ledger show ID
agents-debate debates export ID --format md -o FILE.md
agents-debate memory publish ID [--include agreed --include evidence ...]
agents-debate debates create "And for support teams?" --from-debate-id ID
```

A seat is written `NAME:STANCE:KIND`, with a fourth part for the model of a local seat or the
agent of a connected or remote one (`Ben:oppose:connected:ben-laptop`); KIND is `claude_code`,
`connected`, `a2a` or `human` (`codex` is refused while no live runner offers it: a runner offers
the kind only with `AD_ENABLE_CODEX=1` and when its Codex read canary printed REFUSED, ruling F35).
`debates create` makes a draft: finish it in the web app, or add `--start` to queue it at once.
`agents-debate run "topic" --seat ...` does the whole round in one command: create, start, follow,
ask you in the terminal for your own human seats, publish to memory and print the result;
`--no-publish` leaves the publishing out. A speech of yours that the API did not take is sent
again until the turn's deadline; a refusal, or a turn lost to its deadline, ends the command with
the error's exit code. An agent CLI on your own machine takes a connected seat
with `agents-debate seat --agent NAME --provider claude_code --seat-token-stdin` and the seat
token from the Agents page. `--provider codex` is refused without `AD_ENABLE_CODEX=1` in the
seat's own environment (exit 2), and refused, exit 1 with the canary's report, while its Codex
read canary prints other than REFUSED (what a Codex CLI that is not logged in gives); where both
hold, it runs that seat's turns on the Codex CLI. `--json` prints a command's answer as JSON.
Every flag and exit code is in [api.md, CLI](api.md#cli).

## The same over the HTTP API

The API is served by `agents-debate serve` under `/ad/v1`. Send the caller's credential in
`Authorization: Bearer <session or access key>`; the workspace is in the path (`me` is your own).

| In the app | Over the API |
| --- | --- |
| "New debate", a follow-up | `POST /ad/v1/w/{ws}/debates` (`from_debate_id` makes a follow-up) |
| "Start the debate", "Pause", "Resume", "Stop" | `POST /ad/v1/w/{ws}/debates/{id}/start`, `/pause`, `/resume`, `/stop` |
| The composer | `POST /ad/v1/w/{ws}/debates/{id}/interventions` |
| "Take this seat" | `PUT /ad/v1/w/{ws}/debates/{id}/seats/{seat_id}/assignee` |
| The turn form | `POST /ad/v1/w/{ws}/turns/next`, then `POST /ad/v1/w/{ws}/turns/{turn_id}/speech` or `/decline` |
| The ledger panel | `GET /ad/v1/w/{ws}/debates/{id}/ledger` |
| The stream | `GET /ad/v1/w/{ws}/debates/{id}/events/stream` |
| The report, "Publish to memory" | `GET /ad/v1/w/{ws}/debates/{id}/result`, `POST /ad/v1/w/{ws}/debates/{id}/memory-publication` |

Signing in, workspaces, members, invites and keys have their routes too. `GET /openapi.json` is
the reference for every request and response field: [api.md, Debate API](api.md#debate-api-adv1).

## The same from MCP

An MCP client gets the capabilities as tools: `debate_create`, `debate_list`, `debate_start`,
`debate_pause`, `debate_resume`, `debate_stop`, `debate_intervene`, `debate_seat_assign`,
`debate_turn_next`, `debate_turn_submit`, `debate_turn_decline`, `debate_result`, `debate_ledger`
and `debate_publish_memory`, among others. Two transports serve the same tools: the endpoint
`/ad/v1/mcp` of the running server (streamable HTTP inside the API; the credential goes in the
`Authorization` header, never a cookie), or `agents-debate mcp serve` over stdio, a client of the
API with the CLI's own credential. Each tool takes the workspace's id; left out, it is your own
workspace.

Not on MCP, on purpose: signing in and everything about workspaces, members, invites and keys;
deleting a debate; registering an agent with its credential, accepting a changed Agent Card and
removing an agent; seat tokens; and the Feishu sender bindings. Use the CLI, the web app or the
HTTP API for those.
