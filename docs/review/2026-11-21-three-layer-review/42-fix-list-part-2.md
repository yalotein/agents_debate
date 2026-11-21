# 42 · Fix list (part 2 of 2)

Every finding with its own fix, grouped by root cause, in plan order (waves 3 to 10 in this file). Paths: `AD/` = agents_debate, `AM/` = agents_memory. '(ruling)' marks a severity set by a [coordinator ruling](01-findings-register.md#coordinator-rulings).

Parts: [1](41-fix-list.md) · [2](42-fix-list-part-2.md)

## Wave 3 · One engine (AD)

### RC-10 · The GUI runs its own copy of the run loop and skips the lifecycle the tests prove

Severity High · AD · plan rows 3.4, 6.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DCQ-02 | High | `AD/gui/app.py:1036` | Let the GUI worker call `orchestrator.run_debate()` (give it an `output_dir` argument and wrap it in suppress_debate_content_output). Delete the copied initial-state and result code at gui/app.py:1022-1046. Add memory_client.close() to the run_debate finally block. | about +15 / -35 lines |
| DTR-02 | High | `AD/gui/app.py:1036` | Delete the copied loop. Make `debate_worker` call `orchestrator.run_debate()` inside `suppress_debate_content_output()`, add an `output_dir` argument to `run_debate()` for the per-user archive folder, and build `runner.result` from its return value plus `memory_recall_info`. Remove `finalize_worker_after_exception` and the stale comment at line 2437. Add one test that drives the GUI worker with fake agents and checks: topic in the memory title, third start refused, `_aborted` archive after a crash. | about 60 lines removed and 25 added in gui/app.py, 6 in orchestrator.py, about 50 test lines |

### RC-18 · One agent product per debate, not per debater; per-agent settings are dropped

Severity High · AD · plan rows 3.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ARCH-04 | High (ruling) | `AD/agents_debate/orchestrator.py:423` | Add `provider: Optional[str] = None` to AgentConfig and set `extra="forbid"` on it. In orchestrator.py:419-426 use `agent_config.provider or self.provider_type` and pass the agent's model when set. Probe readiness once per distinct provider. Filter provider_config keys per provider. Accept an optional fifth field (provider) in the CLI --agents value. | about 30 lines plus two tests |
| EXCH-02 | High (ruling) | `AD/agents_debate/orchestrator.py:423` | Add `provider: Optional[str] = None` and `provider_config: Optional[dict] = None` to AgentConfig; use `agent_config.provider or self.provider_type` and the merged config at orchestrator.py:423; run the readiness probe once per distinct provider; set extra='forbid' on AgentConfig so unknown keys fail loudly. | about 25 lines |
| USER-02 | High (ruling) | `AD/agents_debate/orchestrator.py:423` | Add provider: Optional[Literal["claude_code","codex"]] = None to AgentConfig. At orchestrator.py:423 use agent_config.provider or self.provider_type, and merge {"model": agent_config.model} into provider_config when set. Run the readiness check once per distinct provider. Add an optional fifth field to --agents and a per-agent select in the GUI. | about 40 lines plus 1 test |

### RC-26 · Only the GUI labels are bilingual: no debate language, hardcoded mixed-language system text, CLI and Feishu English or Chinese only

Severity Medium · AD · plan rows 3.6, 4.3, 10.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DUI-09 | Medium | `AD/gui/app.py:1217` | Move every visible string into the string table and add a test that fails on any Chinese or English literal passed to st.* outside it. Have the engine emit message kinds and data (topic, brief, participants, termination reason) and let each UI write the sentence in the user's language. Read the language selector value before building the nav. | medium |
| I18N-03 | Medium | `AD/agents_debate/prompts/provider_rules.py:11` | Add language: Literal['auto','en','zh'] = 'auto' to DebateConfig ('auto' means Chinese when the topic holds Chinese characters, else English). Append one rule to the debater rules: write every speech in that language. Expose it as a GUI select, a CLI flag --debate-lang and the env name DEBATE_LANGUAGE, and store it in the export JSON. | about 35 lines plus 2 tests |
| I18N-04 | Medium | `AD/agents_debate/nodes/moderator_node.py:203` | Add agents_debate/i18n.py with en and zh tables and tr(key, lang, **params). Route these roughly 20 strings through it using the debate language from I18N-03. Delete the two duplicate Chinese notice strings in feishu_longpoll_client.py:422 and 450 by calling the same keys. | about 120 lines |
| I18N-07 | Medium | `AD/agents_debate/cli.py:108` | Reuse the table from I18N-04. Add --lang with the am rule (flag, then AGENTS_DEBATE_LANG, then $LANG, else English) and route the strings in these three files through tr(). | about 150 lines, mostly moved text |
| I18N-08 | Medium | `AD/gui/app.py:700` | Read st.query_params.get('lang') before the browser locale and write it when the selector changes (the app already keeps ?debate= this way). Rename the two table keys to 'en' and 'zh' and make the fallback English in both repos. | about 15 lines plus test updates |
| I18N-09 | Medium | `AD/gui/app.py:1217` | Move these strings into the table and delete the second nav table. Extend tests/test_gui_localization_catalog.py with an AST check: no Chinese character outside the table, and no literal text as the first argument of an st.* render call. | about 40 lines plus 1 test |
| USER-11 | Medium | `AD/agents_debate/nodes/judge_node.py:58` | Add language: Literal["en","zh"] to DebateConfig. Set it from the GUI language, from --lang, then $LANG, the same rule am uses. Add one "Write in {language}" line to the debater and judge prompts. Put the fallback and CLI strings in a two-language dict. | about 80 lines |
| ARCH-12 | Low | `AD/agents_debate/core/config.py:85` | Add `language: Literal["en", "zh"] = "en"` to DebateConfig. Take the default role and the prompt rule text from a two-entry table keyed by it. | about 15 lines |
| DIFC-12 | Low | `AD/agents_debate/server/webhook_server.py:444` | Move the GUI catalog into agents_debate/locales/en.json and zh.json keyed by locale code, add one `t(key, lang)` helper, and use it for CLI prompts, command replies, the two Feishu interrupt strings and the default role. Select with --lang or AGENTS_DEBATE_LANG. | about 400 lines moved, about 40 new |
| I18N-12 | Low | `AD/CLAUDE.md:37` | Replace rule 4 in CLAUDE.md and AGENTS.md with: English is the source; README, install and the Feishu guide have a _zh mirror. Translate the 8 headings. Add a test that compares the heading count of each mirrored pair. | 2 rule lines, 8 headings, 1 test of about 10 lines; two translated guides are separate work |

### RC-30 · Dependencies: two unused core packages and one imported package that is not declared

Severity Medium · AD · plan rows 3.2

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DCQ-12 | Medium | `AD/pyproject.toml:28` | Drop langchain-openai and langchain-anthropic. Put `openai` and `anthropic` in a new optional extra `flow-llm` (they serve only the optional judge/moderator LLM). Move httpx to dev. Drop toml together with the structured-prompt stack. Relock. | about 8 lines in pyproject.toml plus uv.lock |

## Wave 4 · Tenant store, identity, one service layer, three generated faces (AD)

### RC-24 · No service layer: only the GUI can list or open a debate, no stable id, each surface builds its own config, no HTTP API and no MCP

Severity Medium · AD · plan rows 4.1, 4.3, 4.7

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DIFC-02 | Medium | `AD/gui/app.py:1976` | Move _read_archive_data, _scan_archived_debates, _archive_status and _load_archived_result from gui/app.py:1951-2100 into a new agents_debate/utils/archive.py with the output directory as an argument, and import them back into the GUI. Then add list and show as thin wrappers (see design proposals). | about 130 lines moved, about 15 new |
| DIFC-09 | Medium | `AD/agents_debate/cli.py:324` | Add `debate_id` (the existing thread_id, orchestrator.py:276) to the result, the archive metadata and get_status. Add a global --json flag that prints one JSON object {debate_id, status, conclusion, export_path, error} to stdout and sends all rich output to stderr. | about 30 lines |
| DIFC-10 | Medium | `AD/agents_debate/cli.py:182` | Add `--config FILE` (JSON or YAML) loaded with `DebateConfig.model_validate`, with flags overriding file values, and have the wizard, quick mode and the Feishu example all call one `build_config(...)` helper. Pydantic already does all validation. | about 30 lines added, about 40 deleted |

## Wave 5 · Runner, events, turns, live rooms (AD)

### RC-19 · There is no information exchange layer: no remote agent can join a debate, and the only A2A code is a private dialect with a test fixture as its peer

Severity High · both · plan rows 5.5, 6.4, 9.1, 9.2, 9.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ARCH-03 | High | `AM/extensions/testing/demo_agent/main.py:358` | Add A2AProvider(AgentProvider) in agents_debate: call_agent posts {action: 'debate_turn', params: {instruction, system_prompt}} to {base_url}/a2a/call with the X-Agent-API-Key, X-Caller-Agent and X-Request-ID headers and maps the reply to AgentResult. Register it in create_provider. Add readiness() to the base class with a default built on is_available(). Replace the fixed ask_opinion reply in the demo agent with a real debate_turn handler, and move the request and response models out of extensions/testing into one small shared contract. | about 150 lines plus tests |
| EXCH-01 | High | `AD/agents_debate/providers/__init__.py:31` | Add agents_debate/providers/a2a_provider.py: class A2AProvider(AgentProvider) whose call_agent does one httpx POST to {base_url}/a2a/call with X-Agent-API-Key, X-Caller-Agent, X-Request-ID, X-Trace-ID and body {agent_type, action, params:{instruction, system_prompt}, request_id}; HTTPS or loopback only, no redirects, 256 KiB cap, request id must be echoed; any failure returns AgentResult(success=False, error=...). Register it as "a2a" in the dict. One test against a real loopback stub server. | about +130 lines (provider 90, registry 1, test 40) |
| EXCH-03 | High (ruling) | `AM/extensions/testing/demo_agent/main.py:318` | Direction: Call the current contract what it is (a private 0.1 dialect) and keep it for the first remote debater. Add the public A2A agent card and message/send as a second dialect in the same client only when the first outside agent must connect. Expose peer_call as one MCP tool so agents, not only people, can reach peers. First check: Ask the owner which outside agents must join in the next release and check whether each one speaks the public A2A spec or only plain HTTP. | docs 10 lines now; MCP tool about 30 lines; public dialect about 120 lines later |
| MIFC-01 | High (ruling) | `AM/extensions/platform/a2a_web.py:1` | Add three rows to VERBS (peers.list, peers.skills, peers.call) and one small tool family that calls the existing _load_peers and peer_call functions in a2a_web.py. The registry then generates the am commands, the RPC routes and the Skill verbs with no extra code. | about 90 new lines plus 3 registry rows |
| EXCH-05 | Medium | `AM/extensions/testing/demo_agent/main.py:180` | Add one action `debate_turn` to the demo agent that takes {instruction, system_prompt}, uses the caller's system prompt and a 1,200 token cap, and fails with status failed when no model is configured (no canned fallback). Fix the docstring to the real start command. Delete the dead A2A_AGENT_ID, A2A_CONFIG_PATH and the unused A2A_API_KEY default (main.py:73, config/secrets.env.example:407-410, multi-agent-a2a.md:118-121). | about +30 / -12 lines |
| EXCH-11 | Medium | `AM/extensions/platform/a2a_web.py:230` | Catch httpx.TimeoutException before the general clause and return error_code peer_call_failed with reason 'timeout'. Raise the relay timeout above the peer's own (or pass the remaining seconds in a header). Strip the base URL before returning it at a2a_web.py:67 and :75. | about 14 lines |
| EXCH-12 | Low | `AM/extensions/testing/demo_agent/main.py:368` | Send X-Original-Caller on outbound calls and make ask_peer refuse when the original caller is not in the target's can_be_called_by list (the registry is already loaded). Low because this is the test fleet and the relay already guards it. | about 12 lines |

### RC-23 · A debate lives in process memory: no restart, no time limit, archives land in site-packages, the Docker image cannot run one

Severity Medium · AD · plan rows 5.1, 5.2, 5.4, 10.2

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-11 | Medium | `AD/agents_debate/orchestrator.py:191` | Append each accepted message as one JSON line to a file in the outputs folder at the moment it is accepted. Return success False when the final export fails. | about 15 lines |
| ARCH-09 | Medium | `AD/agents_debate/utils/export.py:47` | When the anchor directory has no pyproject.toml beside it (so it is not a source checkout), use Path.home() / ".agents_debate" / "outputs". Print the resolved path once at debate start. | about 5 lines plus one test |
| ARCH-10 | Medium | `AD/agents_debate/orchestrator.py:191` | Use SqliteSaver at orchestrator.py:191 with the file under the outputs directory. Add DebateOrchestrator.resume(thread_id) that calls graph.invoke(None, config), and a CLI entry `agents-debate resume <id>`. | about 40 lines plus the langgraph-checkpoint-sqlite dependency |
| DTR-07 | Medium | `AD/agents_debate/core/config.py:261` | Use the field or delete it: in `setup()` pass `config.timeout` as the provider `timeout` when `provider_config` does not set one. Add `max_duration_minutes` (default 180) to TerminationConfig and check it in ModeratorNode.__call__ next to the round check with the reason 'Time limit reached'. Add a `max_pause_seconds` argument to `wait_if_paused` that turns a forgotten pause into a stop. | about 25 source lines, about 25 test lines |
| DTR-09 | Medium | `AD/agents_debate/orchestrator.py:191` | Direction: First make every finished speech durable (append each message to a JSONL file next to the archive as it is committed), then decide on resume. A file per debate is enough; a database checkpoint store is only needed if resume is wanted. First check: Confirm with the owner whether resume is wanted or only 'do not lose what was said'. If only the second, an append in agent_node after each accepted speech (about 15 lines) closes the data-loss half without a new dependency. |  |

## Wave 6 · The Vue frontend (AD)

### RC-32 · The live and result pages show a transcript, not an argument: no claim links, no map of who answered whom, a paragraph as the result

Severity Medium · AD · plan rows 6.3, 7.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DUI-03 | Medium | `AD/gui/app.py:2220` | Make the result a structured page in this order: answer and confidence; claim map (claim, who raised it, who attacked it, status: stands / contested / dropped); evidence table (source, who cited it, URL check, which claims use it); open questions; blind spots; dissent; then the transcript. The engine must emit claims and links as data, not only prose. Remove the raw JSON expander. When no judge ran, say so in one plain line and still show the claim and evidence tables. | large (engine output schema plus new page) |
| DUI-04 | Medium | `AD/gui/app.py:1813` | Give each speech a header line: 'Agent_2 (Oppose) replies to Agent_1: ProgramBench 77.8'. Number claims (C1, C2...) and show them as chips. Add a side panel 'Claims so far' with counts of support and attack per claim; clicking a claim filters the stream. Render evidence tags as small source chips, not raw text. This needs the speech format to carry target and claim ids. | large |
| DUI-07 | Medium | `AD/gui/app.py:1877` | Show a live card for the current speaker: name, stance, elapsed time against the timeout ('2:10 of 5:00'), current activity when known ('searching the web', 'writing'), and the next two speakers. Add a stage stepper (Opening, Rebuttal, Closing, Verdict) with the round on it in place of the four big numbers. | medium |

### RC-34 · The GUI has no design system and no page design: emoji as icons, a sidebar that hides the setup on a phone, no themes

Severity Medium · AD · plan rows 6.0, 6.1

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DUI-08 | Medium | `AD/gui/app.py:2300` | Define tokens once: a red scale (for example 50 to 900) with one brand red for the main action, neutral greys, and separate status colours that are not the brand red; light and dark values for each. Use one icon set (Streamlit supports ':material/...:' icons today). Put a theme switch and the language switch in a top bar. Give stance a text label plus one shape, never colour alone. Remove the gradient. The reference site is a Flutter app that opens on a sign-in screen; only its accent colour (a gold on white) could be read from outside, not its inner pages. | medium on Streamlit; part of the rebuild if the front end moves off Streamlit |
| DUI-10 | Medium | `AD/gui/app.py:52` | Set initial_sidebar_state to "auto" so it starts closed on narrow screens. In the redesign use a top bar with a menu button on phones, stack the home cards, and keep the message box fixed at the bottom of the room page. | one word now |
| DUI-11 | Medium | `AD/gui/app.py:1448` | Home: one main action, 'New debate', with the topic box on it, then 'Live now' and 'Recent' lists. New debate in three steps: 1 Question and brief, 2 Who takes part (agents with readable names and roles, and invited people), 3 Review and start (time estimate, memory on or off, one Start button that stays in view). Move CLI, model, timeout, rules and flow-control settings to an admin 'Engine settings' page; drop the API key field. | medium |
| DUI-12 | Medium | `AD/gui/app.py:2128` | Replace the dropdown with a table page: topic, date, owner, participants, status, rounds; with search, status filter and paging. Read from an index, not by parsing every file on each render. Make each row and each Home card open the result. Hide file-system words from users. | medium |
| DUI-14 | Low | `AD/gui/app.py:2472` | Use one name per place everywhere. Give every page a title and a one-line purpose. Show 'No debate running' with a 'New debate' button in place of the four idle numbers. Use clean page addresses (new, room/<id>, results) and check the base path setting that causes the 404 probes. | small |

## Wave 7 · Discussion protocol v2 (AD)

### RC-17 · Claims, rebuttals and concessions are not data; nothing forces an answer; evidence checks are weak

Severity Medium · AD · plan rows 7.1, 7.2, 7.3, 7.4

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DISC-04 | Medium | `AD/agents_debate/nodes/agent_node.py:54` | Direction: Add a small machine-read footer to every speech (claims, replies to named claim ids with a move of rebut, concede or clarify, open questions), keep a claim ledger in DebateState, and have the moderator inject 'you must answer claim X from B' into the next instruction of the attacked agent. First check: Offline, with a fake provider, add the footer to the prompt and parse it with the existing parse_structured_response; then on 20 real speeches measure how often the footer parses. Ship only if it parses above 90 percent. |  |
| DISC-08 | Medium | `AD/agents_debate/nodes/moderator_node.py:705` | Delete the heuristic early stop (lines 670-713 keep only the max-rounds branch) and rename the summary key to round_overlap. Stop early only from ledger facts once DISC-04 exists (no open attacks for N rounds). | about -40 lines, +5, 2 tests updated |
| DISC-09 | Medium | `AD/agents_debate/providers/claude_code_provider.py:364` | Make call_agent delegate to call_agent_streaming (stream-json with verbose) and delete _parse_output. | about -60 lines, +3 |
| DISC-10 | Medium | `AD/agents_debate/utils/citation_check.py:33` | Make verified tri-state: leave it None when the budget is spent or the probe had a network error; True or False only after a real answer. Show 'not checked' in the GUI and export. Make the budget per speech (for example 4). | about 10 source lines, 2 tests |

## Wave 8 · Memory through the front door (both)

### RC-12 · The debate reaches memory with a database login and a private import; no contract pins the two repos

Severity Medium · both · plan rows 8.1, 8.4

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ARCH-11 | Medium | `AD/agents_debate/utils/memory.py:151` | Keep MemoryClient's public methods but replace the MemoryRepo calls with HTTP calls to /am/v1/tools/<name> using AGENTS_MEMORY_API_KEY, so the server decides the identity. Remove the memory extra and the DSN from agents_debate. | about 120 lines changed, net smaller |
| DSEC-05 | Medium | `AD/agents_debate/utils/memory.py:101` | Direction: Replace the DSN with AGENTS_MEMORY_URL plus AGENTS_MEMORY_API_KEY and call the memory HTTP or MCP surface, so the key maps to one workspace server-side. If the DSN must stay for now, create a dedicated database role for the debate that is a member of one team workspace only. First check: In the memory repo, list which HTTP routes or MCP tools already cover start_investigation, record_finding, recall and list_investigations; that is the whole surface the debate needs. |  |
| MEMA-02 | Medium | `AD/agents_debate/utils/memory.py:172` | Direction: Move MemoryClient to the front door: POST /am/v1/tools/{name} with a Bearer AGENTS_MEMORY_API_KEY (am extensions/memory/web_api.py:81). Delete dsn, tenant and user from MemoryConfig; pick a team with the existing workspace_id argument. The wrapper's public methods stay the same. First check: Start a local platform, mint a personal sk_am_ key, call /am/v1/tools/record_finding and confirm it returns event_id and that /am/v1/tools/recall_investigation returns the four axes. | about 150 lines changed in memory.py; sqlalchemy and psycopg leave the debate |
| MEMA-07 | Medium | `AD/tests/test_memory_recall.py:215` | Add one contract test, skipped unless agents_memory is importable and AGENTS_MEMORY_TEST_QA_DSN is set. It runs the real client as am_app at the newest migration: start, finding, citation, close, then recall from a second debate. Run the same test from agents_memory's scripts/gate_local.sh so the consumer is pinned on both sides. | about 70 lines |
| MEMA-08 | Medium | `AD/docs/agents_memory_integration.md:110` | Solved by MEMA-02 (scope from a real key, team chosen by workspace_id). Until then delete line 110 and say the rows are reachable only by SQL. | 1 doc line now |
| MEMA-10 | Medium | `AD/pyproject.toml:55` | At init compare importlib.metadata.version('agents-memory') with a tested range and print the mismatch; delete the dead fallback import; add sqlalchemy to the extra. The problem disappears once the debate uses the HTTP front door (MEMA-02). | about 12 lines |
| MSEC-02 | Medium | `AD/agents_debate/utils/memory.py:172` | Replace the in-process repo in MemoryClient with HTTP calls to POST /am/v1/tools/{name} using AGENTS_MEMORY_API_KEY (a key pinned to one team). The six repo calls it uses already exist as tools: start_investigation, record_finding, record_claim_provenance, recall_investigation, list_investigations, search_memory. Remove AGENTS_MEMORY_DSN from agents_debate docs and .env.example. | about 80 lines in agents_debate/utils/memory.py, plus docs |

## Wave 10 · Bridges, operations, polish (both)

### RC-49 · The Workbench look is far from the house design language and has accessibility gaps

Severity Medium · AM · plan rows 10.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MUI-06 | Medium | `AM/extensions/memory/web/style.css:3` | Write one token file with the reference names for both themes. Radius 0. Borders 2px. Shadow 4px 4px 0 on cards and primary buttons, 2px 2px 0 on hover. Space Grotesk 700 for headings and buttons, Inter for body, both self-hosted because the CSP is default-src 'self'; Chinese falls back to Source Han Sans CN, then PingFang SC. Small uppercase labels in English; same size and weight without wide spacing in Chinese. Red accent, contrast checked: dark #FF5A45 with black text (6.8:1), hover #D9412F (4.75:1); light #B3261A with white text (6.5:1), hover #8C1D14 (9.1:1). Build it as the Vue 3 shell the house rules ask for and reuse the 176 locale keys and the API envelope. | a re-skin of the current CSS is about 150 lines; the Vue shell is a rebuild of 8 small screens |
| MUI-07 | Medium | `AM/extensions/memory/web/style.css:31` | Make error a shape and a word, not a hue. Error block: inverted colours (white block with black text on dark, near-black block with white text on light), 2px border, alert-triangle icon, the word Error or 错误 first, role=alert. Field error: dashed 2px border on the field plus icon and text below it. Destructive button: hollow, dashed 2px border in the text colour, trash icon, verb plus object, no hard shadow. It is filled only inside its confirm dialog, which gets a striped header bar and keeps type-to-confirm. Brand red then means only main action, focus and selection. | about 30 lines of CSS and 3 small icons |
| MUI-08 | Medium | `AM/extensions/memory/web/screens/workspaces.js:50` | Put a workspace switcher in the app bar and scope Memory, Annotations and later Debates to it. Make the card open a workspace home inside the Workbench with tabs Members, Memory, Documents and Keys. Label the jump 'Open documents in RAGFlow' with an external-link icon. After 'Create team' go straight to the team page with the Add member field focused. Remove the repeated subtitle and show the role as a tag. | about 80 lines in the current code |
| MUI-09 | Medium | `AM/extensions/memory/web/screens/keys.js:11` | Show the new key in a modal that closes only with 'I saved it'. Show the key before reloading the list. For Copy, fall back to select plus execCommand and say 'Copied' or 'Select and copy by hand'. Block the language re-render and navigation while the modal is open. Under the key, add a ready-to-paste line for the am CLI and for an MCP config. | about 40 lines and 4 locale keys |
| MUI-10 | Medium | `AM/extensions/memory/web/app.js:84` | Update only the part that changed. After a tab switch keep focus on the tab; after opening an investigation move focus to its heading. Give tabs arrow keys with a roving tabindex, or use plain links. In the refresh, skip when focus is inside the view or an input is dirty, and restore focus by id after a swap. A component framework removes this class of bug. | about 30 lines as a patch; free in a Vue rebuild |
| MUI-11 | Medium | `AM/extensions/memory/web/style.css:62` | One-row mobile app bar: brand, workspace switcher, menu button. Move language, theme, guide and sign out into an account menu with icons (globe, sun and moon, book, log-out). Use a bottom tab bar or a drawer for the four areas. Under 720px show table rows as stacked cards. | about 60 lines of CSS and markup |
| MUI-12 | Medium | `AM/extensions/memory/web/style.css:33` | Use the reference field: filled bgTertiary with a 2px border, accent border on focus. Pick a field border of at least 3:1 against its surroundings; the reference #333333 on #1A1A1A is only about 1.4:1, so use a mid grey for field borders. Add a search icon and the placeholder 'Search notes'. Mark the active nav item with a 2px accent underline and bold text. | about 10 lines of CSS and 1 locale key |
| MUI-13 | Medium | `AM/extensions/memory/web/screens/memory.js:109` | Draw tabs as square tabs with a 2px accent underline. Keep one primary action per screen. Make each empty state an icon, one sentence on what the area is, and one action ('Connect an agent' leads to Access keys; 'Add note'). Use the same toast after every create, delete and save, and keep error toasts until dismissed. | about 40 lines and 6 locale keys |
| MUI-14 | Low | `AM/extensions/memory/web/theme.js:8` | Format dates with Intl.DateTimeFormat using the UI language. Add a plural rule for counts. Keep one glossary so Note and 记忆 match across screens. Default the theme to 'system' and set data-theme from a tiny blocking script file in the head. Give the guide the same app bar. Keep the shared theme key with RAGFlow while 'Open' still leads there. | about 25 lines |

### RC-51 · Packaging and structure: a top-level package named extensions, test fixtures in the wheel, two drifting lock files, three pools per process

Severity Medium · AM · plan rows 10.6

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MCQ-04 | Medium | `AM/pyproject.toml:124` | Rename the import package: git mv extensions agents_memory, rewrite the 110 absolute 'extensions.' imports, set include = ["agents_memory*"], the am entry point, the Dockerfile CMD and pytest testpaths. Then add the small client distribution described in the design proposals so agents_debate depends on that instead of the server. | mechanical: about 130 import lines and 15 config lines; client about 150 new lines |
| MCQ-07 | Medium | `AM/extensions/platform/mcp_http.py:40` | Build the server once over the shared objects: pass repo=_memory_repo() (and its index) into build_server from both web_api.create_tools_router and McpHttpTransport via their existing server_factory arguments in create_app, and reuse that one index in the teams and datasets route factories. | about 10 lines in extensions/platform/app.py |
| MCQ-08 | Medium | `AM/setup.py:23` | Move the six files to tests/_support/ (already on the pytest pythonpath) and update their importers. Once the 111 colocated test files move under tests/ as well, delete setup.py. | 6 file moves, about 40 import lines; later -26 lines (setup.py) |
| MCQ-09 | Medium | `AM/extensions/memory/__init__.py:7` | Tell the truth in the docstring and in memory-and-persistence.md and component-status.md: the event log is an append-only audit trail; the tables hold the content and must be backed up together with it. Do not build a replay tool until someone needs one. | about 8 doc lines |
| MCQ-10 | Medium | `AM/deploy/requirements.platform.lock:379` | Generate the image lock from uv.lock ('uv export --frozen --extra agent --no-dev' with hashes) and add a gate step that fails when the regenerated file differs. Add lower and next-major upper bounds to the six core dependencies. Port the two scripts from requests to httpx and drop requests from the core list. | about 8 lines in pyproject.toml, 6 lines in scripts/gate_local.sh, 2 small script edits, 1 regenerated file |
| MCQ-11 | Low | `AM/tests/test_repository_layout.py:11` | Add E501 to the ruff select list and wrap the 662 long lines with the formatter, so the line count means the same thing everywhere; then split the files that go over by job (see the layout proposal), starting with retention.py and ragflow_index.py. | 1 config line plus a formatter pass over about 60 files |
| MCQ-12 | Low | `AM/extensions/memory/repo_reads.py:23` | Direction: Compute the id in one place only. The smallest version: store claim_id in a column filled from Python at insert time and look up by that column. First check: With the test DSN, record a claim containing U+00A0 and one containing 'É', then call get_provenance with the returned claim_id and see whether the rows come back. | 1 small migration plus about 6 lines |
