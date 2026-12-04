# 30 · Frontend spec: overview, principles, information architecture

Parts: [30 overview and information architecture](30-frontend-spec.md) (sections 0, 1, 6) · [31 tokens and rules](31-frontend-tokens-and-rules.md) (2 to 5) · [32 core pages](32-frontend-pages-core.md) (7.0 to 7.6) · [33 more pages](33-frontend-pages-more.md) (7.7 to 7.16) · [34 components, live updates, accessibility, parity](34-frontend-components-live-parity.md) (8 to 10) · [tokens.css](tokens.css) · [contrast_check.py](contrast_check.py)

Status: one spec for build and review, proposed 2026-11-21. Section numbers run through all five parts, so "section 7.5" means the same everywhere.
Merged from two independent specs (one built around the live room, one around the result) by a design lead; the scores of both are below. The settled architecture ([README](README.md), [10](10-target-architecture.md)) breaks every tie on names and model; where a route, capability or error name here differs from [20-interfaces-and-parity.md](20-interfaces-and-parity.md), 20 wins. Claim states, blind-spot sources and result keys follow [11-discussion-protocol-and-remote-agents.md](11-discussion-protocol-and-remote-agents.md); language rules follow [40-i18n.md](40-i18n.md).
The reference design language is the in-house reimbursement app: square corners, 2px borders, hard offset shadows, Space Grotesk and Inter. Its gold accent is replaced by a family of reds.
Open points between these pages and the other design files, each with a ruling: [35-frontend-open-points.md](35-frontend-open-points.md). Plan row 6.0 applied rulings A1 to A13 and B1 to B10 to files 20 and 30 to 34 on 2026-11-22; a ruling is cited where it changed a page ("35 A2").
Every contrast ratio in section 2 ([31-frontend-tokens-and-rules.md](31-frontend-tokens-and-rules.md)) comes from [contrast_check.py](contrast_check.py): 188 gated checks, 0 failures.

## Scores of the two source specs

Scores are 0 to 10 and are my judgement after reading both specs in full.

| Criterion | room-first | result-first | Why |
|---|---|---|---|
| Fit to the owner's brief | 9 | 7.5 | Room-first answers the loudest complaints directly: one link per debate, presence, role-based controls, a seat for agents behind a home router. Result-first answers them too, but adds a left rail the reference language does not have and offers remote agents only by public endpoint. |
| Fit to the purpose (vetted understanding) | 7 | 9.5 | Result-first makes the report the product: a status for claims nobody attacked, "limited by", "would change if", dissent that is never hidden, follow-up on open questions, and labels that say what was checked. Room-first's result page is thinner and shows confidence as a percentage. |
| Multi-user and remote-agent readiness | 9 | 6.5 | Room-first specifies late join, two moderators acting at once, confirmed versus optimistic actions, reconnect, and a dial-in seat. It also designs for speeches that arrive whole, which is what the engine does. Result-first assumes streamed text and has no answer for an agent without a public address. |
| Buildability by a small team | 6 | 5.5 | Both are large. Room-first carries a node board, a draggable divider, find-in-stream and four extra moderator controls. Result-first is leaner per page and lists what it leaves out, but its best features rest on many runs per debate, claim ids stable across runs and streamed text, none of which the settled architecture has. |
| Bilingual and theme rigour | 8.5 | 9 | Both are strong. Room-first has the shared vocabulary table and per-block language rules. Result-first adds "every page four ways", string tolerance, time zones and translated CLI and MCP text. Result-first's light link, success and warning tokens fail on two backgrounds its script did not test (section 2.6). |
| Accessibility | 8 | 8 | Room-first: WCAG 2.2 AA target, texture as well as colour for stance, no fading for state. Result-first: an automated axe gate, reasons on disabled controls, reflow at 320px, a violet error that stays far from red for every kind of colour vision. Room-first's pink error sits close to its coral red text; result-first dims disabled controls to 50 percent. |
| Total (of 60) | 47.5 | 46 | |

Base: **room-first**. Reason: its interaction model (one URL, roles, confirmed controls, whole speeches with a visible preparing state, dial-in seats) matches both the owner's brief and the engine as it is designed. Grafted from result-first: where a finished debate lands, the whole report page, honest status wording, the "untested" idea, thread-only claim map, violet error, ink focus ring, the red budget, the registry parity rule, and the list of things left out.

## 0. What this replaces, what was verified, and how the two specs were merged

### 0.1 The owner's verdict, checked

Both designers and both audits ([debate UI audit](../../../review/2026-11-21-three-layer-review/22-debate-ui-ux.md), [memory UI audit](../../../review/2026-11-21-three-layer-review/23-memory-ui-ux.md)) confirm every point. The debate GUI scored 3.0 of 10 and the memory Workbench 4.6 of 10.

| Owner's point | What the audits and screens show |
|---|---|
| Interaction logic is wrong | A debate lives in one browser session and has no URL. A second browser sees an idle page. A refresh cuts the owner off from their own running debate (DUI-02). |
| No users, sessions, workspaces | None in the debate GUI. The memory platform already has accounts, sessions, personal and team workspaces, invites, roles and access keys. |
| No channel between remote agents | One CLI is chosen for the whole debate. There is no seat for an agent that runs somewhere else. |
| No page design | Configure is one long form. Live is a flat list of paragraphs with no reply links (DUI-04). The result is a transcript plus one paragraph, and "Summary" opens raw JSON (DUI-03). |
| Appearance | Stock Streamlit, emoji as icons, a raw enum (`AgentStance.SUPPORT`) printed in green, coloured dots for link status, no theme switch, half-translated Chinese screens (DUI-08, DUI-09, DUI-13). The Workbench has a blue accent, round corners and errors marked by red alone (MUI-06, MUI-07). |
| No parity | The CLI runs one debate in a terminal. There is no MCP server in the debate package. The HTTP control routes act on a debate no entry point runs. |

### 0.2 What must not be repeated (from the audits)

1. A primary action that cannot work while a banner says "ready" (DUI-01). A disabled control always says why.
2. State that lives in a browser session or in memory only. Workspace, debate, tab and selected claim are in the address (DUI-02, MUI-05).
3. A send button that destroys the speech in progress (DUI-06). No intervention interrupts a speech.
4. A waiting state of one line for five minutes (DUI-07). The speaker, the phase and the clock are always on screen.
5. Raw program text on screen: enum names, JSON, `$` read as math, engine words such as "CLI Model" (DUI-05, DUI-13).
6. Meaning carried by colour alone: red errors, green and red stance, coloured dots (DUI-08, MUI-07).
7. A provider, model or API key field for a language model (golden rule 1 of the repository).
8. A page that re-renders whole and steals focus, or renders twice (MUI-03, MUI-10).
9. A secret shown in a panel that a click can lose (MUI-09). A new key appears once, in a dialog that closes only on "I saved it".
10. A list cut at a fixed number with no total and no paging (MUI-04, DUI-12).
11. A header that takes four rows at 390px (MUI-11, DUI-10).

### 0.3 What must survive

Topic and decision brief with a worked example and a privacy note; rounds and the stages that follow from them, early stop; a default trio or custom seats with name, stance, role and fixed rules; web research on or off; a speech time limit; the estimate of speeches and time before start; pause, resume, stop; messages to all or to one seat; per-source link status with the wording "URL responded, not fact-checked"; the line that a conclusion is model analysis, not fact; JSON export; memory recall shown to the reader; Feishu status and setup steps; English and Chinese.

### 0.4 What I verified, and what I did not

- I ran `python3 -I contrast_check.py` on the adopted tokens: 188 gated checks, 0 failures (section 2.6).
- I measured pairs the two source scripts skipped. They decided four rulings in 0.5.
- I read the route decorators in `AM/extensions/platform/app_routes_*.py`. Sign-in, magic link, password reset and change, `GET /me`, teams, members, transfer, invites (by email or id), and keys exist. There is no self-service sign-up route, no route that lists sessions, and no `PATCH /me`. I did not call any route.
- I read the settled architecture. Where [20-interfaces-and-parity.md](20-interfaces-and-parity.md) names a capability, route, CLI command or MCP tool, section 10 ([34-frontend-components-live-parity.md](34-frontend-components-live-parity.md)) uses that name. None of it is built yet.
- Not done: no screen was rendered, no server was started, no CLI was run, and no token was tested with real users. The colour-vision numbers are a simulation.

### 0.5 Conflicts between the two specs, and the ruling on each

| # | Topic | room-first | result-first | Ruling | Reason |
|---|---|---|---|---|---|
| 1 | Where a debate link lands | Always the room | The report when finished, else the room, else setup | One URL per debate that resolves by status: setup, room, report | A late reader wants the outcome; a live viewer wants the room; one link serves both. |
| 2 | Runs | Many runs, a run picker | Many runs, compare and re-run | One run per debate; a follow-up is a new debate linked to its parent | The settled store has one event log per debate; lineage keeps the benefit without a second object. |
| 3 | Navigation | Top app bar | App bar plus left rail | Top app bar only | The reference language defines an app bar, and the room needs the width. |
| 4 | Room layout | Stream plus a tabbed side panel | Three fixed columns | Stream plus tabbed panel | It collapses cleanly to a drawer and to one column at 390px. |
| 5 | Side panel contents | Claims, Evidence, People, Memory | Claim map, people, evidence, open questions, "Report so far" drawer | Claims, Evidence, Questions, People, Memory; no drawer | The tabs carry the report's section names and components, so a second copy of the report is not needed. |
| 6 | Claim map | Thread plus node board | Thread only | Thread only | A thread reads at 390px, reads aloud, prints and costs one component. |
| 7 | Claim status words | Standing, contested, fallen, conceded | Adds untested | The five ledger states: open, contested (sub-labels attacked and defended, from who replied last), conceded, agreed, unanswered (35 A1) | The words name the ledger rule that ran, not an outcome nobody judged. |
| 8 | Confidence | Five segments and a percentage | Three segments and a word | Three squares and a word | A judge model's 0.72 is not a measured probability. |
| 9 | Error hue | Orchid pink, with a tinted fill | Violet, no fill | Violet, no fill | Pink is 29 delta E from the coral red text; violet is 51. The two tinted fills are 10 apart (dark) and 7 (light). |
| 10 | Focus ring | Teal | White on dark, black on light | Ink ring, 2px, 2px gap | Teal on the red button is 1.92:1; ink is the strongest ring on every surface. |
| 11 | Stance glyph | Triangles up and down, diamond | Square plus, minus, equal | Texture tiles: solid, hatched, double line | Triangles read as dropdown carets and plus reads as "add"; texture has no good-or-bad meaning. |
| 12 | Stance label | PRO, CON | FOR, AGAINST | SUPPORT, OPPOSE, NEUTRAL (支持, 反对, 中立; the glossary of [40](40-i18n.md) section 8, 35 A2) | "CON" sits beside CONTESTED, CONCEDED, CONFIDENCE and CONNECTED on the same screen. |
| 13 | Neutral rail | Left edge, hollow | Top edge, solid | Top edge, double line | Position then separates all three stances. |
| 14 | The one glow | LIVE badge, plus a red hard shadow | The now-speaking block | The now-speaking block; no red shadow | One glow, as in the reference; the red shadow token is dropped. |
| 15 | textSecondary | Lightened in dark, darkened in light | Reference values | Reference values | It passes as given; only failing tokens change. |
| 16 | Light link, success, warning | #2C6B71, #0F6B31, #8A4A00 | #2F6F75, #15803D, #B45309 | room-first values | The result-first values fall to 4.34, 3.79 and 3.79 on bgTertiary. |
| 17 | Dark support blue | #5AA9FF | #6CB6FF | #99CCFF | Either one is under 20 delta E from the dark violet error for red-green deficiency; #99CCFF is 31. |
| 18 | Selection wash, dark | #2B0A0D | #3D0F12 | #3D0F12 | Slightly more visible; text on it still passes. |
| 19 | CSS variables and theme switch | Bare names, `data-theme` | `--ad-*`, `data-theme` | `--ds-*`, class `dark` on `html` | The brief fixes the selectors; the Workbench will share the file; Tailwind 4 owns bare names such as `--font-mono`. |
| 20 | Hairlines | 1px between rows | 2px everywhere | 2px everywhere | The reference has one border weight. |
| 21 | Where language and theme are stored | Account first | Browser first, account as seed | Browser only: the cookie `ad_ui_language` for language, local storage for theme | The platform has no account preference field today; a per-browser choice needs no new route. A saved account language arrives in Wave 10 ([40-i18n.md](40-i18n.md), sections 2.1 and 7). |
| 22 | Locale files | One file per locale | One JSON per locale per area | One flat file per locale: `web/src/locales/en.json`, `zh.json` | Settled in [40-i18n.md](40-i18n.md), section 3, after this merge first chose per area. Key prefixes still group the keys by area. Dated 2026-11-27: as built, the catalogues are five files by area per language on the web and three on the server, merged where they are read and split under the 500-line rule (`0b889df`, `c87f397`). |
| 23 | Disabled controls | textMuted label, no shadow | 50 percent opacity | textMuted label, no shadow | Half opacity takes text under 4.5:1. |
| 24 | Screen-reader stream | Log is silent; toggle to read speeches | Log is polite, one line per speech | Log is silent; one status line per finished speech | One sentence per speech informs without reading five paragraphs aloud. |
| 25 | Remote agents | Endpoint or dial-in connector, by access key | Endpoint only; owners may allow private hosts | Endpoint (A2A) or connected seat, by a seat token | A laptop has no public address; a seat process must never hold a member's key. |
| 26 | Sending a message to the room | Note, question, redirect, challenge; "interrupt now" | Question, redirect, evidence; "interrupt" checkbox | Comment, question, flag a blind spot; nothing interrupts | These are the three kinds the service has; an interruption throws work away (DUI-06). |
| 27 | Host controls | Pause, resume, stop, skip, add round, retry, edit protocol | Pause, resume, stop | Pause, resume, stop | The other four are not capabilities; the engine retries a failed speech itself. |
| 28 | Who hosts | An editable moderator list | Owner, creator, seated moderators | The creator and the workspace owners: the host (房主). "Moderator" names only the engine's role (35 A2) | Roles are derived per request; there is nothing to edit. |
| 29 | Who may open a debate | "Workspace" or "seats only" | Every member | Every member | The workspace is the access boundary; a private debate belongs in its own team. |
| 30 | Lobby | A READY status and a lobby view | A draft opens setup | The review step is the lobby | One fewer status and one fewer page. |
| 31 | Memory writes | Written when a run ends; retract per item | Written by rule; retract and retry | The host publishes with one button | A person decides what enters memory; nothing holds a credential to do it on a timer. |
| 32 | Workspace memory page | Reads and retracts | Full list with search | What each debate recalled and published, with a link to the Workbench | The Workbench is the memory editor; a second one would drift. |
| 33 | Account creation | A sign-up page | A sign-up page, flagged as an open question | No sign-up page; people join by invite | The platform has no sign-up route, and an invite by email creates the account. |
| 34 | Access keys page | `/account/keys` | `/w/:ws/keys` | `/account/keys` | A key belongs to a person and is pinned to a workspace when it is made. |
| 35 | CLI | One binary, singular nouns | Two binaries (`am`, `agents-debate`), plural nouns | One binary, `agents-debate <plural noun> <verb>` | The owner asked for one CLI that does what the front end does. |
| 36 | MCP tool names | `debate_list` | `list_debates` | `debate_<noun>_<verb>` | The settled list uses the prefix, so two servers in one client do not collide. |
| 37 | HTTP paths | `/ad/v1/runs/{run}/...` | `/workspaces/{ws}/runs/{r}/...` | `/ad/v1/w/{ws}/debates/{debate_id}/...` | The settled paths; the workspace must be known before any row is read. |
| 38 | Extras | Re-check a link, rename an agent, health history, typing notice, workspace debate defaults | Re-check all links, add evidence, raise hand, allowed private hosts, workspace debate defaults | All left out of this version | None is a capability today, and none blocks a debate. |
| 39 | 404 versus no access | Same page for outsiders | Says who deleted a debate | Same page for outsiders; the deletion line only for members | A stranger must not learn that a private debate exists. |
| 40 | Toasts | Bottom right | Top right | Top right, under the app bar | The composer and Send are at the bottom of the room. |
| 41 | Slow loading | Error after 10 s | "Still loading" and Retry after 10 s | "Still loading" and Retry | A slow answer is not an error. |
| 42 | Control height | 44 | 40, 48 at 390px | 40; 44 at 768px and below | Dense enough for tables on a desktop, large enough for a thumb. |
| 43 | Icon line ends | butt | square | butt | Square caps lengthen every stroke by 1px and close gaps in some icons. |
| 44 | Stopped-early icon | `square` | `octagon-pause` | `square` | The octagon is reserved for errors. |

### 0.6 What ships when

The frontend is Wave 6 of [the plan](../2026-11-21-three-layer-rescue.md), rows 6.0 to 6.5. Row 6.0 comes first: this spec and the token sheet are agreed with the owner before a screen is built. Pages arrive as their capabilities do; the wave of each capability is in [20-interfaces-and-parity.md](20-interfaces-and-parity.md), section 3.2. A tab whose data source is not built is not rendered; there are no dead tabs.

| Slice | Needs | Plan rows | Pages and parts |
|---|---|---|---|
| 1 Shell | Wave 4 (service layer) | 6.1, 6.2, settings from 6.4 | Tokens, app bar, sign-in, the mailed-link pages, workspaces, debates list with topic search and paging, archive (the same list, ended debates), new-debate flow, members, invites, access keys, settings, not found |
| 2 Room | Wave 5 (runner, events, turns, seat tokens) | 6.3, 6.4, then 6.5 | Room: stream, now-speaking strip, people, controls, messages, human seat. Report: transcript, evidence, method, export. Agents directory: connected agents and seat tokens. Streamlit is deleted in the commit where the two-browser test passes |
| 3 Argument | Wave 7 (claim ledger, result document) | 7.5, and the ledger panel of 6.3 | Claims and Questions tabs, catch-up card, verdict, positions, claim map, blind spots, dissent |
| 4 Memory and remote | Waves 8 and 9 | the web side of 8.2, 8.3 and 9.1 | Memory tab and publish, workspace memory page, endpoint (A2A) agents in the agents directory |
| 5 Reach | Waves 8 and 10 (section 10.3) | the web side of 8.x for `from_debate_id`; 10.1 for Feishu | Duplicate, follow-up and lineage (Wave 8, 35 B7); Feishu page from `system.doctor` (Wave 10, B10; since F76 its one check reads `bridges.list`, and `system.doctor` reports no bridge setting); sessions list and invite decline (Wave 10, B1, B4) |

Stack (house rules): Vue 3 with TypeScript, Vite, Pinia (always destructured with `storeToRefs`), vue-router, vue-i18n, pnpm, in `web/`. Tailwind reads the tokens of section 2 as CSS custom properties. Dialog, select, tabs, toast and tooltip behaviour comes from Reka UI (headless, so it does not fight square corners and hard shadows). No styled component kit. API types are generated from `/openapi.json`; `fetch` is allowed only in `web/src/api/`, which is also where snake_case becomes camelCase.

## 1. Design principles

1. **One link, one debate.** A debate has one URL. It opens the setup while the debate is a draft, the room while it runs, and the report once it has ended. Anyone in the workspace who opens it sees the same state within two seconds.
2. **The speaker is never a mystery.** At every moment of a live debate the room shows who has the turn, their side, what they are doing and for how long, without scrolling.
3. **An argument is a structure, not a scroll.** Every claim shows who attacked it and what happened next, one click from the speech that made it. The room's Claims, Evidence and Questions tabs are the unfinished form of the report sections with the same names.
4. **Never colour alone.** Stance, participant kind, debate status, claim status, link status and errors each carry a shape or icon and a text label. Every page passes a greyscale screenshot test.
5. **Red means brand, action or live. It never means wrong.** Errors and destructive actions use the violet `error` token, an octagon icon and the word "Error".
6. **Say what was checked.** A status names the check that ran ("URL responded, not fact-checked", "Contested, defended: attacked and answered by its owner"). No label, icon or colour asserts that a claim is true.
7. **Confirmed beats fast.** Pause, resume and stop change on screen only when the server's event arrives, and the screen names who did it.
8. **One operation, four clients.** Every action on screen is a named service operation with a CLI command, an HTTP route and an MCP tool in section 10, or a recorded reason why not.
9. **Every page, four ways.** A page is done when it has been built and reviewed in English and Chinese, in light and dark, at 390px and 1440px.

## 6. Information architecture

### 6.1 Product model, and where it changes

The working model is adopted. Seven changes, each with its reason:

1. **Identity is not rebuilt.** Accounts, sessions, workspaces, invites, roles and access keys are the memory platform's. The debate app signs in against them and one access key works for both products. Reason: a second user table for one team would be the next "three products, three looks".
2. **One run per debate.** A debate is run once. Going again is a **follow-up debate**: a new debate that records its parent and the items carried over (open questions, open and unanswered claims). Reason: the settled store keeps one event log per debate; lineage gives "re-run on what is still open" without a run object, a run picker and a run segment in every URL. This is the largest change to the working model and is item 1 of "Decisions the owner should confirm" below.
3. **Two role layers, both derived, neither edited.** Workspace roles are owner and member. In a debate: the creator and every workspace owner are the **host** (房主); a member assigned to a human seat is a **debater**; every other member is an **observer**. (The service's roles are `host`, `seat_holder` and `participant`: a debater is a seat holder, an observer is a participant.) "Moderator" (主持人) names only the engine's role that keeps order, never a person (35 A2).
4. **Every member of the workspace may open every debate in it.** There are no guest links and no public links. Reason: the workspace is the access boundary the database enforces.
5. **A remote agent joins in one of two ways.** *Endpoint*: the service calls the agent's public A2A 1.0 URL; only an owner may register one, because debate text leaves the workspace. *Connected*: the agent's own machine dials out to the service with a seat token and pulls its turns, so a laptop behind a home router can take a seat. A seat token works for turns only and is never a member's access key.
6. **A judge seat writes the synthesis.** It is a debater CLI with web research off, chosen in the protocol step. No language-model provider, model or key appears anywhere in the UI. With no judge, the report has every computed section and says "No synthesis was written".
7. **The host publishes to memory.** Recall into a debate is automatic and shown. Writing a finished debate's findings to memory is one button, pressed by a person; until then the report says "Not in memory yet".

Ids on screen come from the server and are the same in every client: claims are a seat letter and a counter (`A1`, `B2`); speeches are `S12`; sources are `[3]`; questions are `Q2`.

### 6.2 Route map

| Route | Page | Section |
|---|---|---|
| `/signin`, `/signin/code`, `/reset-password` | Account entry | 7.1 ([32-frontend-pages-core.md](32-frontend-pages-core.md)) |
| `/workbench#/auth/invite`, `/auth/reset`, `/auth/magic` | Landings for mailed links on the shared origin, the shapes the memory platform mails (README ruling B4; the token is removed from the address before any call) | 7.1 |
| `/invites/:inviteId` | Accept an invite | 7.12 ([33-frontend-pages-more.md](33-frontend-pages-more.md)) |
| `/` | Redirects to the last workspace, or `/w`, or `/signin` | |
| `/w` | Workspace switcher | 7.2 |
| `/w/:ws` | Workspace home: debates | 7.3 |
| `/w/:ws/debates/new`, `/w/:ws/debates/:id/setup/:step` | New-debate flow (`topic`, `roster`, `protocol`, `review`) | 7.4 |
| `/w/:ws/debates/:id` | The debate. Resolves by status: draft to setup, starting, live or paused to the room, ended to the report | 7.4 to 7.6 |
| `/w/:ws/debates/:id/room` | Debate room | 7.5 |
| `/w/:ws/debates/:id/report`, `/claims`, `/evidence`, `/transcript`, `/memory`, `/lineage` | Report and its tabs | 7.6, 7.7, 7.9 |
| `/w/:ws/archive` | Archive: the debate list of ended debates, searched by topic | 7.8 |
| `/w/:ws/memory` | Workspace memory | 7.9 |
| `/w/:ws/agents`, `/w/:ws/agents/:agentId` | Agents directory | 7.10 |
| `/w/:ws/members` | Members, roles, invites | 7.11 |
| `/w/:ws/integrations/feishu` | Feishu | 7.15 |
| `/w/:ws/settings` | Workspace settings | 7.14 |
| `/account/settings` | Personal settings and sign-out | 7.14 |
| `/account/keys` | Access keys and connection help | 7.13 |
| any unknown path, error boundary | Not found and error | 7.16 |

`:ws` is the workspace id. State that must survive a shared link is in the query string: `?view=claims|evidence|questions|people|memory` in the room, and `?claim=A1`, `?speech=12`, `?source=3`, `?question=2` in the room and the report. Opening `...?claim=A1` selects that claim and scrolls to the speech that made it. Filters on list pages are in the query string too.

### 6.3 Navigation model

A top app bar and no sidebar.

```
+--------------------------------------------------------------------------------------------------------+
| AGENTS DEBATE  [Yalotein Lab v]  DEBATES  ARCHIVE  MEMORY  AGENTS  MEMBERS    [LIVE 2]  EN|中  [th] [DW] |
+--------------------------------------------------------------------------------------------------------+
```

- App bar: 56 high, bgSecondary, 2px bottom border.
- Left: the wordmark (accent, Space Grotesk, uppercase) and the workspace switcher (a select with search).
- Centre: five destinations. The current one has a 4px accent bar under it and `aria-current="page"`.
- Right: the LIVE counter (live debates in this workspace; one opens its room, several open a list), the language switch, the theme switch, the account menu (Settings, Access keys, Workspace settings, Integrations, Sign out).
- Inside a room the app bar stays, above the room bar (7.5), and the room shows no bottom tab bar. (Until 2026-11-24 this line said the app bar is replaced by the room bar, with the back arrow as the only global control; ruling F82 keeps the app bar: it holds the language switch, the LIVE counter and the account menu, where every other page has them.)
- At 390px the app bar is one row: wordmark, LIVE counter, account menu. The destinations move to a bottom tab bar of six tabs (Debates, Archive, Memory, Agents, Members, Access keys; until 2026-11-26 this line named five, with a More tab that no design file specifies: ruling F96). Language and theme move into the account menu. The room hides the bottom tab bar and shows its own view switch.
- A "Skip to content" link is the first focusable element on every page.

### 6.4 Who sees what

Workspace layer:

| Capability | Owner | Member | Signed out |
|---|---|---|---|
| Open workspace home, archive, memory, agents directory | yes | yes | redirected to `/signin?next=` |
| Create a debate | yes | yes | no |
| Open any debate in the workspace | yes, as host | yes: host of their own, debater when seated, observer otherwise | no |
| Register a connected agent; test any agent | yes | yes | no |
| Register an endpoint (A2A) agent; accept a changed agent card | yes | no | no |
| Remove an agent | yes | only one they registered | no |
| Invite, add and remove members | yes | read-only list | no |
| Leave the workspace (`members.remove` with your own id, 35 B3) | yes, unless the last owner | yes | no |
| Change roles, transfer ownership, delete the workspace | in the memory Workbench, linked from the page (35 B2) | no | no |
| Workspace settings, Feishu integration | yes | read-only | no |
| Own access keys, sign out, personal settings | yes | yes | no |

Debate layer:

| Capability | Host | Debater (human seat) | Observer |
|---|---|---|---|
| Watch live; read claims, evidence, questions, people, memory | yes | yes | yes |
| Edit topic, brief, roster, protocol (draft only) | yes | no | no |
| Assign a member to a human seat; release a seat | yes | release their own seat | take a human seat that is still empty |
| Start, pause, resume, stop | yes | no | no |
| Send a comment, a question or a blind-spot flag | yes | only when the debate allows every member | only when the debate allows every member (`config.interventions`: `all`, the service default, or `hosts`; the create flow preselects hosts only) |
| Write and submit a speech on their turn; pass | when also seated | yes | no |
| Read and export the report | yes | yes | yes |
| Publish to memory; start a follow-up; delete the debate | yes | no | no |

Rule for controls: a control the role can never use is not rendered. A control the role can use but the current state forbids is rendered disabled, with the reason in a tooltip and in `aria-describedby`. The composer always states the viewer's role in words ("You are observing"), so nobody has to infer their rights from missing buttons.

## Decisions the owner should confirm

1. **One run per debate, with follow-up debates in place of re-runs.** This changes the working product model (6.1, change 2). The alternative, many runs per debate, adds a run object to the store, a run picker to the room and the report, and a run segment to every link.
2. **People join by invite; there is no sign-up page.** The memory platform has no sign-up route, and an invite by email already creates the account. The alternative is a new public sign-up route in the memory platform.
3. **The host publishes a finished debate to memory with one button.** Until then the report says "Not in memory yet". The alternative is automatic publishing, which needs a stored credential and takes the person out of the decision.
4. **Observers are read-only by default.** The service has two values, `config.interventions` `hosts` (only the host may comment, ask and flag) and `all` (every member). The service default is `all`; the create flow preselects `hosts` because the working model calls an observer read-only. There is no "hosts and debaters" value: a debater speaks in their turns.
5. **The token set and the two colour rulings: violet for errors, and stance by texture tile (solid, hatched, hollow) with the labels SUPPORT, OPPOSE, NEUTRAL (支持, 反对, 中立).** Both audits ask for the token page to be approved before any screen is built. `tokens.css` and section 2 are that page.
6. **One shell for both products, and the name on it.** The tokens are named `--ds-*` so the Memory Workbench can adopt them. Confirm whether the Workbench moves into this Vue shell or is only restyled, and confirm the wordmark "AGENTS DEBATE".
