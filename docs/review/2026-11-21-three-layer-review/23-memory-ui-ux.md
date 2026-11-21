# 23 · Memory Workbench look and flow

**Lens:** the Workbench, screen by screen
**Score:** **4.6 / 10**
**Bottom line:** The Workbench is a tidy, honest, bilingual admin page. It is not yet a place where a person can understand what agents learned. It already has the user, session and team layer that the debate product lacks, so it is the right base to build on. But it looks nothing like the reference design language, its memory view hides the evidence, it has no live channel between remote users, and it only starts when RAGFlow is built. No Critical finding: the documented path works when RAGFlow is built, and the memory-only guide itself says there is no web app.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Memory Workbench UI/UX (role: memory-ui-ux)

**Score: 4.6 / 10.** Tree: agents_memory @ 5677bdf (v0.3.1), `extensions/memory/web/`. I read all 1,906 lines of UI code, 20 Workbench screenshots and the reference screenshot. No RAGFlow was running, so document screens had no data. The Team screen and every dialog were not captured; those I judged from code only.

### Bottom line

The Workbench is a tidy, honest, bilingual admin page. It is not yet a place where a person can understand what agents learned. It already has the user, session and team layer that the debate product lacks, so it is the right base to build on. But it looks nothing like the reference language, its memory view hides the evidence, it has no live channel, and it only starts when RAGFlow is built.

### Is the owner's verdict true for this app?

- **No user, session or workspace management:** not true here. Sign-in, 8-hour sessions, personal and team workspaces, owner and member roles, invites and access keys all exist. What is missing is a screen to see or end your other sessions.
- **Remote users cannot look at the same thing:** true. The address is only `#/memory`. Workspace, tab and chosen investigation live in memory (MUI-05). Memory never refreshes.
- **No good design per page:** true. Every page is a heading, a select and one card, drawn by 65 lines of CSS.
- **CLI, MCP, API and front end should share logic:** half true. Memory and Annotations call the same named tools as MCP and the CLI through `/am/v1/tools/<name>`. That is the right pattern. But the UI uses 10 of 26 tools. A person cannot see provenance, search documents or manage prompt templates.

### What works

- Full English and Chinese: 176 keys in each file, none missing. Server errors carry a Chinese text.
- Light, dark and system themes from one token block. Text contrast passes (6.1:1 light, 7.5:1 dark).
- Destructive actions are careful: named confirm dialogs, focus starts on Cancel, type-the-name for team and dataset delete, a dry-run count before cleanup.
- Safe by construction: text only through `textContent`, strict CSP, session in an httpOnly cookie.
- Small: each screen is under 160 lines and the router is a table.

### Findings

| ID | Severity | Problem |
|---|---|---|
| MUI-01 | High | The investigation view shows no evidence: no source, quote or stance. 'Sources' prints the 'why' text. |
| MUI-02 | High | No RAGFlow build, no gateway, no Workbench. Annotations says 'try again shortly' forever. |
| MUI-03 | High | Two overlapping renders draw the page twice (`am-workspaces-zh-light.png`). |
| MUI-04 | High | Notes is cut at 20 rows with no total, author or thread. Delete shows on rows the server refuses. |
| MUI-05 | High | View state is not in the address; no live updates; no shareable link. |
| MUI-06 | Medium | The look is far from the reference; vanilla JS instead of Vue 3 and TypeScript. |
| MUI-07 | Medium | Error and danger are red colour only. They collapse into a red brand. |
| MUI-08 | Medium | Workspace has no fixed home; 'Open' silently leaves for RAGFlow; team controls are quiet. |
| MUI-09 | Medium | The one-time key panel is easy to lose; Copy is silent and fails over plain HTTP. |
| MUI-10 | Medium | Each action rebuilds the view; focus is lost; a 20-second refresh steals focus. |
| MUI-11 | Medium | At 390px the header takes a quarter of the screen. |
| MUI-12 | Medium | Field edges are 1.2:1 to 1.5:1; the search box has no visible label. |
| MUI-13 | Medium | Two primary blocks on Memory; bare empty states; uneven toasts. |
| MUI-14 | Low | Dates ignore the UI language; '1 members'; dark flash; guide has no pickers. |

### Can a person understand what an agent learned?

No. Notes is a raw table of the newest 20 rows. Investigations is a table of counts; a click adds three bullet lists under it. The engine stores source, quote, locator, stance and confidence for each claim, and it returns 'what matters now' and a truncation notice. The UI shows none of these. There is also no tool that lists all claims of one investigation, so the UI could not show them even if it tried. That read must be added to MCP, CLI and UI together.

### Could it host a Debates area?

**Helps:** accounts, sessions, teams and roles; pinned keys for agents; a route table where a new area is one line and one file; the `callTool` bridge that keeps UI and MCP on the same logic; i18n and theme already wired; the investigation model (findings, ruled out, provenance with stance) is a natural store for debate results.

**Blocks:** no event stream, only a 20-second poll on two screens; every change rebuilds the whole view, and two rebuilds can overlap (MUI-03); one 1120px column with no panes for transcript, speakers and evidence; vanilla JS with no build, against the house rule of Vue 3, TypeScript, Pinia and pnpm; the gateway will not start without a RAGFlow build; the main 'Open' button sends people into RAGFlow, which is a third look.

### Distance to the reference language

| Item | Reference | Workbench now |
|---|---|---|
| Corners | 0 | 12px cards, 8px fields, 999px chips |
| Borders | 2px | 1px, very faint |
| Shadow | hard 4px 4px 0 | none |
| Accent | gold | blue `#1d5bd6` / `#6ea8ff` |
| Type | Space Grotesk and Inter | system-ui |
| Labels | small uppercase | sentence case |
| Sign-in | centred card, wordmark, full-width button | left card, small right button |

Only the dark default and the flat card layout match. The good news: all colour goes through eight variables, so the token swap is cheap. Fonts must be self-hosted because the CSP is `default-src 'self'`.

**Red accent (contrast checked):**

| Token | Dark | Light |
|---|---|---|
| accent | `#FF5A45`, black text 6.8:1 | `#B3261A`, white text 6.5:1 |
| accentHover | `#D9412F`, black text 4.75:1 | `#8C1D14`, white text 9.1:1 |
| glow | accent at 20% | none |

Two reference colours need care when ported: the light link `#4A8A90` on `#F5F5F0` is 3.6:1, and textMuted is 3.7:1 dark and 3.2:1 light. Use them for large text only, or darken them.

**Errors and destructive actions.** The reference error `#EF4444` against the new accent is 1.22:1. They cannot be told apart. So error becomes a shape and a word, not a hue: an inverted block (white with black text on dark, near-black with white text on light), 2px border, alert icon, the word Error or 错误 first. A field error is a dashed 2px border with icon and text below. A destructive button is hollow with a dashed 2px border, a trash icon, verb plus object, and no hard shadow. It is filled only inside its confirm dialog, which has a striped header bar. Brand red then means only: main action, focus, selection.

**Stances.** Position first: support left, oppose right, neutral below. Shape second: support is a solid-border tag with an up arrow; oppose is an inverted filled tag with a down arrow; neutral is a dashed tag with a dash. The word is always written (支持 / 反对 / 中立). Colour last: teal, ink, grey. No green and no red. The same tags fit the memory stance values support, contradict and uncertain.

### Page by page

- **Sign in:** the order of choices is right. The card is left-aligned, the fields are faint, and the error is one thin red line.
- **Workspaces:** cards are clear, but 'Open' leaves the app, the title repeats, and the team path is hidden behind a grey button and a text link.
- **Annotations:** shows a false 'try again shortly' when documents are not set up. Position is typed as character offsets.
- **Memory:** two raw tables. No evidence, no totals, no next step in the empty state.
- **Access keys:** clear purpose line. The one-time key is fragile and there is no usage snippet.
- **Guide:** honest text, but a wall of it, with touching cards and no pickers.
- **Team and dialogs:** not captured. The code shows good delete safety and a weak role control.

### What this role would do first

Fix the overlapping-render bug in `app.js` first. It is about four lines and one test, and it puts duplicate pages on the documented path today. Next, write a one-page token spec: the red accent for both themes, the error and destructive rule, and the stance tags. Get the owner's yes on that page before any screen is rebuilt. Then build the investigation page with real evidence in the new Vue shell, because it is the one screen that proves the purpose of the whole system: a person can see what was claimed, what was ruled out, and on what evidence.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| MUI-01 | **[Correction]** High → Medium | The quoted lines exist (memory.js:70-73, 81-82) and the web code calls 10 of the 26 registered tools; get_provenance is never called. But the headline claim is false. The 'why' text the screen prints under 'Sources' is built from the real citations: I ran extensions/memory/recall_llm.py::_render_why and got 'Patent X is valid — support via doc-12: "claims a priority date of 2019"; contradict via doc-40: "prior art published 2018" \| ...'. Stance, source and quote are on the page. recall_select.py:374-386 puts contended findings first and sorts 'contradict' citations first, so the failure scenario (a contradicting source stays invisible) does not happen as written. The user guide promises only 'a summary of the sources' (docs/usage/workspaces-and-annotations.md:215-216), which is what the screen shows. What remains true: what_matters_now, budget.dropped and dates are not read, and evidence is one joined paragraph with no per-claim layout. That is design debt, not wrong behavior on the documented path. |
| MUI-02 | **[Correction]** High → Medium | Every quoted line exists: gateway/app.py:132-133 raises without ragflow/web/dist, annotations.js:18 puts RAGFLOW_UNCONFIGURED and WORKSPACE_PREPARING in the outage set, annotations.js:118 prints error.unavailable as a 'note', and am-annotations-en-light.txt shows 'The service is unavailable. Try again shortly.' The coordinator measured the start failure (R7). But the failure scenario is off the documented path. The memory-only guide says 'There is no RAGFlow, no Docker and no web app' (docs/usage/agent-memory-only.md:5), so it promises no browser view. The documented install (README step 3, platform_deploy.py up) builds the RAGFlow UI inside the image (docs/usage/platform-deployment.md:70-73), and the native run documents the build step and has 'check --native' report the missing dist (platform-deployment.md:61, 79-89). The Workbench is not out of reach without the gateway either: the platform serves /workbench itself (extensions/memory/web_api.py:62). What remains is misleading copy ('try again shortly' for a server where documents are not configured) in a setup the docs do not offer. That is a message and design gap, not a broken documented path. |
| MUI-03 | **[Correction]** High → Medium | The bug is real and I reproduced it. I loaded the real app.js and screens/workspaces.js under a stub DOM with 40 ms network calls, changed the language, then set the hash before the language request returned: the view went from 2 top-level nodes to 4, with 2 'screen-head' blocks. This matches am-workspaces-zh-light.txt, where the heading, Create team and the Personal workspace card appear twice. The cause is as stated: the ticket is checked once at app.js:79, then a normal render appends straight into the shared view after its own awaits (app.js:80-83, workspaces.js:62-69) and only the quiet path re-checks (app.js:84). No guard elsewhere and no JS test covers it. Severity does not hold at High: the trigger is two renders inside one network round trip (the capture script set the hash with no pause after the language select), both copies are true and working, and the next navigation clears it. The user can still do the task and is shown nothing false, so on the stated scale this is Medium. The 4-line fix is right. |
| MUI-04 | **[Correction]** High → Medium | The facts are right: memory.js:54 asks for limit 20 with no cursor, the table has four columns (memory.js:57-60) while the engine returns namespace, thread_id, tags and status (repo_memories.py:258-267), the tool allows up to 200 (server_tools_memory.py:81), and Delete is drawn on every row (memory.js:60, comment at :41). But this is the documented behavior, not a deviation from it. docs/usage/workspaces-and-annotations.md:209-213 says the Notes tab 'lists your notes from all threads, newest 20 first', that the search box matches any part of the text, and 'Rows do not show an author, so Delete… appears on every row; the server decides who may delete ... and shows its message if it refuses.' Older notes stay reachable through the search box (recall_memory contains), a refused delete loses no data, and in a personal workspace every row is the user's own. Missing total, paging, filters and author are design debt. |
| MUI-05 | **[Correction]** High → Medium | All quoted lines exist: memory.js:10 keeps tab, query and investigation in a module variable; annotations.js:9-10 does the same for document and dataset; ui.js:106 sets state.workspaceId and nothing stores it; app.js:14 is the only memory route; app.js:18-19 limits the 20 s refresh to Workspaces and Team. A grep of the web folder finds no EventSource or WebSocket. So the described gaps are real. They are missing features, not broken promises. The README describes the Workbench as 'sign-in, workspaces, teams' that opens RAGFlow pages (README.md:45, 53-54), and the user guide says the workspace select 'starts at your session's workspace' and that changing it does not change the session (docs/usage/workspaces-and-annotations.md:190-192). Neither document promises shareable links or live updates for Memory. Every task on the screen can still be done, and nothing false is shown; a reload or a click shows current data. Deep links and an event stream belong in the redesign as design debt. |
