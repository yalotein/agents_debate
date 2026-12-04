# 20 · Debate interfaces

**Lens:** CLI, HTTP, MCP and GUI parity in agents_debate
**Score:** **3.6 / 10**
**Bottom line:** agents_debate can be driven well only from its Streamlit screen and from Python code. The command line is a flag-only starter that silently drops mistyped arguments and exits 0 without running a debate. The HTTP control routes act on a debate that no shipped entry point runs. There is no MCP server (MCP is the tool protocol agents use to call each other's tools). 12 CLI tests fail on this branch. So another agent cannot start, follow or read a debate, and the discussion layer cannot yet take part in agent-to-agent work.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Debate interfaces (CLI, HTTP, Python, Feishu, MCP)

**Score: 3.6 / 10.** The Streamlit screen and the Python API work. The other surfaces do not reach parity, and some report success when nothing happened.

### Scope read

agents_debate at `f6d2a8d`: `cli.py`, `commands.py`, `__main__.py`, `__init__.py`, `server/webhook_server.py`, `orchestrator.py`, `core/config.py`, `core/message_gateway.py`, `docs/api.md`, `docs/installation.md`, `docs/DEPLOYMENT.md`, README, three examples, `gui/app.py` (capability list only) and six interface test files. agents_memory only for conventions. **E** = executed. **R** = read.

### Help output (E)

```
usage: agents-debate [-h] [--demo] [--quick] [--provider {claude_code,codex}]
                     [--no-web-search]

options:
  -h, --help            show this help message and exit
  --demo, -d            Demo mode
  --quick, -q           Quick mode
  --provider {claude_code,codex}
                        Debater CLI provider
  --no-web-search       Disable live web research for debater turns

Quick mode: --quick "topic" [--rounds 1..20] [--agents
name:stance:role:ai|human ...] [--human name:stance]
```

`python -m agents_debate --help` prints the same text with `usage: python -m agents_debate`. So does `agents-debate --quick --help`: the quick-mode flags are never listed as options.

### What is good

- Control routes fail closed: 503 with no `DEBATE_CONTROL_TOKEN`, 401 on a wrong one (`webhook_server.py:255-262`, E).
- `docs/api.md` is pinned to code by `tests/test_api_docs.py` (11 tests pass, E).
- One validated config model for all surfaces (`core/config.py:266-282`).
- Quick mode rejects bad `--rounds` and `--agents` before any provider call (`cli.py:253-270`, E).
- Pause, resume and stop share one code path (`commands.py:103`).

### Parity matrix

File keys: g = `gui/app.py`, c = `agents_debate/cli.py`, cmd = `agents_debate/commands.py`, w = `agents_debate/server/webhook_server.py`, o = `agents_debate/orchestrator.py`, cfg = `agents_debate/core/config.py`, mg = `agents_debate/core/message_gateway.py`. MCP is `no` everywhere: there is no MCP server (lead D1; `mcp` is not installed, E).

| Capability | GUI | CLI | HTTP API | Python API | Feishu | MCP |
|---|---|---|---|---|---|---|
| Start a debate | yes g:832 | yes c:220 | no | yes o:550 | no (example script, `examples/feishu_debate.py:73`) | no |
| Choose provider | yes g:1448 | yes c:427 | no | yes o:166 | no | no |
| Agents and stances | yes g:1279 | partial c:239 (two grammars) | no | yes cfg:70 | no | no |
| Decision brief | yes g:1623 | yes c:227 | no | yes cfg:198 | no | no |
| Per-agent system rules | yes g:1295 | no | no | yes cfg:98 | no | no |
| Toggle web search | yes g:1596 | yes c:431 | no | partial cfg:224 (untyped dict) | no | no |
| Watch live | yes g:1787 | yes c:207 (terminal text) | no | partial o:206 (poll checkpoint) | yes `nodes/moderator_node.py:76` | no |
| Interrupt | yes g:1880 | partial cmd:33 (only as resume text) | partial w:472 | yes mg:38 | yes w:454 | no |
| @mention | yes g:1900 | no | no | yes mg:129 | yes w:408 | no |
| Pause | yes g:1700 | partial c:192 (wizard on a terminal only) | partial w:464 (co-hosted only) | yes mg:226 | yes w:391 | no |
| Resume | yes g:1706 | partial cmd:33 | partial w:472 | yes mg:255 | yes w:391 | no |
| Stop | yes g:1711 | partial cmd:55 | partial w:494 | yes mg:283 | yes w:391 | no |
| Read status | yes g:1747 | partial cmd:69 (flags, to the log) | partial w:508 (flags only) | partial mg:411 | partial w:396 (reply is 'Command received') | no |
| List past debates | yes g:1976 | no | no | no | no | no |
| Open a result | yes g:2059 | no | no | no | no | no |
| Export | yes g:2266 | partial o:615 (automatic only) | no | yes `utils/export.py:181` | no | no |
| Recall memory | partial g:2223 (view only) | partial o:376 (automatic) | no | yes `utils/memory.py:288` | no | no |
| Configure memory | partial g:849 (env plus proxy identity) | partial cfg:114 (env only) | no | yes cfg:111 | no | no |
| Health | partial g:1455 | partial c:55 (only inside a start) | partial w:273 (process only) | partial `providers/codex_provider.py:87` | no | no |

Totals of `yes` out of 19: GUI 16, Python 13, Feishu 6, CLI 5, HTTP 0, MCP 0.

### Findings, worst first

1. **DIFC-01 High (E).** `webhook_server.py:504` `gateway = get_message_gateway()`. The control routes steer the process-wide gateway. The GUI gives each debate a private one (`gui/app.py:880`) and the CLI never starts the server. With no debate at all, `POST /api/control/stop` answers `200 stop_requested`. `docs/api.md:146` says the routes reach 'the one the GUI or CLI run registered'; false for the GUI.
2. **DIFC-02 High (E).** `gui/app.py:1976` `def _scan_archived_debates()`. List and open exist only in the GUI file, which is not in the wheel (`docs/api.md:113`). No HTTP route or MCP tool can start, list or read a debate (`GET /api/debates` -> 404).
3. **DIFC-03 High (E).** `tests/test_cli_arguments.py:181` `monkeypatch.setattr(cli, "check_environment", lambda: True)`. 12 CLI tests fail: PR #2 changed 89 lines of `cli.py` and no CLI test. One is a real regression: a missing provider now exits 0.
4. **DIFC-04 High (E).** `orchestrator.py:624` `"success": True,` is returned for runs the archive marks `aborted`. The CLI prints 'Debate completed!' and exits 0. `tests/test_stop_and_abort.py:218` locks this in.
5. **DIFC-05 High (E).** `cli.py:435` `args, remaining = parser.parse_known_args()`. Unknown arguments are dropped. `agents-debate "Should we ship"` and `--rounds 3 --quik "..."` exit 0 with no debate when stdin is closed. `--quick "t" -d "brief"` opens demo mode. `--agents A:support B:oppose "topic"` swallows the topic.
6. **DIFC-06 Medium (E).** `orchestrator.py:587` `if self.message_gateway.check_stop():`. Product code never resets a stop. After one stop, the next two debates in the process both refused to start.
7. **DIFC-07 Medium (E).** `webhook_server.py:396` `content="Command received"`. `/status`, `/help`, `/bogus` and a rejected `/pause` all get this same reply. The long-poll transport replies nothing.
8. **DIFC-08 Medium (R).** `cli.py:203` `target=interactive_command_loop,`. The control prompt and the human debater (`agents/human_agent.py:115`) read the same terminal; a human statement can be swallowed and dropped.
9. **DIFC-09 Medium (E).** `cli.py:324` `Panel(`. No `--json`, no debate id, three result shapes. `/api/status` returns the same all-false flags with or without a debate.
10. **DIFC-10 Medium (R).** `cli.py:182` `config = DebateConfig(`. Four config builders. The CLI cannot set model, system rules, shuffle, early stop or memory.
11. **DIFC-11 Medium (E).** `webhook_server.py:486` `message = str(data.get("message") or "")[:2000]`. Long resume messages are cut and broken JSON is ignored, both with 200. No `/v1`, no error codes.
12. **DIFC-12 Low (R).** `webhook_server.py:444` `被艾特，轮到他们发言`. Only the GUI is bilingual; the CLI is English only and Feishu interrupt text is Chinese only.

### Lead verification

| Lead | Result |
|---|---|
| D1 no MCP, no start/list/read API | Confirmed and extended: DIFC-01, DIFC-02 (E) |
| D5 one failing test | Extended: 12 more failures in the CLI test files (E) |
| D7 CLI is flag-only | Confirmed; it also drops unknown arguments and exits 0 (E) |
| D9 durable checkpoints | Still true: `orchestrator.py:191` `self.checkpointer = MemorySaver()`; no resume by id |
| D9 Docker cannot run debates | Still true (`docs/installation.md`: 'not supported yet') |
| Prior M-31 control API scope | Closed as 'documented'; the sentence is wrong for the GUI (DIFC-01) |
| Prior M-A shared gateway | Deferred as latent; now reproduced (DIFC-06) |
| docs/api.md matches code | Signatures and defaults yes; control-scope sentence no |

### Recommendations

1. Fix the 12 failing CLI tests and move the provider check above the brief prompt.
2. Add one `status` field; aborted or stopped runs are not `success`; map status to exit codes 0, 1, 2, 3, 4.
3. Use one parser with subcommands and `allow_abbrev=False`; reject unknown arguments.
4. Add `agents_debate/service.py`: a debate registry by id, one gateway per debate, one function per capability. Move archive list and read out of `gui/app.py`.
5. Put `/v1/debates` routes, then ten MCP tools, on that service. Make `/api/control/*` answer 409 when no debate is active.
6. Add `--json` and a stable `debate_id` everywhere.
7. Make Feishu commands reply with the real outcome on both transports.
8. Move the language catalog into the package and use it on every surface.

The target CLI tree, `/v1` resource model and MCP tool list are in the design proposals; all three are thin layers over the same service functions.

### Cheapest change with the largest parity gain

Move the four archive helpers (`gui/app.py:1951-2100`, about 130 lines, no new logic) into `agents_debate/utils/archive.py`. Then 'list', 'open' and 'export' need only three-line wrappers on the CLI, HTTP, Python and MCP: twelve matrix cells can turn to `yes`.

### What this role would do first

Make the gate green. Fix the 12 failing CLI tests on PR #2 and the exit-0 regression they expose, together with honest reporting of aborted runs. A new command tree, HTTP model or MCP server built on a CLI whose tests fail and whose exit code lies would only spread the same faults. Then do the archive move, then the service layer.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| One service function per capability (the shared layer) | Four places build a DebateConfig (cli.py:182, orchestrator.py:739, gui/app.py:1410, examples/feishu_debate.py). Control goes through a process-wide gateway (core/message_gateway.py:430). List and open live in gui/app.py:1976-2100. There is no debate id outside the orchestrator. | agents_debate/service.py with: start_debate(config) -> {debate_id, status}; list_debates(status=None, limit=50); get_debate(debate_id) -> {debate_id, status, topic, round, current_speaker, paused, conclusion, export_path, error}; get_messages(debate_id, after=0); say(debate_id, content, target_agent=None); pause(debate_id); resume(debate_id, message=''); stop(debate_id); export_debate(debate_id, path=None); health(provider_type); recall_memory(topic). A registry maps debate_id to an orchestrator with its own MessageGateway and a worker thread; finished debates are answered from the archive. One DebateResult shape with status in {running, completed, aborted, stopped, failed, refused} is used by Python, CLI --json, HTTP, MCP and the archive metadata. | 1) Move the four archive helpers from gui/app.py into agents_debate/utils/archive.py. 2) Add debate_id (= thread_id) and status to the run_debate result and archive metadata. 3) Write service.py on top of DebateOrchestrator and the existing _LIVE_ORCHESTRATORS set; default each orchestrator to a private MessageGateway. 4) Point gui/app.py start_debate, cli.py and commands.py at the service. No new dependency. |
| Target CLI command tree | Flags only: `agents-debate [--demo] [--quick] [--provider] [--no-web-search]`, with a hidden second parser for `topic --description --rounds --agents --human` (cli.py:224-251). No list, show, export, status, memory, health or serve. Unknown arguments are ignored. | agents-debate [--json] [--lang en\|zh] [--server URL] [--version] <command>   run TOPIC [--brief TEXT\|@FILE] [--rounds 1..20] [--provider claude_code\|codex] [--model NAME] [--agent NAME:STANCE[:ROLE]]... [--human NAME:STANCE[:ROLE]]... [--rules NAME=@FILE]... [--no-web-search] [--no-memory] [--config FILE] [--output PATH] [--detach]   wizard                      (today's interactive mode; also the default when stdin is a terminal and no command is given)   demo [--topic 1..4]   list [--status completed\|aborted] [--limit N]   show DEBATE_ID [--transcript]   export DEBATE_ID [-o PATH] [--format json\|md]   status [DEBATE_ID]   pause DEBATE_ID \| resume DEBATE_ID [-m TEXT] \| stop DEBATE_ID \| say DEBATE_ID [-t AGENT] TEXT   (need --server and DEBATE_CONTROL_TOKEN when the debate runs in another process)   memory status \| memory recall TOPIC   doctor                      (provider login, flow LLM, memory, outputs directory)   serve [--host 127.0.0.1] [--port 8080] [--mcp] Rules: one --agent per participant (repeatable, no nargs='+'), split on the first two colons only so a role may contain colons; allow_abbrev=False; --json prints one object to stdout and moves all rich text to stderr; exit codes 0 completed, 1 failed, 2 usage, 3 aborted or stopped, 4 backend not ready. Keep --quick, --demo, --agents and --description as deprecated aliases for one release. | Rewrite main() in cli.py as one parser with subparsers; `run` calls service.start_debate and waits; `list`, `show`, `export` call the moved archive helpers; delete quick_mode's private parser. Update tests/test_cli_arguments.py in the same change. About 150 lines changed in a 457-line file. |
| Target HTTP resource model | GET /, GET /health, POST /webhook/feishu/{bot_id}, POST /api/control/pause\|resume\|stop, GET /api/status (webhook_server.py:264-512). Custom X-Debate-Token header, FastAPI {'detail': text} errors, no version, no debate id, OpenAPI off. | All under /v1, auth `Authorization: Bearer <DEBATE_CONTROL_TOKEN>` (X-Debate-Token kept as alias), errors {"error": {"code": "DEBATE_NOT_FOUND", "message": "...", "details": {}}}.   POST /v1/debates            body = DebateConfig JSON plus provider_type -> 202 {debate_id, status: 'running'}; 422 invalid config; 429 when 2 debates already run; 503 provider not ready   GET  /v1/debates            ?status=&limit= -> {items: [{debate_id, topic, status, rounds, started_at, ended_at}]}   GET  /v1/debates/{id}       -> {debate_id, status, topic, round, current_speaker, paused, conclusion, export_path, error}   GET  /v1/debates/{id}/messages?after=N -> {items: [{index, round, agent_name, stance, content, resources}], next}   POST /v1/debates/{id}/messages  {content, target_agent?} -> 202 (interrupt or @mention); 413 over 2,000 characters   POST /v1/debates/{id}/pause \| /resume {message?} \| /stop -> 200 {debate_id, status}; 404 unknown id; 409 already finished   GET  /v1/debates/{id}/export -> the archive JSON (schema_version 1)   GET  /v1/health -> {status, provider: {type, ready, reason}, memory: {enabled}, flow_llm: {configured}}   GET  /v1/version -> {version, archive_schema_version} Keep /api/control/* and /api/status as aliases that act on the single active debate and answer 409 when there are zero or two. | Add the routes to create_app in a new agents_debate/server/api_routes.py (webhook_server.py is already 574 lines), each a three-line wrapper over service.py, behind the existing require_control_token dependency. Extend tests/test_api_docs.py route inventory. `agents-debate serve` runs the same app. |
| Target MCP tool list | None. `mcp` is not a dependency and not installed in the venv. agents_memory already ships a FastMCP server (extensions/memory/server.py:123) and mirrors each tool at POST /am/v1/tools/<tool>. | Ten tools, same names and argument shapes as the service functions: debate_start(topic, agents?, brief?, rounds?, provider?, web_search?) -> {debate_id, status}; debate_list(status?, limit?); debate_get(debate_id); debate_messages(debate_id, after?); debate_say(debate_id, content, target_agent?); debate_pause(debate_id); debate_resume(debate_id, message?); debate_stop(debate_id); debate_export(debate_id) -> archive JSON; debate_health(provider?). Started with `agents-debate serve --mcp` (stdio) or mounted on the HTTP app. debate_start returns at once; callers poll debate_get. debate_say plus debate_messages is the hook that lets a remote A2A agent join a running debate as a participant. | Add an optional extra `mcp = ["mcp>=1"]` in pyproject.toml and one file agents_debate/server/mcp_server.py that registers the ten service functions with FastMCP. Add a parity test like agents_memory tests/test_surface_parity.py that fails when a service function lacks a CLI command, an HTTP route or an MCP tool. |
| Bilingual text for every surface | gui/app.py:105 holds the only catalog, keyed by display name. CLI text is hard-coded English (cli.py), Feishu interrupt text is hard-coded Chinese (webhook_server.py:434, 444), default role is Chinese (core/config.py:85). | agents_debate/locales/en.json and zh.json keyed by locale code, one helper t(key, lang, **fmt), language chosen by --lang, AGENTS_DEBATE_LANG, or the GUI selector. A test asserts both files have the same keys (extend tests/test_gui_localization_catalog.py). | Move the LANGUAGES dict out of gui/app.py into the two JSON files (this also removes about 400 lines from a 2,509-line file), keep get_text as a thin wrapper, then replace the CLI and Feishu literals key by key. |

## Keys this role needs (names only)

- `DEBATE_CONTROL_TOKEN`: Turns on the /api/* (and future /v1/*) control routes; without it they answer 503.
- `FEISHU_APP_ID_1..4 and FEISHU_APP_SECRET_1..4`: Lets the Feishu bots post speeches and receive commands; needed to test the Feishu column of the matrix.
- `FEISHU_VERIFICATION_TOKEN_1..4`: Lets the webhook accept Feishu events when not bound to loopback.
- `FEISHU_ENCRYPT_KEY_1..4`: Needed only if the Feishu apps use encrypted events and signature checks.
- `FEISHU_GROUP_CHAT_ID`: The group the Feishu example debate posts into.
- `AGENTS_MEMORY_DSN`: Turns on memory recall and storage for debates (today's direct database path).
- `AGENTS_MEMORY_API_KEY`: Reserved today; needed once the debate side talks to agents_memory through its MCP or HTTP front door.
- `MODERATOR_LLM_PROVIDER and MODERATOR_LLM_API_KEY`: Optional flow-control model for early stop and the final summary; without it heuristics are used.
- `AGENTS_DEBATE_TRUSTED_USER_HEADER and AGENTS_DEBATE_USER_ID_SECRET`: Per-user memory scope and archive folders in the GUI behind a login proxy.
- `A logged-in claude CLI (not an env key)`: Every live debate run; no key is stored, the CLI session is the credential.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| DIFC-01 | **[Correction]** High → Medium | Facts hold. Executed with TestClient and no debate: POST /api/control/pause -> 200 pause_requested, POST /api/control/stop -> 200 stop_requested. gui/app.py:880 passes a private MessageGateway(), and cli.py never starts the server, so the clause 'the one the GUI or CLI run registered' in docs/api.md:146-147 is wrong for both. But the failure scenario is already guarded by the docs the operator is said to follow: docs/api.md:147-149 says the routes 'cannot drive a gateway in another process or on another machine; there is no cross-process control plane', and docs/DEPLOYMENT.md:153, directly under the command at line 150, says 'That module starts a standalone receiver only ... it cannot deliver live interrupts to a debate in another process'. The Streamlit GUI is another process, so the documented path does not promise the stop works. The routes do work when co-hosted (examples/feishu_debate.py:157 uses the default global gateway, :257-277 hosts the app). What remains is one false doc clause plus a 200 answer when nothing is running: the same defect the 2026-10-04 review filed as M-31 (Medium). Not wrong behavior on the documented path. |
| DIFC-02 | **[Correction]** High → Medium | Facts hold. gui/app.py:1976 and :2059 define the only archive readers; grep of agents_debate/ finds a writer (utils/export.py) and no reader. pyproject.toml:78 `include = ["agents_debate*"]` leaves gui/ out. Executed: GET /api/debates -> 404, GET /openapi.json -> 404. One piece of evidence does not reproduce: `importlib.util.find_spec('mcp')` is NOT None in the project venv today (mcp 1.30.0 is installed, pulled in by agents_memory 0.3.1 and anthropic); what is true is that no file in agents_debate, gui, examples or tests imports mcp. Severity: this is a missing surface, not a broken promise. README.md:70 promises 'CLI & Python API' and README.md:74 says archives are 'browsable in the UI'; nothing documents an HTTP or MCP debate API. The Python API still returns `export_path` and the archive is plain JSON. A parity gap is design debt, so Medium. |
| DIFC-03 | CONFIRMED | Executed the six named test files: 12 failed, 39 passed. Error types: 7 AttributeError (cli has no attribute 'ClaudeCodeProvider'; cli.py:18 now imports create_provider), 4 TypeError (`lambda: True` called with the provider argument from cli.py:118/303), 1 AssertionError. `git diff --stat 981a27c..HEAD` over cli.py and both CLI test files lists only cli.py, 89 lines (commit 5503ef7). The regression is real: cli.py:114-115 prompts for the brief before cli.py:118 checks the provider, so with one piped line the run hits EOF and exits 0; the test output shows `assert 0 == 1` with 'Input closed; exiting without starting a debate.' 11 of the 12 are stale test doubles, not product defects, but the suite is red at HEAD and the CLI is effectively uncovered, which fits High. Not checked: that the change was 'PR #2'; the log shows only commit 5503ef7. |
| DIFC-04 | CONFIRMED | orchestrator.py:614 computes `partial_run = debate_state_is_aborted(final_state)` and uses it only for the export; orchestrator.py:624 returns `"success": True,` unconditionally. Executed tests/test_stop_and_abort.py: 18 passed, including the two tests that assert `result["success"] is True` beside `archive["metadata"]["status"] == "aborted"` (lines 189-191 and 218-220). No guard downstream: cli.py quick mode branches only on `result.get("success")` and prints 'Debate completed!'; interactive mode at cli.py:213 prints the error and has no sys.exit. It also contradicts the documented contract, docs/api.md:36: 'A run that stops or fails contains `success` (`False`) and a sanitized `error`'. gui/app.py:2081 reads the same archive as `"success": status == "completed"`, so two surfaces disagree about one run. Wrong behavior on the documented path: High stands. |
| DIFC-05 | **[Correction]** High → Medium | Every executed case reproduces with stdin closed: `"Should we ship"` -> EXIT=0 with 'Input closed'; `--rounds 3 --quik "Should we ship"` -> EXIT=0; `--version` -> wizard, EXIT=0; `--quick "t" -d "my brief"` -> demo topic menu; `--quick --agents A:support B:oppose "Is tea better"` -> 'the following arguments are required: topic'; a role holding a colon is rejected. cli.py:435 `args, remaining = parser.parse_known_args()` and `remaining` is read only in the --quick branch. Two corrections. First, 'the quick-mode flags never appear in --help' is overstated: the epilog printed by --help reads 'Quick mode: --quick "topic" [--rounds 1..20] [--agents name:stance:role:ai\|human ...] [--human name:stance]'; only --description is missing, and none are listed as options. Second, exit 0 on closed input is a deliberate, tested behavior (tests/test_cli_arguments.py:236-237 asserts returncode 0 and the 'Input closed' text). Severity: every documented invocation (README.md:118, docs/api.md:105-106, docs/installation.md:29) uses --quick and works. The failure needs a user mistake (typo, omitted --quick, guessing -d). Silent acceptance of unknown flags is a real design flaw, but it is not wrong behavior on the documented path, so Medium. |
