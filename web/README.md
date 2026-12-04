# web

The agents-debate web app: Vue 3, TypeScript, Vite, Pinia, vue-router, vue-i18n, Tailwind reading
the design tokens as CSS custom properties, and Reka UI for dialogs, menus, tabs and toasts.
Design: [30-frontend-spec.md](../docs/plans/2026-11-21-three-layer-rescue/design/30-frontend-spec.md)
and its companion files.

```bash
pnpm -C web install --frozen-lockfile
pnpm -C web build          # web/dist, served by `agents-debate serve` on the API's origin
pnpm -C web dev            # Vite on :5173, /ad sent to AD_API (default http://127.0.0.1:8010)
pnpm -C web typecheck && pnpm -C web lint && pnpm -C web test
pnpm -C web gen:api        # rewrite src/api/schema.d.ts from /openapi.json; check:api compares
```

This build has the shell (app bar, language and theme switches, account menu), sign-in, the
reset request, the mailed-link landings (`/workbench#/auth/invite|reset|magic`), invite accept,
the workspace switcher, members and invites, and access keys. Row 6.2 adds the debate list on
`/w/:ws` (live band, topic search, status chips, Mine, cursor pages) and the archive
(`/w/:ws/archive`: the ended debates only, one status chip at a time with Finished first, imported
debates included under their status); the guided create flow with the question first
(`/w/:ws/debates/new`, then `/w/:ws/debates/:id/setup/topic|roster|protocol|review`) with a seat
builder that picks the agent CLI and model per seat; and the debate's own page
(`/w/:ws/debates/:id` and its `report`, `claims`, `evidence`, `transcript`, `memory` and
`lineage` tabs), built from `debates.get`, `events.list` and `result.get` (an imported archive's
verdict comes from its `debate.imported` event). Row 6.3 adds
the live room (`/w/:ws/debates/:id/room`, where the debate's own address goes while it is
starting, live or paused): the room bar (status, a stage stepper, round, elapsed time without
pauses, connection, who is here, and the host's Pause, Resume and Stop with its confirm), the
current-speaker card (the seat with the turn, its phase, time used of its limit, the next two
speakers), the stream with each message's state (queued, delivered, not delivered), the People
panel (seats, their state and holders, Take this seat, everyone watching) and the composer by
role (`config.interventions` "hosts" leaves participants reading). A human seat's holder writes
the speech in the browser when the runner offers the turn. The room store (`src/stores/room.ts`)
applies events in seq order from the server-sent stream; the browser resumes it with
`Last-Event-ID`, the store reopens it with back-off when the browser gives up (the back-off and
the gate call behind a stream given up are in `src/pages/room/reconnect.ts`, shared with the
lobby; the stream's states and timings are in `src/pages/room/stream.ts`), and a reload loads
what is stored and follows on from the last event.

The shell's destinations (Debates, Archive, Memory, Agents, Members) sit in the app bar from
1024px wide and in the bottom tab bar below it, and the page keeps a band for that bar there: the
English app bar has no room for five below that (877px), and at 768px and 820px wide its account
button sat off-screen and its workspace switcher was an empty box (K:WEB-1). The two switches
move into the account menu below 768px, as before. A `.btn-small` is a 44px target at 768px and
below like every button: its 32px rule comes after `.btn`'s 44px rule of the same specificity,
so it carries its own (K:WEB-14).

Join rows J.4 to J.7 finish the debate's pages. In the room: the claim ledger panel
(`src/pages/room/LedgerPanel.vue`: the claims by ledger state with their replies and
evidence, the open questions, the blind spots, and what a seat must answer next), the Memory
tab (`src/pages/room/MemoryTab.vue`: what the debate will publish to memory and what it
recalled; row K.7: a recalled line that is still open says why in the reader's language, read
from the gap code the `memory.recalled` event holds beside the line in `gaps` and worded by
`memory.gap_*`, never from words on the line) and the structured turn form for a human seat
(`src/pages/room/HumanTurnForm.vue`: the speech, its claims, replies and sources, and the
answers to the questions put to the seat; the page attaches the `speech-footer/2` block).
The report (`src/pages/report/`) shows the `debate-result/1` sections in `ReportBody.vue`,
`PositionsSection.vue`, `ClaimList.vue`, `EvidenceTable.vue` and `FindingsSections.vue` (the
verdict, the claim map, positions, evidence, concessions, open questions, blind spots and
dissent), says when a failed debate has no report, and carries the publish dialog
(`PublishDialog.vue`, `memory.publish`) and the follow-up dialog (`FollowUpDialog.vue`), both for
the host (the debate's creator or a workspace owner). The report's Lineage tab and the
workspace memory page are Row K.5 below.

Row 6.4 adds the Agents page
(`/w/:ws/agents`: the agent CLIs the server runs, and the workspace's
connected agents with their health from the last poll; any member registers one and sees its
first seat token once, with the `agents-debate seat` commands that read it from stdin) and an
agent's page (`/w/:ws/agents/:agentId`: its seat tokens, a new one shown once, revoke, and
remove; read-only for members who did not register it), and Settings (`/account/settings`:
language, theme and the room preferences kept in this browser, the password through the reset
link, sign out; `/w/:ws/settings`: the workspace, your role and the server's own check from
`system.doctor`). Join row J.7 adds endpoint (A2A) agents to the Agents pages: a workspace
owner registers one by its Agent Card address (`src/pages/agents/RegisterAgent.vue`,
`agents.register` with kind `a2a`), and its page checks it with one probe turn
(`src/pages/agents/Agent.vue`, `agents.check`). When a check finds the card changed since it was
pinned, "Accept changed card" (workspace owners) opens a confirm dialog that lists the pinned card
against the changed one, field by field, read from the typed details of the refusal
(`CardChanged` in `src/api/schema.d.ts`); only the dialog's own confirm sends `accept_card`
(row K.2, I-041), and `ConfirmDialog` takes a default slot for what a dialog is about. Join row
J.7 also adds the pending-invites list on `/w` (`invites.mine`) and the Workbench link
(`src/components/WorkbenchLink.vue`, built from `AD_MEMORY_PUBLIC_URL`, with the CLI command
beside it); `/workbench#/workspaces` opens `/w`.

Join row J.8 finishes the room and the identity pages the spec asks for (design 32 section 7.5,
design 33 sections 7.11 to 7.13, design 34 sections 9.3 and 9.6). In the room: a reader who
joins after speeches or claims were stored gets a catch-up card (when they joined; the rounds,
speeches, claims by ledger state and messages so far), pinned with the turn strip so that it is
on screen where the room opens (ruling F88), that goes with its buttons, its close button or
once their first scroll has come to rest, and "Show what is under attack" opens the Claims tab on the attacked claims. After a drop or a slow `reset` the stream carries one line, "You were
disconnected for hh:mm:ss. Events restored: n". The People panel shows a connected agent's last
poll of `turns.next`, read from `agents.list`. The stream's filter offers "Messages only". Each
speech has a permalink button that copies `?speech=<seq>`; a link with it highlights that speech
and opens the room on it rather than at the live end (the transcript, when the debate has
ended). The Stop dialog changes its text and
waits when the debate is paused or ended under it. A `reset` for auth, or a 401 on a room write,
opens a sign-in dialog over the room instead of a redirect, then reconnects the stream; a
403 or 404 from the gate call behind a drop (a lost membership, a deleted debate) takes the
reader to the permission block, and nothing is retried behind either. The shell draws no
bottom tab bar in a room. Below 1024px the stream and the ledger are shown one at a time
(the Stream / Ledger switch) and the composer is drawn with the stream only, so a ledger tab
has the screen to itself. The
overflow menu holds the People, Questions and Memory panels, Export so far and Text size
everywhere, and at 640px and narrower also the room link and the host's Pause or Resume and
Stop. The review step of a saved draft is a live lobby: who is here and the seats taken update
over the debate's stream, a seated person who is not here is a warning, and everyone on the
page moves to the room when the host starts. A lobby stream the server refuses, on a `reset` or
at its HTTP gate, is not reopened: the lobby says its list is unavailable, and a 401 at the gate
is shown in the page's error block too. The accept page shows the workspace, the role offered
and the expiry; the invites list and the keys page draw a field only when agents_memory sends it.

Row K.7 (I-048 b): agents_memory sends an invitee's `email` with a team's invites (`invites.list`)
and the inviter's `invited_by_email` with the caller's own (`invites.mine`). The Invites tab names
each pending invite by that email and the accept page says who sent it, by the part before the `@`
(ruling F40); when the field is null or absent, each draws what it drew before (the account id,
the role alone). Row K.7 (I-055): `keys.list` (`GET /am/v1/keys`) sends a key's `key_prefix`,
`key_last4` and `last_used_at`; the keys page draws the masked key from the first two
(`sk_am_ab12...9f2c`, nothing for a key minted before its shape was kept) and when it was last
used, or "never used" while that is null on a key that has a shape: agents_memory dates a use
only where a key is verified, so a key minted before it kept shapes has no date until it is used
again and the page says nothing of its last use, as before the field came (K:WEB-5).

Join row J.9 adds the Feishu integration page (`/w/:ws/integrations/feishu`, design 33 section
7.15), linked from the workspace settings and the account menu: the readiness badge and its
one check, whether a sender is bound (read from `bridges.list`), the set-up steps, open when
the page arrives, the server-variables drawer (names and what each is for; never a value)
and the sender bindings, bound and unbound through the confirm dialog
(`src/api/bridges.ts`). The debate server holds none of the bridge's settings (design 50
section 3.3): the page checks none of them and `system.doctor` reports none; the bridge reads
them where it runs, and whether it is running is not yet something it can tell the server.
Owners act; a member's badge claims no readiness either way, since the bindings are an
owner's to read. An integration with no sender bound is NOT READY in a neutral badge: it is
not an error. The guide the page links is
`docs/usage/feishu-bridge.md` in the repository: `vite.config.ts` takes that one file into
`dist/docs/usage/` at build time (one copy in git) and serves it from where it is in `pnpm dev`;
the API answers a `.md` file as plain text.

Wave K closes small gaps of those pages. The roster step has the fourth button of design 32
section 7.4, "Remote agent" (`setup.add_remote`): it adds an `a2a` seat whose drawer lists the
workspace's endpoint agents and no connected one, as the drawer has for a copied `a2a` seat since
the join row (I-051); the endpoint agent itself is registered by a workspace owner on the Agents
page. Each option of that drawer's "Registered agent" names the agent with its state in the Agents
page's word (`health` in `src/pages/agents/agent.ts`), never the server's own code (K:WEB-6), and
below 768px a roster row gives its seat line the row to itself with the two buttons under it, so a
seat's name does not break in the middle of the word (K:WEB-3). The account menu has "Workspace
settings" (design 30 section 6.3), beside Access keys: it
opens `/w/:ws/settings` of the workspace in the address, or of the last one this browser opened
(`nav.workspace_settings`; I-058). The roster step of a follow-up holds a human seat by the
member who starts it, as the service gives a new human seat to its creator, and says so in its
banner: the parent's holder is never shown as if they would hold it (I-056).

Row K.6 gives the room a column layout of its own (design 32, its layout rules; I-046;
`src/pages/room/columnLayout.ts` and `follow.ts`). From 1024px wide and 640px high, or from 768px
wide and 800px high, the room is a column as high as the viewport under the app bar: the room bar,
the turn strip (with the catch-up card) and the composer stay where they are, and the band between
them is the one that scrolls: the stream beside the ledger from 1024px, one at a time under the
Stream or Ledger switch below that. Below that the page scrolls, with the strip and the composer
sticky, as before. `columnLayout.ts` reads one media query into the
`in-column` class that the room and its panels key on, and measures the column's height from the
page (the page's padding under it is won back by a margin, so the composer ends at the viewport's
edge). In it the ledger column stays at the band's top and is never taller than the band, so its
tabs stay and only what is under them scrolls (`LedgerPanel.vue`: the tab row first, "Must answer"
last under the open tab's list); the composer is two rows (`Composer.vue`), and the catch-up card
puts its counts and its buttons on one line where they fit. The composer's place takes at most three
fifths of the room: under a human seat's editor, which scrolls inside itself there with Pass and
Submit at its lower edge, the band keeps the rest, and never less than a floor of its own
(`BAND_FLOOR`, 180px; K:WEB-2): `useBandFloor` measures what the band and the composer's place
share, from the band's top to the composer's foot less the composer's own margin above it, and
writes `--band-floor` on the room, the most the band may keep short of what leaves the composer's
place `DOCK_FLOOR` (160px of its own box). So an editor with
a duty, which grows to the three fifths, or a catch-up card above the band, no longer leaves the
band a sliver; where both floors do not fit, the band gives way first (under the card, at the
smallest windows, to some 60 pixels: `tests/web/test_room_editor_live.py` measures it). It is
written again when the window changes, when a band above changes size, and when the composer's
place is shown again after a ledger tab, where one column is shown at a time (ADFIX-1: back on the
stream, the band has its floor again without a change of the window). The follow rule and the room's own
scrolls act on the band there and on the window below (`follow.ts`): a scroll of the band, of the
ledger's list or of the page is the reader's, and no other is (nor one in the frames after the
window changed, in which the browser keeps what the reader looks at where it is: a tablet turned
to portrait does not take the card away). The catch-up card goes once the
reader's scroll has come to rest (a band that changed size while a scroll was still moving would cut
that scroll short, and a scroll the reader begins inside the band meanwhile makes it wait again),
and the band's scroll then goes down by as much as the band grew upward, by the room's own scroll,
so what the reader looks at stays where it is. A reader who stands at the live end stays there
while a speech the browser kept off screen takes the size of its text once the band shows it (the
live end would move on under them): `follow.ts` watches what the band holds. The band is a stop for
the Tab key (`room.band` is its name): from it the arrow and page keys scroll it, never the window,
and a control the key reaches inside it is brought into view inside the band, or inside the ledger
panel's own area, clear of its edges.

Row K.3 puts the states a shared link carries in the query string (design 30 line 183; I-050;
`src/sharedLink.ts` and `src/pages/room/roomLink.ts`). In the room, `?view=` names the open panel,
a tab of the ledger (Claims, Evidence, Questions, People or Memory), and is written by each panel
change and taken out by the Stream switch; `?claim=`, `?source=` and `?question=` name the
selected claim, a row of the evidence table and an open question, by their label or by the number
the design writes (`?source=3` is `S3`). A selection (a claim's label or "Show in stream", a
source's or a question's label in `EvidenceTable.vue` and `QuestionList.vue`, a chip under "Must
answer") writes its key and keeps every other; "Show all speeches", or the same one again, takes
it out. Where one column is shown at a time (below 1024px) the stream taking the panel, by the
Stream switch or by "Show in stream", takes a named `source` or `question` out with `view`
(`ONE_COLUMN` in `roomLink.ts`): the stream shows no row, and a link that kept one opened the
ledger's table of it for its reader; side by side the ledger and its row stay in view (K:WEB-12).
The window narrowing into one column while the stream is shown takes the row out the same way, so
a link copied from there opens the stream (ADFIX-2).
The address is what the room has selected: the ledger decides which claim, source or question it
names, so one the room receives later is selected as it arrives. A link with one of them, or with a
speech (`?speech=<seq>`, which the transcript brings into view the same way), opens the room on that
panel, or brings that item into view, instead of at the live end. `revealIn` in `src/sharedLink.ts`
does that once the page holds the item, by a scroll of the room's own (the catch-up card stays:
design 34 section 9.3). It reads the element's box first (the browser scrolls to an element as its
last layout had it, and a speech kept off screen by `content-visibility` has a placeholder size
until it is laid out), goes to the middle of the viewport, then into the band the turn strip and
the composer leave free, which is not the middle of a phone's window. In the column layout the box
that scrolls for an element in the stream is the band, and for one in the ledger the panel's own
area (`onScroller` names it for the page): that box scrolls to keep the element inside it and the
window does not. The room is not yet as it
will be when the item appears (the composer takes its full height a frame or two after the seats
land, and the catch-up card comes with the stored history), so the item is kept clear of the bands
whenever the page or the item changes size, until the reader scrolls, taps or types. A link that
names both a claim and a speech of it ends on the speech. A link that names a speech opens the
transcript once the debate has ended. The room's Copy link copies the debate's address with all of
this in it.

In the report (`src/pages/report/reportLink.ts`) the same keys are what the address says. A
claim's label on the Claims tab, a source's in either evidence table and a question's on the
report page are toggles that write their key and keep the others; "Show in stream" opens the
transcript narrowed to the claim. A link that names no tab opens on the tab that shows what it
names (`opensOn`: the transcript for a speech or a claim, the evidence table for a source). A tab
the link names is kept, except that a speech is read only in the transcript, so a permalink copied
on the report page, whose own transcript is expanded, still opens the transcript. The link from one
tab to another carries what that tab shows (`tabQuery`). Of several items one page shows, the first
on the page is brought into view (the `reveal` prop of `EvidenceTable.vue` and `QuestionList.vue`).
Two defects of the speech link went with it: `/w/:ws/debates/:id?speech=N` stayed on its skeleton,
because the page's load returned at the redirect instead of going on under the new address; and the
transcript did not scroll to the speech, because a report draws its page before its events land
(the transcript now brings the speech into view once the list shows it). A link to the report of a
debate that is not over opens the room with what the link names.

Row K.4 builds the follow-up dialog of design 32 section 7.6 (I-040;
`src/pages/report/FollowUpDialog.vue`). On the report the host has a carry checkbox on each open
question (`QuestionList.vue` with `carryable`, in `FindingsSections.vue`); "Follow up on the
selected" opens the dialog on the ticked questions alone, and "Start follow-up debate" on
everything there is to take up: the open questions, the open and the attacked claims, and the
unanswered attacks with the rebuts nobody answered, each with its label and text (`followUpItems`
in `followUp.ts`). The ticked items are written into the new debate's brief, each under its
heading as its text alone, with no label of the parent (the hub counts labels per debate, so a
debater using one would hit another statement or nothing), after the parent's own brief and a line
that says they are quoted as they were said and unverified (`followUpBrief`). A quoted text is one line, so nothing a seat wrote can start a line
of the brief. The brief is a stored document, so it is in the debate's language, whoever reads it
(`inLang` in `src/i18n.ts`); over its 20,000 characters both ways out wait until items are
unticked. "Same roster and protocol" creates the draft through `debates.create` with
`from_debate_id` and the brief, as the create flow fills a follow-up from its parent, and opens its
review step; "Edit before starting" keeps the brief for the create flow (`carried` in the draft
store, until a draft is made from it) and opens that flow at `?from=<id>`; Cancel keeps nothing.
An item that arrives after the dialog opened (a result still being written) takes the dialog's
defaults. `debates.create` has no `carry` field (design 34 section 10.3), and nothing else
changed for the service: the follow-up recalls the parent's published result through memory at its
start, as any follow-up does. `Modal.vue` takes `wide` for a dialog 640 wide.

Row K.5 builds the report's Lineage tab (design 33 section 7.7, I-039;
`src/pages/report/LineageTab.vue`, `/w/:ws/debates/:id/lineage`; its pure parts in `lineage.ts`).
The line of debates comes from `debates.list`, read page by page: each row of the list now says
in short what its record holds (`verdict`, `claims` by final state, `carried`: the labels it
carried from its parent), so no result document is read per row. The tab shows a debate's
ancestors from the earliest, the debate itself and the follow-ups that continue it, each with its
date, topic, status and record, and, for a follow-up that has started, what it carried from its
parent (a draft's row says nothing of it: its list row's `recalled` is null); the host's "Start a
follow-up debate" is the report's dialog, in the line's heading whatever the list is doing (the
page header leaves its own out on this tab). With one debate alone the empty state says it has no
parent and no follow-up, or that its parent was deleted. A follow-up's carried items are the result
document's `carried[]` (`own_state` is how the follow-up's own claim or question of the same words
ended and `own_label` the label this debate gave it: the service matches by words, never by label,
since labels are the hub's, per debate): each with its text, its state in the parent, its state in
this debate and a link to where it was settled. At 390px each debate is a card and each carried
item stacks its two states. "Carried" there is one of two things the app calls by that word: it
is what memory recalled from the parent's published result when the follow-up started, never what
the host ticked in the follow-up dialog, which went into the brief; the tab says so under its
heading (`lineage.settled_note`; K:WEB-10).

Row K.5 also builds the workspace memory page (`src/pages/Memory.vue`, `/w/:ws/memory`, the
Memory destination after Archive in the app bar and in the bottom bar; design 33 section 7.9):
one row per debate of `debates.list`, with what it was told from the past (`recalled`: how many
earlier investigations were recalled into it when it started; null for a debate that never
started) and what it added (`published`: who published it, when, and the counts; null until
then), or "Not in memory yet", and a link to the debate's Memory tab (the room's Memory panel
while it runs). K:WEB-8 adds the three parts the design names and the page lacked. The list is
read whole (`debates_all` in `src/api/debates.ts`, 200 rows at a time as the cursor leads; the
report's Lineage tab reads it the same way), since the chips count every debate: All, Published
and Not published (a debate that has ended and is not in memory yet), one chosen at a time, each
with its count of the whole workspace. The topic search narrows the rows as the reader types
(the topic holds the words, any case, as `debates.list`'s `q` reads them); the rows are paged 25
at a time. For the host of a debate (its creator or a workspace owner) a row that waits has
"Publish to memory": the report's dialog (`PublishDialog.vue`) on that debate's result, read as
its report reads it, and the row and the chips say what was stored. An imported archive has no
action (it has no result document to publish, as on its report), a member who is not the host
sees none, nor has a debate that failed one: no result is written for it (the server writes one
only with a debate that completed or was stopped), so where another waiting row says "Not in
memory yet" its row says "No report was written for this debate.", the report's own sentence
(`report.no_report`). The list says it by the debate's status; no result is read for the table.
The page edits nothing and links to the Memory Workbench. What a browser sees
of it is `tests/web/test_gap_pages_live.py`.

Rules the checks hold:

- The server is called only from `src/api/` (`client.ts` sends `X-AD-Client: web` and `X-AD-Lang`,
  converts snake_case and camelCase, and turns the error envelope into `ApiError`); ESLint refuses
  `fetch`, `EventSource` and `XMLHttpRequest` anywhere else. The session is the HttpOnly
  `ad_session` cookie; no script reads a token.
- A unit test reaches no server. `src/testSupport/noNetwork.ts` is vitest's `setupFiles` entry
  (loaded before every test file) and makes the page's `fetch` one that refuses: a case stands its
  own answers in with `vi.stubGlobal('fetch', ...)`, and `vi.unstubAllGlobals()` gives the refusing
  one back, never the real one. Without it a page still at work once its case was over asked again
  after the case's unstub, at the page's own origin `http://localhost:3000` (jsdom's page), and
  where something listens there its answer is real: on 2026-11-29 such an answer's `Date` header
  moved the server's clock (`src/serverClock.ts`) by six days in the next case, and
  `src/j7Web.test.ts` failed one run in eight while it passed alone every time.
  `src/testSupport/noNetwork.test.ts` holds the rule.
- Colours live only in `src/styles/tokens.css` (a copy of the design token sheet with the font
  stacks of design 40); `tests/test_web_tokens.py` runs the design's contrast script on them and a
  unit test refuses a colour value in any other file. No emoji; icons come from `src/ui/meaning.ts`.
- Every string is in one of five files per language under `src/locales/`, split by area and each
  under the 500-line rule (`tests/test_file_sizes.py`): `<lang>.json` (the shell and the workspace
  pages), `<lang>.setup.json` (a debate's setup), `<lang>.room.json` (the room and its ledger),
  `<lang>.report.json` (the report, memory and lineage) and `<lang>.access.json` (keys, connection
  help, agents, settings). `src/i18n.ts` merges them. `pnpm -C web test:locales` fails when the
  key sets, placeholders or glossary words differ, when a key is in two files, or when the code
  uses a missing key.
- `v-html` is refused: untrusted text (speeches, the judge's text, topics) reaches the page only
  through `src/render/SafeText.ts`, which builds Vue nodes from a small Markdown subset
  (paragraphs, lists, emphasis, http and https links in a new tab without opener or referrer).
- Every dialog is `src/components/Modal.vue` (a test holds it so, I-057). A dialog's helper
  sentence is its `description`, which a reader gets as the dialog's description
  (`ConfirmDialog` passes its sentence); a dialog with none declares it with `aria-describedby`,
  so the dialog library prints no accessibility warning. Every dialog of the app passes one: the
  seat editor says which kind of seat it edits and the example brief what it shows (K:WEB-13), and
  `src/modal.test.ts` reads each `<Modal` of the app for the attribute.
  `src/testSupport/vueWarn.ts` fails a test on that warning as on a "[Vue warn]" line.
- Numbers a page shows (field lengths, rounds, seats, speech limits) come from
  `src/api/limits.json`, which `pnpm gen:api` writes from the schema and the runner and
  `check:api` compares.
