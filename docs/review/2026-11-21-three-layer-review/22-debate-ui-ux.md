# 22 · Debate GUI look and flow

**Lens:** the Streamlit app, screen by screen
**Score:** **3.0 / 10**
**Bottom line:** The owner's verdict holds. The GUI is a one-person, one-browser-tab Streamlit tool: no sign-in, no workspace, no shared room, and a second person cannot even watch a running debate. When memory is on, the Start button cannot start anything. The result page is a transcript plus a paragraph, not a vetted understanding. The look is stock Streamlit with emoji icons and no red palette or theme control.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Debate GUI: UI/UX review (role: debate-ui-ux)

**Score: 3.0 / 10.** The owner's verdict holds. I read 34 screens (16 page captures and 18 frames of a real debate from the demo videos) and the code in `gui/app.py`, `gui/interventions.py` and `gui/auth_identity.py`. Three claims were also run as code, with no server started.

### What the GUI is today

A Streamlit app with five pages (Home, Configure, Live, Results, Feishu), made for one person in one browser tab. That person can start a debate, watch speeches land, interrupt, and read a text conclusion. There is no sign-in, account, workspace, room, member list or share link. The page code builds and runs the debate itself (`DebateOrchestrator(...)` at `gui/app.py:877`, `graph.invoke` at `:1036`) and keeps its own run list and its own archive writer. So the GUI is one more private implementation, not a client of logic shared with the CLI, API and MCP.

### The five questions

1. **What is the first decision, and is it first on screen?** The first decision is 'what question do I want vetted, and with whom'. It is not first. Home shows four equal cards that repeat the menu. On Configure the first control is 'Debater CLI', then a green banner, a timing note and, when memory is on, a yellow warning. Topic is the fifth item. Start is at the very bottom.
2. **What does Live show during a five-minute speech?** One line: 'Agent_1 is thinking…'. No clock, no time limit, no search activity, no partial text, no speaker queue. The four big numbers on top do not move. Two demo frames taken seconds apart are identical. The page looks frozen.
3. **Can the user tell who is attacking which claim?** No. Speeches are a flat list of long paragraphs. The only link is inside the prose ('Agent_1's ProgramBench result is encouraging, but…'). Stance shows as `AgentStance.OPPOSE`. Evidence tags are raw text such as '(R1 | evidence: URL)'. Every speech is labelled 'Opening · Round 1', even the rebuttals.
4. **Does the result page give a vetted understanding?** No. It is a transcript plus a paragraph. With the default setting (no flow-control LLM) the Conclusion is a template: topic, round count, and the first 140 characters of each agent's last speech. 'Summary' opens raw JSON. There is no claim map, no evidence table, no open questions, no blind spots and no dissent.
5. **What can a second person in another city do?** Open the address and start their own separate debate. They cannot see, join or speak in the running one. With the owner's link they get 'This debate is not available to the current browser session.' I ran the ownership function: the same tab attaches; a refreshed tab and a second browser both get nothing. The only group path is Feishu, which an admin sets up by editing `.env` and running a script.

### Findings, worst first

| ID | Severity | Problem | Where |
|---|---|---|---|
| DUI-01 | Critical | With memory on and no login proxy, Start cannot start any debate; the page has no memory switch and still says 'ready to debate' | `gui/app.py:849` |
| DUI-02 | High | A debate belongs to one browser session; no rooms, members or share; a refresh cuts the owner off and the result is not saved | `gui/app.py:668` |
| DUI-03 | High | Result is a transcript plus a paragraph; default conclusion is a template; summary is raw JSON | `gui/app.py:2220` |
| DUI-04 | High | Flat speech list; nothing shows who answers which claim | `gui/app.py:1813` |
| DUI-05 | High | Dollar prices are drawn as math and lose the '$' | `gui/app.py:1246` |
| DUI-06 | Medium | Send kills and discards the speech in progress without saying so; Stop has no confirmation | `gui/interventions.py:30` |
| DUI-07 | Medium | Waiting state is one line for up to five minutes | `gui/app.py:1877` |
| DUI-08 | Medium | No design system: stock Streamlit, emoji icons, cyan-indigo gradient, no red palette, no theme switch | `gui/app.py:2300` |
| DUI-09 | Medium | Chinese screens are half English; hard-coded labels; English-only engine text | `gui/app.py:1217` |
| DUI-10 | Medium | On a phone the sidebar covers 300 of 390 px on every load | `gui/app.py:52` |
| DUI-11 | Medium | Wrong order of decisions; prompt rules and an API key form shown to every user | `gui/app.py:1448` |
| DUI-12 | Medium | 2,793 past debates in one dropdown; no search; Home cards cannot be clicked | `gui/app.py:2128` |
| DUI-13 | Medium | Raw program text in the stream: 'AgentStance.SUPPORT', run-on moderator block | `gui/app.py:1238` |
| DUI-14 | Low | Mixed names for the same place, no title on Live, 404 probes on deep links | `gui/app.py:2472` |

**DUI-01 in one paragraph.** The Configure page shows a yellow warning when `AGENTS_MEMORY_DSN` is set. The warning says debates 'that request memory' will not start without a login proxy. But the GUI always requests memory when the DSN exists, and gives no way to say no. I ran the gate with the GUI's default config: it returns False with the DSN set and True without it. So the memory layer and the discussion layer cannot be used together from this GUI unless someone builds a proxy the repo does not ship.

**DUI-02 in one paragraph.** The code comments say other sessions 'spectate'. The ownership check says otherwise, and a test asserts it. A refresh gives the tab a new session id, so the owner loses the view and the Stop button while the debate keeps running. The archive is written only when an owning tab is polling, so that run's result is lost too.

### Look, themes and responsive

The look is stock Streamlit. Icons are emoji on every page, against the house rule. Stance uses three different icon sets in three places. Status is shown by coloured dots only. The title uses a cyan-to-indigo gradient that matches nothing; the red on the Start and Send buttons is Streamlit's default, not a chosen palette. `.streamlit/config.toml` holds one telemetry line and no theme. Dark mode follows the OS and reads well in the captures, but there is no switch in the app, and one CSS rule hides every dialog, which also hides Streamlit's own settings dialog. At 390 px the sidebar opens over the page.

The reference site is a Flutter app that opens on a sign-in screen. From outside I could read only its accent colour (a gold on white), not its inner pages. Two lessons still apply: identity comes first, and one quiet accent colour carries the brand. For this product that accent should be one red from a defined red scale, with status colours kept separate so 'error' and 'brand' do not look the same.

### Bilingual

The string table is good for page chrome. The gaps are in the content. On Chinese pages the moderator's opening, 'References:', the evidence tags, the stage on the result page and the whole fallback conclusion are English. On English pages the user's own interrupt is signed with the Chinese word for 'you'. The cause is the same each time: the engine or the page writes a finished sentence instead of passing data for the UI to phrase.

### What is good and should stay

The wording is honest: 'URL responded (not fact-checked)', 'overlap, not agreement', 'model-generated analysis, not verified fact'. Empty states say where to go next. The brief field has a worked example and a privacy note. Configure tells the user how many speeches and how much time to expect. Memory identity fails closed.

### What each page should be

- **Sign in.** Identity first. Language and theme switch here too.
- **Workspace home.** Live rooms, recent results, one main action: New debate, with the question box on it.
- **New debate.** Three steps: Question and brief; Participants (agents with readable names and roles, and invited people); Review and start (time estimate, memory on or off, one Start button always in view).
- **Room.** Speech stream with reply links; a claim board at the side; people present; a stage stepper with a clock; a fixed message box with 'add after this speech' and 'interrupt now'.
- **Result.** Answer and confidence; claim map; evidence table; open questions; blind spots; dissent; then the transcript. Share link and export.
- **Settings (admin).** Engine, memory, Feishu. No API key form.

All four surfaces (GUI, CLI, API, MCP) should call one room service, so a room started in one can be watched and joined from the others.

### What this role would do first

I would not restyle the current pages. First I would draw the five target pages above as wireframes, in both languages and both themes, with the red tokens, and agree them with the owner, because the page list fixes the object model (user, workspace, room, member, claim) that every other surface must share. In the same week I would ship three small fixes that stop harm today: escape '$' in speech text so prices are right, add a memory switch so Start works when the DSN is set, and set the sidebar to 'auto' so phones can read the page.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| DUI-01 | **[Correction]** Critical → High | The block is real. I ran it in the AD venv: a default DebateConfig has memory.enabled = None; bind_authenticated_memory_scope(cfg, {}, trusted_header='', identity_secret='', memory_dsn_configured=True) returns False, and True when the DSN flag is False. gui/app.py never touches config.memory (no 'MemoryConfig', 'memory=' or '.memory.' in the file), so the page cannot opt out, and the error at gui/app.py:856-859 is a hard-coded English string. tests/test_gui_memory_boundary.py passes (7). Coordinator R8 measured the same. Not Critical, for three reasons. (1) Memory is an optional add-on; without the variable the GUI starts debates normally, so the product is not unusable as documented. (2) The fail-closed rule is documented (docs/installation.md:74, docs/agents_memory_integration.md:25) and the page says it in both languages before the click: 'debates that request memory will not start if identity is missing' (gui/app.py:394, zh at :210). The green banner is about the CLI, and the yellow box under it is truthful. (3) The README step at README.md:168 writes the DSN to .env, but the Streamlit entry never loads .env: load_dotenv is called only in agents_debate/cli.py:406 and a __main__ block in feishu_longpoll_client.py:665, and a probe import of gui.app recorded 0 load_dotenv calls. So the README step alone does not trigger the block; it triggers when the variable is exported or supplied by the systemd EnvironmentFile (deploy/agents-debate.service.example:13). It stays High because a single-user GUI cannot use memory at all without a reverse proxy the repo does not ship, while README.md:174 promises 'the GUI shows what memory recalled'. |
| DUI-02 | CONFIRMED | Quoted line exists and does what is claimed. Executed against a bare import of gui.app: select_runtime_for_session with the owning session id returns the run; with a new session id and the same ?debate= run id it returns (None, None). The repo's own test asserts this (tests/test_gui_hardening.py:958, `select_runtime_for_session(runs, "refreshed", run_id="run-owner") == (None, None)`; 2 selection tests pass). The comments at gui/app.py:769-770 and :1000-1001 say other sessions spectate; the code denies them and shows 'runtime_unavailable' (:472, :1676-1677). The only guard is the trusted-proxy principal (:662-667), which is absent on the default path. Archive claim holds: debate_worker (:1020-1055) calls graph.invoke and sets runner.result but never exports; export_to_json is reached only via persist_runtime_archive from an owning UI session (:610, :1124) or the manual button (:2273). Severity holds because README.md:67 promises 'archive survives page refreshes' and the default path breaks that mid-debate. One limit: I did not run a browser, so 'refresh gives a new session id' rests on the code's own docstring (gui/app.py:526, 'A full browser refresh may create a new Streamlit session id') and the test above. The missing accounts and rooms part alone would be design debt; the refresh and spectate behavior is what makes it High. |
| DUI-03 | **[Correction]** High → Medium | The quoted lines exist (gui/app.py:2217-2221) and the default provider is '(none)' (:1556). The heuristic text is at agents_debate/nodes/judge_node.py:58, and coordinator R4 measured it. But this is a look-and-feel finding and it fails the High test: the user is not shown anything false and can still do the task. The template is labelled as a heuristic in its first line, README.md:87 documents it ('heuristic early-stop checks and a template conclusion'), and the page caption says the conclusion is 'not verified fact'. One part of the summary is overstated: the page does list evidence. gui/app.py:2254-2262 renders a Sources expander with a verification badge, title and URL per cited source. It is a list, not a table linked to claims. The missing claim map, open questions, blind spots and dissent sections are features the engine does not emit as data (the finding's own fix says 'engine output schema plus new page'), which is design debt. The no-synthesized-conclusion defect is an engine issue in the judge node, not a display issue. |
| DUI-04 | **[Correction]** High → Medium | Facts hold: gui/app.py:1813-1814 loops render_message over a flat list, and a grep for reply_to, claim_id, rebuts, in_reply and responds_to in agents_debate and gui finds nothing (target_agent exists only for human interrupts in message_gateway.py). Screen ad-demo-en-12.png matches the description. Severity does not hold. This is a missing feature, not wrong behavior: nothing on screen is false, each speech is shown complete with its speaker, stance, round and a Sources expander, and the user can follow the debate by reading it. The 'Opening · Round 1' label on round-1 replies is the engine's stage name for round 1, not a false statement. No document promises claim threading in the GUI. The fix needs a new speech schema ('large'), which is design debt by the scale. |
| DUI-05 | **[Correction]** High → Medium | The defect is real and proven. gui/app.py:1246 passes content straight to st.markdown; the same call is at :1217-1218, :1225, :1231, :2221 and :2250. gui/app.py contains zero '$' characters, so nothing escapes them, and no helper in agents_debate does either. The installed Streamlit 1.66.1 docstring for st.markdown says: 'LaTeX expressions, by wrapping them in "$" or "$$"'. Screens show it: ad-demo-en-08.png has 'standard prices of 3 per million input tokens and 15 per million output tokens' with the middle in a code-style font and no dollar signs; ad-demo-en-12.png has 'K3.1 Pro at 2/10 ... versus K3's 3/15' in math type. Downgraded because the summary's 'prices are wrong on screen' overstates it. The digits are correct in both screens; what is lost is the currency sign and the normal typography of the words between two prices. That is garbled, not false, and the reader can still do the task. It triggers only when a paragraph holds two or more '$', the archive and export keep the raw text, and the fix is about 8 lines. Not Low, because it corrupts the main transcript on the default path and a figure without its currency sign is ambiguous in a cost debate. |
