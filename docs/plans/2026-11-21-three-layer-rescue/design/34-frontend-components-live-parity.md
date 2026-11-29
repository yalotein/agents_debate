# 34 · Frontend spec: components, live updates, accessibility, parity

Parts: [30 overview and information architecture](30-frontend-spec.md) (sections 0, 1, 6) · [31 tokens and rules](31-frontend-tokens-and-rules.md) (2 to 5) · [32 core pages](32-frontend-pages-core.md) (7.0 to 7.6) · [33 more pages](33-frontend-pages-more.md) (7.7 to 7.16) · [34 components, live updates, accessibility, parity](34-frontend-components-live-parity.md) (8 to 10) · [tokens.css](tokens.css) · [contrast_check.py](contrast_check.py)

## 8. Component inventory

Every component has radius 0, 2px borders and the focus ring of section 2 ([31-frontend-tokens-and-rules.md](31-frontend-tokens-and-rules.md)). Every interactive component has these states unless the table says otherwise: default, hover, focus-visible (2px focusRing outline, 2px gap), active, disabled, and loading where it can wait. **Disabled** always means a textMuted label, a `border` boundary, no shadow, a `not-allowed` cursor, `aria-disabled`, and the reason in a tooltip and in `aria-describedby`. Nothing is dimmed by opacity.

| Component | Variants | States and rules |
|---|---|---|
| Button | primary (accent fill, onAccent label, shadowCard), secondary (bgSurface, borderStrong, shadowSmall), ghost (no border), destructive (error outline; fills on hover and press), icon-only | Hover moves 2px and shrinks the shadow; press moves 4px and removes it. Loading changes the label to the verb in progress ("Signing in") and keeps the width. One primary button per view region. Height 40 (32 dense, 44 at 768px and below). Icon-only buttons have an `aria-label` and a tooltip. |
| Input, textarea | text, password with show toggle, number, search, with counter | bgTertiary fill, 2px borderStrong. Focus swaps the border to accent and adds the ring. Invalid swaps it to error, puts the octagon inside the right edge and the message below. Read-only uses bgSecondary. The label is above, in label style, linked with `for`. Helper text is below, in small. |
| Select | single, with search | The input's box with `chevron-down`. The list is a bgSurface panel with borderStrong and shadowCard; the option under the pointer has bgTertiary; the chosen option has a `check` icon and weight 700. Arrow keys, typeahead, Escape. At 390px it opens a bottom sheet. |
| Segmented control | 2 to 4 options, with or without an icon or a stance tile | Selected: textPrimary fill with the inverse label. Arrow keys move the selection. Used for stance, theme, the phone view switch, and on or off (there is no pill-shaped switch). |
| Checkbox, radio | | A 20px square for both: a checkbox holds a `check`; a radio holds a smaller filled square. borderStrong; checked uses textPrimary, not accent. Checkbox also has a mixed state. |
| Tabs | page tabs, panel tabs, with count | Selected: textPrimary label and a 4px accent bar underneath. Unselected: textSecondary. `role="tablist"`; arrow keys move, Home and End jump. A count is part of the label ("CLAIMS 14"). They scroll horizontally at 390px. |
| Table | standard, dense | Header on bgSecondary in label style, sticky. 2px `border` row dividers. Hover row bgTertiary. Selected row: the wash with a 4px accent bar on the left. Sortable headers show `arrow-up` or `arrow-down` and set `aria-sort`. Below 768 every table becomes a list of cards with the header text as inline labels. Rows: loading, empty with a message, error with retry. Every list pages and names the rows it shows, with a total where the service returns one; none is cut silently. |
| Card | plain, clickable, live, seat, summary | bgSurface, 2px border, shadowCard. Clickable adds the press behaviour and one whole-card link. Live uses the accent border. |
| Chip | filter (clickable), value (static), claim link, seat, removable | 28 high; 2px borderStrong when clickable and `border` when static; label style. Selected filter: textPrimary fill with the inverse label. A claim chip shows the label in mono and, in a speech footer, the move word. Removable has an `x` button with its own label. |
| Badge | debate status, claim status, link status, kind, role, count | Not interactive. An icon plus an uppercase word, always both. Filled or outlined, solid, dashed or dotted, as section 2.5 says. LIVE is the only accent-filled badge. Never a bare coloured dot. |
| Stance tile | support, oppose, neutral; 16 and 24 | Solid, hatched, hollow (2.5). Always beside its label, or with a tooltip and an `aria-label` where space allows only the tile. |
| Toast | success, info, warning, error | Top right under the app bar (full width at the top at 390px). bgSurface, a 2px border in the status colour, icon plus text, shadowSmall. Success and info leave after 5 seconds; warning and error stay until closed. At most three stacked. `role="status"`, or `role="alert"` for error. Toasts never take focus and are never the only record of a room event: room events also appear in the stream. |
| Banner | warning, info | Full width under the app bar or the page header. Warning uses warningFill with ink text and a 2px `warning` border. Info can be dismissed. |
| Dialog | confirm (480), form (480 to 640), show-once for a key or token (560) | Centred, bgSurface, shadowCard, flat scrim. Never taller than the viewport minus 64: the body scrolls, the header and footer stay. Full screen at 390px. Focus is trapped and returns to the opener. Escape and `x` close, except the show-once dialog. The primary action is on the right; in a destructive dialog the default focus is Cancel. |
| Drawer | right (480 or 640), bottom sheet at 390px | The focus rules of a dialog. Used for the seat editor, claim detail, source detail, topic and brief, filters, and the side panel under 1280. |
| Stepper | horizontal, compact ("Step 2 of 4") | Step states: done (`square-check`), current (boxed, accent bar), upcoming (textSecondary), has a problem (`triangle-alert`). Steps are links; `aria-current="step"`. |
| Speech block | speech, turn (live), failed turn, message, system line | Structure in section 7.5 ([32-frontend-pages-core.md](32-frontend-pages-core.md)). The rail follows 2.5. The turn variant has the wash, the accent border, the glow and the caret. A message that is being sent has a dashed border and the label "SENDING" at full opacity; if it fails it shows "Error: not sent" with Retry and Discard. The header is an `h3`, so screen-reader users can move by speech. Text has its own `lang`. |
| Claim card | thread card, compact (previews, lineage), detail (drawer) | Statuses: the five ledger states open, contested (sub-labels attacked and defended), conceded, agreed, unanswered (35 A1); also selected, and carried from a parent debate. Border style and icon follow 2.5. Replies are indented 24 with a 2px connector and the move word. Expand and collapse is a button with `aria-expanded` and a chevron. Selected: the 2px ring plus the wash. It is a button; Enter selects, and its actions follow in tab order. |
| Source chip | inline (in a speech), row (evidence table) | Responded, no response, not checked, checking; the contradicted and search marks of 2.5 (35 A12). "[1] github.com RESPONDED" with the status icon; the number matches the marker in the speech. The full label and the search mark are in the popover and in the `aria-label`. |
| Presence avatar | local agent, remote agent, connected agent, human, judge; 24, 32, 48 | Square. The frame follows the kind (2.5); people show initials, agents their kind icon. The host has the 4px accent bottom edge. Having the turn adds the accent border. "Away" and "offline" are words next to the name, not fading. Always beside a name, or with a tooltip and `aria-label` "Lin, human, oppose, here". |
| Timer | elapsed (counts up), limit (counts toward a limit with a bar) | Mono, tabular digits. The limit variant shows used of limit and a bar filled with textPrimary; in the last 30 seconds it adds `triangle-alert` and "ENDING"; over the limit it reads "TIME" in warning. It is announced to screen readers only at 60 seconds left, 10 seconds left and at the end. Dated 2026-11-27: the two marks announce (`5108c19`); the end of the turn and the "TIME" label are not built (I-085). Dated 2026-11-28: both are built (`web/src/pages/room/TurnStrip.vue`): the end is announced once, when the clock reaches the limit, in the strip's live region with the two marks (a tick that crosses the ten seconds and the end together says the end alone; `room.time_up`), and from then on the strip reads "TIME" in warning, in place of the time left and of "ENDING" (`room.time_up_label`). Driven by server timestamps, so every viewer shows the same value. |
| Confidence meter | low, medium, high, none | Three squares, filled with textPrimary or empty, plus the word. Never a percentage, never green or red. None reads "No verdict". |
| Connection chip | connected, reconnecting, offline | A chip in the room bar. Icon plus word plus, when reconnecting, the attempt number and the seconds to the next try. A click opens details and "Reconnect now". `role="status"`. |
| Empty state | first use, no results, not configured, no access, large (404) | A 24px icon (48 large), a title (`h2`), one sentence, at most one primary button and one link. |
| Skeleton | line, block, row, card | bgTertiary, static. |
| Code block | one line, multi-line | Mono on bgTertiary with a Copy button that reads "Copied" for 2 seconds. Scrolls inside its own box. |
| Pagination | | Previous, "Rows 1-25" ("of 27" only where the service returns a total), Next. Pages by `cursor`. |

## 9. Live updates and multi-user rules

### 9.1 Transport

Server-sent events for everything the server pushes; plain HTTP POST for everything a client sends. Reason: the stream is one-way, resumes by itself with `Last-Event-ID`, passes through company proxies, and the CLI and `curl` read the same endpoint, which is what parity needs.

- Debate stream: `GET /ad/v1/w/{ws}/debates/{debate_id}/events/stream`. The same events are available page by page from `GET .../events?after_seq=&wait_s=`, which is what the CLI and the MCP tool use.
- Every stored event has `seq` (increasing by one per debate), a type, a server time, an actor and a payload. Payload keys are snake_case on the wire and become camelCase in the one API client module, `web/src/api/client.ts`.
- The stream also carries frames that are not stored and have no `seq`: `presence` (who is here), `turn.progress` (searching or writing, and seconds elapsed), `ping` (every 15 seconds), and `reset` with a reason (`slow`, `auth`, `limit`).
- The room store (Pinia) is a reducer: state is a function of the debate summary plus the events applied in `seq` order. An event with a `seq` already applied is ignored. A gap in `seq` stops the reducer, shows "Catching up", and reloads from the last good `seq`. Components read the store through `storeToRefs` and never talk to the network.

What each event draws:

| Event | What the room does |
|---|---|
| `debate.queued`, `debate.started`, `debate.resumed` | Status STARTING, then LIVE; a system line ("Started by Diana Wu", "The debate resumed after a server restart"). |
| `memory.recalled` | A system line and the Memory tab's recalled list. |
| `round.started` | A round divider; the stage rail and round counter move. |
| `turn.offered`, `turn.claimed` | The turn strip and the turn block for that seat, with its deadline and what it must answer. |
| `turn.progress` (not stored) | The phase (SEARCHING, WRITING) and the timer. |
| `speech.accepted` | The turn block becomes a speech block with text, sources, claim and reply chips; the "claims not read" badge when the footer did not parse. |
| `speech.failed`, `seat.muted` | A failed-turn block; the seat's state in People. |
| `claim.added`, `claim.status_changed`, `reply.added` | The Claims tab; the changed badge inverts for 600ms. |
| `question.added`, `question.answered`, `blind_spot.added` | The Questions tab. |
| `intervention.posted`, `intervention.delivered`, `intervention.dropped` | A message block and its state: QUEUED, DELIVERED, NOT DELIVERED. |
| `seat.assigned` | A system line; the People tab. |
| `control.paused`, `control.resumed`, `control.stop_requested` | A system line that names the person; the status badge and the controls. |
| `result.ready`, `debate.completed` | The end strip with "READ THE REPORT"; the debate URL now opens the report. |
| `memory.published` | The Memory tab and the report's memory line. |
| `presence` (not stored) | The People tab and the HERE count. |

If the service later sends speech text in pieces, the turn block fills in as they arrive. Nothing in this design depends on it.

### 9.2 What updates in real time

| Updates live | Does not update live |
|---|---|
| In the room: the stream, the turn strip and timers, claims, evidence, questions, people, status, messages, pause and resume notices, memory recall | Members, invites, access keys, settings, Feishu status: loaded on open and refreshed on window focus |
| On the report page while the report is being written: it appears when `result.ready` arrives | Archive results: loaded on search |
| The lobby (review step): who is here, seats taken, the start | Agents directory: loaded on open; health refreshes every 60 seconds while the page is visible |
| Workspace home and the app bar's LIVE counter: every 15 seconds by polling, and on focus | |

One line of the room is also read on a timer (I-088, dated 2026-11-29): why a queued debate waits (`waiting_for`: `runner`, or `workspace_running_cap` behind the workspace's two running places). Its reason is the state of the workspace's other debates, which write no event of this debate (the claim leaves a debate at its cap with no event), so the turn strip has the store read the debate again every 15 seconds while the debate is queued, the page is seen and the room is neither full nor signed out. A runner that takes the debate is its own `debate.started`, which the store already reads the summary again on. The line is true at each read, and at most 15 seconds behind a change.

### 9.3 How a late joiner catches up

1. The client loads the debate summary (`debates.get`: status, round, seats, the current turn, the last `seq`), then opens the stream from the start. The server sends the stored events first and switches to live with no gap.
2. The room opens scrolled to the live turn, following it, and the catch-up card of step 3 is on that first screen; a link that names something in the room (`?speech=`, a claim, a source, a question or an open panel: the note under design 30's route map) opens the room on that instead, and the card stays. Finished speeches are shown finished; nothing is replayed as if it were being written.
3. A catch-up card appears once, with the turn strip above the stream, so it is on screen where the room opens and goes with the reader's scroll: "You joined at 00:41:07. So far: 2 rounds, 9 speeches, 14 claims (2 open, 5 contested, 1 unanswered), 2 messages." with the buttons "Read from the start" and "Show what is under attack". It is dismissed by either button, by its `x`, or by a scroll the reader makes, of the band, of the ledger panel in it or of the page (once that scroll has come to rest, so that a band which changed size under a scroll still moving would not cut it short, and without moving what the reader looks at: design 32, its layout rules). The room's own scrolls are not the reader's, nor the scroll the browser makes to bring a focused control into view or to keep the reader's place when the window changes. (Before this correction the step put the card above the stream in the flow of the page: in a room taller than one screen that left it above the viewport at the live end, where step 2 opens the room, so the two steps could not both hold. Ruling F88 keeps step 2 and corrects this step to what is built: the strip is pinned, `position: sticky`, where the page scrolls, and in the room's column layout it stands still above the band that scrolls, ruling F94. Corrected 2026-11-25, and for both layouts on 2026-11-26.)
4. The live turn shows the right phase and a timer already at the right value, because timers come from server timestamps and the offset between server and client clocks measured at connect. Dated 2026-11-27: the offset was not measured; the room's clocks compared server timestamps with the browser's own (I-080). Dated 2026-11-29: built (I-080, NEW-557). The offset is measured from the `Date` header of an API answer, which the one client reads as each answer's head arrives (`web/src/api/client.ts`): at connect, and again on every later answer. It is the smallest truthful source: the client and the API are the same origin; no stream frame carries a server time (`turn.progress` carries a turn's id, its phase and a count of seconds, `ping` nothing) and a stream's headers cannot be read; no field of an answer names one. The header names the second and no fraction of it, so the offset is kept in whole seconds and the browser keeps its own fraction: a clock reads at worst two seconds behind the server's and one ahead of it. The offset lives in one module, `web/src/serverClock.ts`, which the clock helpers read and no component holds: `turnClock` and `runSeconds` in `web/src/pages/room/live.ts` (the turn's timer and what it says of itself, the time the debate has run, and the catch-up card's "You joined at" of step 3), the People panel's "last seen", and the agents directory's health, which counts a last poll against the same clock. Until an answer is measured the browser's clock stands in, as it does for what is the browser's own (how long a stream was lost). A clock corrected while the room is open is followed at the room's next answer, not before. Dated 2026-11-29 (wave M row M.3): `when()` in `web/src/format.ts` reads it too, as the clock of every relative time outside the room (I-095). A last seen, a created at and a bound at are the server's, so on its twelve call sites outside the room its default is `serverNow()`, and a clock corrected while such a page is open is followed at the page's next answer too. The Feishu page's "Checked" is the moment the browser asked, the one time of the browser's own that reaches `when()`, and that call passes the browser's clock (the page's own, which carries it between two answers; dated below, WS-2). **Dated 2026-11-29 (the whole-system review of waves L to N, WS-2):** "followed at the room's next answer" named no bound, and for a running room whose seats are all connected (`claude_code`, `codex`) no answer came while its stream was healthy: the store's one periodic read, `loadAgents` every 15 seconds (`web/src/stores/room.ts`), runs only for a `connected` seat, and no stream frame carries a time. So a browser's clock stepped while the reader watched (a time sync, a VM's resume, a hand's fix) moved every timer by the step until the reader posted or the stream reconnected: stepped back by two minutes, a fresh turn read 0:00 for two minutes and "Ending" and "Time" came two minutes late; stepped forward, every turn read "Time" at once. Built: between two answers the server's moment is carried on the browser's monotonic clock. `web/src/serverClock.ts` keeps, beside each taken measure, the browser's clock and `performance.now()` where it was taken (`steadyNow`), and the pages tick by that clock (`Room.vue`, `Keys.vue`, `Settings.vue`; a progress frame's arrival in `stores/room.ts` is read on it too, as the tick it is counted against): it moves as time does and no correction of the system's time moves it, so the step moves no timer; the next answer that changes the offset places the two clocks together again, and trims what the monotonic clock drifted (dated 2026-11-29, the whole-system review of wave O, WS-5: every measured answer does both since, and takes the anchor anew). The option not taken: one cheap answer every 60 seconds while the page is visible, which bounds the error by a minute and still moves the timer. The bound that remains: a system that suspends its monotonic clock (a sleep) leaves the carried moment behind by the time slept, until the next answer, whatever its offset; and the store's stream watchdog (`heard`, `SILENT_MS`) and the length of a lost stream's notice still read the browser's clock, which a step hastens or delays but no timer shows. **Dated 2026-11-29 (the whole-system review of wave O, WS-5):** "until the next answer that changes the offset" had no end short of a reload or an answer more than a second slow: the anchor moved only with the offset, and after a sleep the server's clock had moved with the browser's, so every answer found the offset it kept and the anchor stood, and the carried moment stayed behind by the time slept through every later answer, and with it every timer and every relative line of the six pages below (read from `turnClock` in `web/src/pages/room/live.ts` and not run in a browser: a reader on such a system who closed a laptop for twenty minutes on a seat's turn came back to a strip reading 0:00 with its whole limit left, through every later answer; WebKit's bug 225610, read this day: "performance.now() does not tick during system sleep", status NEW, last modified 2025-07-17). `noteServerDate` takes its anchor from every measured answer since, the offset only when it moved by more than a second, as before: `web/src/serverClock.ts`, dated in its head; `web/src/serverClock.test.ts` holds an hour's sleep followed by an answer of the same offset, red first on the tree before the change (the server's clock read an hour behind), and the module was read under held clocks before and after. The bound is now the one named above, to the next answer. `web/src/serverClock.test.ts` (the carried moment through a step of two minutes forward and two back, and the next answer; red first on the tree before the change: the server's clock read 175 seconds on where it read 90), `turnTimer.test.ts` and `j7Web.test.ts` re-simulated with time passing on both clocks. **Dated 2026-11-29 (wave O row O.3):** the pages that tick by it are six, and the clock is one thing to call. The bindings (`web/src/pages/integrations/Bindings.vue`), Agents (`web/src/pages/agents/Agents.vue`) and Agent (`web/src/pages/agents/Agent.vue`) drew their relative lines with no clock at all, each drawn again only when its page read again, so a line kept its first age between two such reads (I-111): the last two on their own window focus listener, and the bindings when the Feishu page read its list again, on focus (`web/src/pages/integrations/Feishu.vue`; corrected 2026-11-29, the whole-system review of wave O, WO-1: this note had the bindings drawn again at no event and a line keeping its first age for as long as the page was open); they tick by it now, as the three above do. The three lines each page held are one composable, `useSteadyNow` (`web/src/useSteadyNow.ts`): a ref of `steadyNow()`, read again each second while the page lives, its interval cleared when the page's scope ends. A page reads its line on the server's clock as it is drawn, `when(at, serverTime(now))`, as Keys and Settings did, and the room's own clock is unchanged, held through the same call. **Dated 2026-11-29 (the whole-system review of wave O, WS-2):** the seventh page is the Feishu page's own. Its "Checked" line was drawn once, with the browser's clock as it stood at the draw, so it kept its first age under the bindings' line that ticked; it reads the page's clock now, `when(checkedAt, now)`, still the browser's clock, as carried between two answers, and the clock stops with the page (`web/src/j9Feishu.test.ts`: the line as the clock turns by a minute, with no click and no focus, red first on the tree before the change: the line stayed at "Checked now"). The Debates list's own time cell is a `time` element with the formatted absolute time in its tooltip, as the LIVE NOW card's is (31 section 4.14 rule 14), drawn again each time the list is read. Tests: `web/src/useSteadyNow.test.ts` (the clock through a step of two minutes, turned once a second, stopped with the page), `agents.test.ts` and `j9Feishu.test.ts` (each page's line as the clock turns by a minute, on a server 90 seconds ahead) and `reviewPages.test.ts` (the list's cell); red first on the tree before the change: the lines stayed at their first age, and the list's body held no `time`.
5. Everyone else sees the newcomer in People within two seconds, and the HERE count changes. There is no toast for joins and leaves: with many viewers, they are noise.
6. An ended debate opens the same way without the live part: the Transcript tab is the replay.

### 9.4 What two hosts acting at once see

- Pause, resume and stop are compare-and-set on the debate's status. The server applies the first request and emits one event. The second request gets `DEBATE_STATE_CONFLICT` with the current status.
- Because every client draws state from the stream, the second host's button has usually changed already. If they clicked in the gap: when the current status is the one they asked for, they see the same single system line as everyone and a toast "Lin paused the debate just before you"; when it is a different one (resume after someone stopped), they see "Error: the debate was stopped by Lin 2 s ago" and the controls redraw.
- Every control result names its actor, in the stream and in the room bar ("PAUSED by Lin").
- Messages never conflict. Each gets its place in the order from the server, each carries an idempotency key so a retry cannot post it twice, and every viewer sees all of them with their authors. The queue has a limit; when it is full (`INTERVENTION_QUEUE_FULL`) the sender sees "Error: too many messages are waiting. Try again after the next speech."
- The stop dialog updates live: if someone else pauses or stops the debate while it is open, its text changes and its button is disabled.

### 9.5 Optimistic versus confirmed

| Kind of action | Rule | Reason |
|---|---|---|
| Controls: start, pause, resume, stop | Confirmed. The button shows the verb in progress and is disabled; the screen changes when the event arrives. If nothing arrives in 10 seconds: "Error: no confirmation. The debate's state is unchanged." | A pause takes effect at the next turn boundary; showing "paused" before it is true would mislead the whole room. |
| Messages and a human's speech | Shown at once in the sender's stream only, as a dashed block labelled SENDING. It takes its final position when the event arrives, or shows "Error: not sent" with Retry and Discard. The text is never lost. Other viewers see only confirmed items. | The author needs to see their words at once; the order is the server's. |
| Taking or leaving a seat | Confirmed. | Two people may reach for the same seat. |
| Setup fields | Shown at once; on failure the field reverts and says why. | Low risk, one author at a time. |
| Destructive actions: delete, remove, revoke | Confirmed, after a dialog. | Cannot be undone. |
| Publish to memory | Confirmed, after a dialog. | It writes to another product. |
| Language, theme, filters, follow, panel choice | Immediate; nothing to confirm. | Local view state only. |

What is on screen about a debate's state is always the last state the server confirmed. Nothing in the room bar is ever guessed.

### 9.6 Reconnect

- `EventSource` reconnects by itself and sends `Last-Event-ID`. A `ping` arrives every 15 seconds; 30 seconds with no frame during a live debate makes the client close and reopen the stream.
- On a drop the client retries after 1, 2, 4, 8, then every 15 seconds, each with up to 20 percent random jitter, without limit while the page is open, and at once when the browser reports it is online or the tab becomes visible. The chip reads "RECONNECTING (3) next in 4 s". When the browser reports no network it reads OFFLINE.
- On reconnect the server replays what was missed. A `reset` frame is handled by its reason: `slow` (this reader fell too far behind) reloads from the last applied `seq`; `auth` shows a sign-in dialog over the room, not a redirect, and returns to the same scroll position; `limit` shows the "room full" banner of 7.5.
- Either way the stream shows one system line: "You were disconnected for 01:12. 14 events were restored."
- While disconnected: everything already received stays readable; the stream shows "Connection lost at 15:12. What you see may be out of date."; timers stop and show "as of 15:12"; the composer and the controls are locked; a typed draft is kept. Dated 2026-11-27: not built. The room says "Connection lost at ..." (`3d4da85` shows a silent stream as lost) and its timers keep counting; whether to build this line after a split of the room store or to amend the design is the owner's choice (I-081).
- Nothing is queued while disconnected. Reason: a pause or a message that arrives two minutes late acts on a debate the sender can no longer see.
- A human debater who disconnects during their turn keeps their draft in the browser. The turn's deadline keeps running on the server, and the turn strip shows "Dr. Lin is disconnected" to everyone. Dated 2026-11-27: not built; the strip says "Waiting for <name>" and the People panel marks the holder away (I-081).
- A member removed from the workspace loses the stream within a minute and sees the permission-denied block.

### 9.7 Presence

A person is present while their stream is open. The server sends the list on every change and every 15 seconds, so a brief reconnect does not flicker. The same person in two tabs counts once. Agents are not "present": their state (waiting, has the turn, searching, writing, skipped, last seen) comes from the debate itself, not from a browser.

## 10. Accessibility checklist and parity table

### 10.1 Accessibility checklist

Target: WCAG 2.2 level AA. Each line is a pass or fail check for a build.

Colour and contrast

- [ ] `python3 -I contrast_check.py` exits 0 for the shipped `tokens.css` values.
- [ ] No hex colour appears outside `tokens.css`.
- [ ] Every page passes an automated axe run with no violations, in both themes and both languages.
- [ ] A greyscale screenshot of the room and of the report still shows stance (tile, label, rail side and texture), kind, every status (icon and word) and every error (octagon and "Error").
- [ ] No status is a bare coloured dot anywhere.
- [ ] Links in body text are underlined; link text says where it goes.
- [ ] Search matches are marked by an underline and weight, not by a background colour.

Keyboard

- [ ] Every action in section 7 ([32-frontend-pages-core.md](32-frontend-pages-core.md), [33-frontend-pages-more.md](33-frontend-pages-more.md)) can be done with the keyboard alone, in an order that follows reading order.
- [ ] Every focused element shows the 2px ring with its 2px gap, in both themes, including on the primary button, inside tables and inside the stream.
- [ ] "Skip to content" is the first stop on every page; the room also has "Skip to the stream", "Skip to the claims" and "Skip to the composer".
- [x] The room has no single-key shortcuts (out 2026-11-24, ruling F79): every action is reached with Tab, Shift+Tab and Enter, and Ctrl/Cmd+Enter sends from the composer and the turn form. The `?` dialog and the `j`/`k`/`l`/`c`/`e`/`p`/`i` keys listed here before are not built and are not planned.
- [ ] Dialogs and drawers trap focus on purpose, close on Escape and return focus to the opener. There is no other keyboard trap.
- [ ] Nothing depends on hover: every tooltip is also reachable by focus and, at 390px, by tap; essential information is never only in a tooltip.
- [ ] A view that updates changes only the part that changed; focus and scroll position are kept.

Screen readers

- [ ] Landmarks: one `header`, one `nav` per navigation, one `main`. The room's stream, side panel and composer are named `region`s.
- [ ] One `h1` per page and no skipped levels. Speeches are `h3` under a round `h2`, so heading navigation walks the debate.
- [ ] The stream is a `role="log"` region with `aria-live="off"`. A separate polite status region announces one line per finished speech ("Agent_1, support, finished a rebuttal, 2 minutes 41") and: stage change, pause, resume, stop, a message addressed to you, your turn, and connection changes. Errors use `role="alert"`.
- [ ] Each speech, claim and message has a `lang` attribute; `<html lang>` follows the interface language.
- [ ] Stance, status, role and kind are in the accessible name ("Agent_1, support, local agent, has the turn"), not only in an icon. Decorative icons are `aria-hidden`.
- [ ] The claim thread is a nested list with `aria-expanded` buttons; each claim's accessible name includes its label, status, author and reply count, and each reply's includes its move word.
- [ ] Tables have header cells with scope; sortable headers set `aria-sort`.
- [ ] Timers are not live regions; they announce at 60 seconds, at 10 seconds and at the end. Dated 2026-11-27: not live regions, and the two marks announce (`5108c19`, `d6be40e`); the end of the turn does not (I-085). Dated 2026-11-28: the end of the turn announces too, once per turn (`web/src/pages/room/TurnStrip.vue`; `turnTimer.test.ts`).
- [ ] Form fields have visible labels; errors are linked with `aria-describedby`; on a failed submit focus moves to the first invalid field.
- [ ] Disabled controls expose why.

Layout, motion and input

- [ ] Every page works at 320 CSS pixels wide and at 200 percent zoom on a 1280 screen without horizontal scrolling. Code blocks scroll inside their own box.
- [ ] Touch targets are at least 44 by 44 at 768px and below.
- [ ] With reduced motion set there is no transition and nothing blinks.
- [ ] The view never scrolls unless the user acts.
- [ ] Nothing flashes more than three times a second.
- [ ] Speech text can be set to 16, 18 or 20 and the layout holds.
- [ ] No time limit applies to reading. The only timed action is a human debater's turn; its limit is set by the protocol, shown before the debate starts, warned at 60 and 10 seconds, and a draft is kept if the turn passes.

Language and print

- [ ] Both languages have been tested on every page with the longest strings; no button truncates.
- [ ] The two locales have identical key sets (build check).
- [ ] The report prints with all sections expanded, in the light theme, with link status as words.

### 10.2 Parity rule

- **One registry.** The service has one list of capabilities, `CAPS` ([20-interfaces-and-parity.md](20-interfaces-and-parity.md), section 3). The HTTP routes, the CLI tree and the MCP tools are generated from it. The Vue app is the fourth reader: its API types are generated from `/openapi.json`, and each call site names the operation. An `operationId` is the capability id with the dot turned into an underscore (`debates_pause`).
- **Naming.** Capability `<plural noun>.<verb>` (`debates.pause`). CLI `agents-debate <plural noun> <verb>` (`agents-debate debates pause`). MCP tool `debate_<noun>_<verb>`, or `debate_<verb>` for the debate itself (`debate_pause`). HTTP is a resource route under `/ad/v1`; workspace data is under `/ad/v1/w/{ws}/`.
- **A missing face needs a recorded reason**, one of: `secret_in_or_out` (the call takes or returns a password, key or token), `administration` (the call changes who has access or deletes shared work), `browser_transport` (the step only makes sense in a browser, such as a link from an email).
- **Build check.** `tests/test_face_parity.py` fails when a capability lacks a face and has no reason, when a path under `/ad/v1` is in neither `CAPS` nor the transport list, or when a web wrapper names an operation that does not exist.
- **Done means four clients.** A capability is done when HTTP, the CLI and MCP have it (or carry a reason) and, from Wave 6, the Vue app has it in both languages and both themes.
- **Case.** The backend and the three programmatic clients use snake_case. The frontend uses camelCase. The conversion happens in one module at the API boundary, `web/src/api/client.ts`.
- **Language on every face.** The CLI takes `--lang en|zh`. HTTP reads the header `X-AD-Lang`, then `Accept-Language`. MCP tool names and descriptions are English only. An error carries a code, `message` in the caller's language and `message_zh` ([40-i18n.md](40-i18n.md), sections 2.1 and 4).

The "Today" column: **AM** means the route exists in the memory platform (I read the route decorators; I did not call them). **CAPS** means the capability, command and tool are named in 20, section 3.2; `tests/golden/faces.json` lists the ones built so far. A page action with no capability carries the ruling of [35-frontend-open-points.md](35-frontend-open-points.md) that decided it (applied by plan row 6.0): a link elsewhere, a later wave, or not built.

### 10.3 Parity table

Identity rows are pass-through capabilities (README ruling B1): each route calls one memory-platform route (`/am/v1/...`) with the caller's own credential and returns its body. There is no general forwarding route. Every path below is under `/ad/v1`. `{ws}` is the workspace id. CLI commands are `agents-debate ...`. Section numbers in the UI action column: 7.1 to 7.6 are in 32, 7.7 to 7.16 in 33.

Identity, workspaces, members, keys, seat tokens. None of these is an MCP tool; the reason is in the MCP column.

| Capability | UI action | CLI | HTTP | MCP | Today |
|---|---|---|---|---|---|
| `auth.login` | Sign in (7.1) | `auth login [--email E]` | `POST /auth/session` | none: secret_in_or_out | AM, CAPS |
| `auth.magic_request`, `auth.magic_redeem` | Email me a code, and its mailed link (7.1) | none: browser_transport | `POST /auth/magic-link`, `POST /auth/magic-link/redeem` | none: browser_transport | AM, CAPS |
| `auth.reset_request`, `auth.reset_confirm` | Forgot password, and its mailed link (7.1) | none: browser_transport | `POST /auth/password-reset`, `POST /auth/password-reset/confirm` | none: browser_transport | AM, CAPS |
| `auth.password_set` | Set a password from an invite (7.1) | none: browser_transport | `POST /auth/password` | none: browser_transport | AM, CAPS. Change password in settings (7.14) sends a reset link (`auth.reset_request`): a change with the current password stays in the memory platform (35 B5) |
| `auth.logout` | Sign out | `auth logout` | `DELETE /auth/session` | none: administration | AM, CAPS |
| `auth.whoami` | Account menu, profile (7.14) | `auth whoami` | `GET /me` | none: administration | AM, CAPS |
| none in 20 | Sessions list, Sign out a session, Sign out everywhere else | none in 20 | none in 20 | none: administration | Not in the first build: Wave 10, after a memory-platform route (35 B1). The page has Sign out only |
| `workspaces.list` | Workspace switcher (7.2) | `workspaces list` | `GET /workspaces` | none: administration; every tool takes `workspace_id` | AM (its tool `list_workspaces`), CAPS |
| `workspaces.create` | Create a team (7.2) | `workspaces create NAME` | `POST /workspaces` | none: administration | AM, CAPS |
| none in 20 | Transfer ownership, Delete the workspace: a link to the memory Workbench (7.11, 7.14) | none in 20; they stay in `am` | none in 20 | none: administration | AM; no AD capability by design (35 B2) |
| `members.list`, `members.add`, `members.remove` | Members table, Add a member, Remove member, Leave the workspace (7.11) | `members list`, `members add USER [--role owner or member]`, `members remove USER [--yes]` (your own id: leave) | `GET` and `POST /w/{ws}/members`, `DELETE /w/{ws}/members/{user_id}` | none: administration | AM, CAPS. Leave is `members.remove` with your own id, sent to AM's `members/me` (35 B3) |
| none in 20 | Change role: a link to the memory Workbench (7.11) | none in 20; it stays in `am` | none in 20 | none: administration | AM; no AD capability by design (35 B2) |
| `invites.create`, `invites.list`, `invites.revoke` | Invite people, Resend, Invites tab, Revoke (7.11) | `invites create USER [--role R]`, `invites list`, `invites revoke INVITE [--yes]` | `POST` and `GET /w/{ws}/invites`, `DELETE /w/{ws}/invites/{invite_id}` | none: administration | AM, CAPS. Resend is Revoke then Invite. The list of invites sent to me waits for Wave 10 (35 B4): `invites.list` reads one workspace |
| `invites.accept` | Accept (7.2, 7.12) | `invites accept INVITE` | `POST /invites/{invite_id}/accept` | none: administration | AM, CAPS |
| none in 20 | Decline an invite | none in 20 | none in 20 | none: administration | Not in the first build: Wave 10; an unused invite expires (35 B4) |
| `keys.list`, `keys.create`, `keys.revoke` | Access keys page (7.13) | `keys list`, `keys create --label L [--pin] [--expires-days N]`, `keys revoke KEY [--yes]` | `GET` and `POST /keys`, `DELETE /keys/{key_id}` | none: secret_in_or_out | AM, CAPS; expiry and the password check need plan row 2.4 in the memory platform |
| none in 20 | Rotate: a link to the memory Workbench (7.13) | none in 20; `keys rotate` stays in `am` | none in 20 | none: secret_in_or_out | AM; no AD capability by design (35 B2) |
| `seat_tokens.create`, `seat_tokens.list`, `seat_tokens.revoke` | The seat token shown once when a connected agent is registered; the agent page lists its tokens, makes a new one and revokes one (7.10) | `agents token create NAME`, `agents token list NAME`, `agents token revoke NAME TOKEN [--yes]` | `POST` and `GET /w/{ws}/agents/{id}/tokens`, `DELETE /w/{ws}/agents/{id}/tokens/{token_id}` | none: secret_in_or_out | CAPS |

Debates, the room, the report. `{d}` stands for `/w/{ws}/debates/{debate_id}`.

| Capability | UI action | CLI | HTTP | MCP | Today |
|---|---|---|---|---|---|
| `debates.list` | Debates list, filters, topic search, live cards, LIVE counter (7.3); Archive, the ended debates (7.8) | `debates list [--status S] [--mine] [--q TEXT] [--limit N] [--cursor C]` | `GET /w/{ws}/debates?status=&mine=&q=` | `debate_list` | CAPS; `q` (35 B6, row 6.0); `outcome` per row in Wave 7 |
| `debates.create` | New debate, Use the default three (7.4) | `debates create TOPIC --seat NAME:STANCE:KIND[:AGENT_OR_MODEL] ... [--judge KIND] [--start]` | `POST /w/{ws}/debates` | `debate_create` | CAPS |
| `debates.create`, from another | Duplicate as a draft (7.3); Start a follow-up (7.6, 7.7) | `debates create --from ID` | the same route with `from_debate_id` | `debate_create` | Wave 8 (35 B7). No `carry` field: the ticked items go into the brief, and the follow-up recalls the earlier result through memory |
| `debates.get` | Open a debate, topic drawer, review step (7.4, 7.5) | `debates show ID` | `GET {d}` | `debate_get` | CAPS |
| `debates.update` | Edit topic, brief, seats, protocol, while a draft (7.4) | `debates update ID [...]` | `PATCH {d}` | `debate_update` | CAPS |
| `debates.start` | Start the debate (7.4) | `debates start ID` | `POST {d}/start` | `debate_start` | CAPS |
| `debates.pause`, `debates.resume`, `debates.stop` | Pause, Resume with a note, Stop (7.5) | `debates pause ID [-m NOTE]`, `debates resume ID [-m NOTE]`, `debates stop ID [-m NOTE]` | `POST {d}/pause`, `/resume`, `/stop` | `debate_pause`, `debate_resume`, `debate_stop` | CAPS; they replace the global `/api/control/*` routes |
| `debates.delete` | Delete, Delete the draft (7.3, 7.4) | `debates delete ID [--yes]` | `DELETE {d}` | none: administration | CAPS |
| export (not a capability) | Export Markdown or JSON, Export so far (7.5, 7.6) | `debates export ID [--format json or md] [-o PATH]` | none | none | a composition of `debates.get`, `events.list`, `result.get` and `ledger.get` (ruling F75; the HTTP route and `debate_export` named here before 2026-11-24 are out); the web app composes the same reads; JSON export exists in the GUI today |
| `events.list` | The room's stream, late join, the Transcript tab (7.5, 7.6) | `debates watch ID [--from SEQ]`; `debates events ID [--after SEQ] [--limit N] [--wait S]` | `GET {d}/events/stream` (server-sent events); `GET {d}/events?after_seq=&limit=&wait_s=` | `debate_events` (a long poll, because an MCP call returns once) | CAPS |
| presence (not a capability) | People tab, HERE count (7.5) | printed by `debates watch` | the `presence` frame on the stream | none: a frame of the stream, with no `seq` | [10-target-architecture.md](10-target-architecture.md), section 4 |
| `interventions.post` | Send a comment, a question or a flag; Ask about this (7.5) | `debates say ID TEXT [--kind comment or question or flag] [--to SEAT]` | `POST {d}/interventions` | `debate_intervene` | CAPS; today only the GUI form and a Feishu mention |
| `seats.assign` | Assign a member, Take this seat, Leave the seat (7.4, 7.5) | `seats assign DEBATE SEAT [--user ID or --release]` | `PUT {d}/seats/{seat_id}/assignee` | `debate_seat_assign` | CAPS |
| `turns.next` | Start writing, for a human (7.5); a connected agent picking up its turn (7.10) | `turns next [--agent NAME or --debate ID --seat SEAT] [--wait S]`; the loop `seat --agent NAME --provider claude_code or codex [--once]` | `POST /w/{ws}/turns/next` | `debate_turn_next` | CAPS |
| `turns.submit` | Submit a speech (7.5) | `turns submit TURN --token T (--text TEXT or @FILE or -)` | `POST /w/{ws}/turns/{turn_id}/speech` | `debate_turn_submit` | CAPS |
| `turns.decline` | Pass (7.5) | `turns decline TURN --token T [--reason TEXT]` | `POST /w/{ws}/turns/{turn_id}/decline` | `debate_turn_decline` | CAPS |
| `ledger.get` | Claims tab, Questions tab, claim drawer (7.5, 7.6) | `ledger show ID` | `GET {d}/ledger` | `debate_ledger` | CAPS (Wave 7) |
| `result.get` | Report: verdict, positions, evidence, concessions, questions, blind spots, dissent, method (7.6); carried items (7.7) | `result show ID [--format json or md]` | `GET {d}/result` | `debate_result` | CAPS; `positions` (each seat's opening and final position) and `dissent` are keys of `debate-result/1` (Wave 7); `carried[]` arrives with `from_debate_id` in Wave 8 (35 B8) |
| `memory.publish` | Publish to memory (7.6, 7.9) | `memory publish ID [--include LIST]` | `POST {d}/memory-publication` | `debate_publish_memory` | CAPS (Wave 8) |
| memory recalled (not a capability) | Memory tab (7.5, 7.9) | in `debates watch` and `result show` | the `memory.recalled` event; `memory` in the result | in `debate_events` and `debate_result` | Wave 8; no preview before the start (35 B9) |
| `agents.list`, `agents.get` | Agents directory, seat picker, agent page (7.10, 7.4) | `agents list`, `agents show NAME` | `GET /w/{ws}/agents`, `GET /w/{ws}/agents/{id}` | `debate_agent_list`, `debate_agent_get` | CAPS |
| `agents.register` | Register a remote agent (7.10) | `agents register NAME --kind connected`, or `--kind a2a --card-url URL [--credential-stdin]` | `POST /w/{ws}/agents` | `debate_agent_register`, without the field `credential` (secret_in_or_out) | CAPS: `connected` in Wave 5, `a2a` in Wave 9 |
| `agents.check` | Check, Check all, Check now; Accept the changed card (7.10, 7.4) | `agents check NAME [--accept-card]` | `POST /w/{ws}/agents/{id}/check` | `debate_agent_check`, without the field `accept_card` (administration) | CAPS (Wave 9) |
| `agents.remove` | Remove (7.10) | `agents remove NAME [--yes]` | `DELETE /w/{ws}/agents/{id}` | none: administration | CAPS |
| `system.doctor` | Local products and runners (7.10), the Server block (7.14), seat readiness (7.4) | `doctor` | `GET /doctor` | `debate_doctor` | CAPS |
| `system.doctor` | The Feishu page's badge, Check again (7.15) | `doctor` | `GET /doctor` | `debate_doctor` | The report says only that the Feishu bridge is an API-client channel (F76): the page's one check reads `bridges.list`, an owner's (F65, F77), and no bridge setting is reported. In 20 Feishu is a client of the HTTP API, not a face |

Compositions (a client-side sequence of the rows above, with no logic of its own): the CLI's `run TOPIC` is `debates create --start`, `debates watch`, `memory publish`, `result show`; the CLI's `seat` is a loop of `turns next`, the local CLI and `turns submit`; the CLI's `debates export` is `debates get`, `events list`, `result get` and `ledger get` (ruling F75); the browser's "Start the debate" is `debates.start` followed by the stream.

Actions with no service operation, by design: theme, language, text size, follow, filters, panel choice, copy a link, print, drafts kept in the browser. They change only the local view. (A shortcuts dialog was listed here until 2026-11-24; it is out by F79.)

Parity gaps this review found, and the ruling of [35-frontend-open-points.md](35-frontend-open-points.md) on each (applied by plan row 6.0):

1. **Identity actions on these pages.** Transfer ownership, delete a workspace, change a role, rotate a key and a password change with the current password stay in the memory platform; the pages link there (B2, B5). Leave a workspace is `members.remove` with your own id (B3). Declining an invite and the list of invites sent to me wait for Wave 10 (B4).
2. **Sessions cannot be listed or revoked.** Wave 10, after the memory platform gains the route (B1). Until then the page has Sign out only.
3. **Fields the pages need.** `q` on `debates.list` (B6, built in row 6.0) and `outcome` (Wave 7); `from_debate_id` on `debates.create` and `carried[]` in the result (Wave 8, B7, B8); the archive is the debate list (B6); the Feishu status is read from `system.doctor` (Wave 10, B10); there is no recall preview (B9).
4. **The claim words.** The five ledger states are the words (A1); attacked and defended are sub-labels of `contested`, set by one rule (section 2.5, [31-frontend-tokens-and-rules.md](31-frontend-tokens-and-rules.md)), so the CLI, MCP and the UI print the same thing.
5. **Capabilities with a web face and no page action**: none. `members.add` is "Add a member" (7.11); `seat_tokens.list` and `seat_tokens.revoke` are on the agent page (7.10).
6. **A human seat for a person with no account** takes two steps (invite on Members, then assign). That is acceptable; a one-step "invite to this seat" would be a new capability.

### 10.4 Left out on purpose

- A node-and-edge board for the claim map. The thread is the claim map.
- Many runs of one debate, a run picker, and run-against-run comparison. A follow-up debate and the Lineage tab cover it.
- Interrupting a speech, skipping a speaker, adding a round, retrying a speech by hand.
- Editing the claim map by hand (merge, relink, override a status). If claim reading proves poor, hosts will need it; that is a later decision.
- Re-checking a link from the UI, and evidence added by the host as its own kind of message.
- Public links, guests who are not workspace members, and debates hidden from part of a workspace.
- A raise-hand queue, reactions, a "someone is typing" notice.
- A draggable panel divider and a custom find-in-stream.
- Language and theme stored on the account. They are per browser; a saved account language arrives in Wave 10 ([40-i18n.md](40-i18n.md), section 7).
- Workspace-level debate defaults, renaming a workspace, renaming an agent, an agent's health history.
- A sign-up page.
- An engine settings page (35 A7) and a speaker-order control (35 A5).
- Server-side PDF. Print covers it.
- Email or push notices when a debate ends.
- A Chinese webfont.
- A memory editor inside the debate app.
