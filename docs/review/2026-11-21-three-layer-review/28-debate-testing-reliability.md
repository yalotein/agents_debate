# 28 · Debate testing and reliability

**Lens:** what the tests prove and what a crash loses
**Score:** **4.8 / 10**
**Bottom line:** The test suite is large and mostly honest, but the branch under review is red (24 failed, 979 passed) and the two things a user does most, interrupting a debate and running it from the GUI, are the two things the tests do not cover. The fourth human interruption crashes any debate with a recursion error, and the GUI runs debates through its own copy of the run loop that skips the 2-debate cap, the memory topic, cleanup and every crash-save path the tests prove.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## QA and reliability: agents_debate (role `debate-testing-reliability`)

**Score: 4.8 / 10.** The suite is big and mostly honest, but the branch is red and the two most-used features, interrupting a debate and running it from the GUI, are the two the tests miss.

### Scope read

Tree: `AD` at `f6d2a8d` (PR #2 on top of main `981a27c`). All 82 test file names; 20 test files in full (`test_graph`, `test_debate_concurrency_limit`, `test_h01_pause_orchestration`, `test_h07_mention_priority`, `test_h10_control_order`, `test_h11_control_lifecycle`, `test_h13_cli_command_loop`, `test_human`, `test_codex_provider`, `test_codex_scope`, `test_circuit_breaker`, `test_speech_precheck`, `test_network_timeouts`, `test_live_e03_harness`, `test_s14_trivy_exception_contract`, `test_w05_cli_preflight_ui`, `test_gui_interventions`, `test_stop_and_abort`, plus the failing parts of `test_citation_check`, `test_quick_debate_smoke`, `test_provider_agent_context`); `tests/conftest.py`, pytest and ruff config, `.github/workflows/ci.yml`; `orchestrator.py`, `debate_slots.py`, `commands.py`, `nodes/moderator_node.py`, `nodes/agent_node.py`, both CLI providers, `utils/export.py`, `utils/citation_check.py`, `core/message_gateway.py`, the worker part of `gui/app.py`.

Executed: the requested pytest runs, `black --check`, `ruff check`, and seven small probes that drive the real graph with fake speakers and fake CLI scripts (kept in `<review-scratch>/scratch/dtr/`). No real model, no network, no file changed in either repo. Everything ran on Python 3.14.7; CI uses 3.13.

### What is good

- `tests/test_graph.py` runs the real compiled graph and checks exact speech counts for five shapes up to 6 agents x 20 rounds.
- `tests/test_claude_code_provider.py` and `tests/test_stop_and_abort.py` start real child processes and send real signals. Timeout, group kill and partial export are proven by running them.
- `agents_debate/providers/claude_code_provider.py` bounds every call: 300 s deadline, one retry, 8 MiB output cap, own process group, trimmed environment. A child that never reads its input fails cleanly in 4.3 s (executed).
- `agents_debate/utils/citation_check.py` and `agents_debate/utils/llm.py` put a timeout on every network call.
- `tests/test_debate_concurrency_limit.py` says openly that the 2-debate cap is per process.

How the suite isolates providers: fakes, not real APIs. 359 `monkeypatch.setattr` calls in 51 of 82 files, fake CLI scripts, fake memory repo, 2 `Mock(` uses. The house rule says no mocks; the CI file says the opposite on purpose. No collected test runs a real CLI or a real database. No script in `examples/` is collected by pytest.

### Findings, worst first

| ID | Sev | Where | What |
|---|---|---|---|
| DTR-01 | Critical | `agents_debate/orchestrator.py:57` | `return 2 * max(1, agent_count) * max(1, max_rounds) + 10`. Each human interruption costs two graph steps and the spare budget is 8. **Executed:** 3 interruptions pass, the 4th gives `GraphRecursionError`, no Judge. In the GUI nothing is saved. |
| DTR-02 | High | `gui/app.py:1036` | `orchestrator.graph.invoke(initial_state, config=thread_cfg)`. The GUI has its own run loop. **Executed:** 4 debates at once with a cap of 2; memory title is `Debate: Untitled debate`; a crash leaves 0 archive files. The abort tests all prove `run_debate()`, which the GUI never calls. |
| DTR-03 | High | `tests/test_citation_check.py:821` | Branch is red: **24 failed, 979 passed**, black wants 13 files reformatted, ruff 3 errors. 22 failures are stale tests left by commit `5503ef7`. |
| DTR-04 | Medium | `agents_debate/providers/codex_provider.py:168` | `proc.stdin.write(prompt.encode("utf-8"))` on the calling thread. **Executed:** with a child that never reads, the 2 s timeout never fires. 6 Codex tests against 26 for Claude; no live Codex run. |
| DTR-05 | Medium | `agents_debate/nodes/agent_node.py:465` | `message_gateway.clear_interrupt()` then the message is dropped. **Executed:** 3 comments sent during speeches, 0 in the transcript. A second pending comment overwrites the first (`core/message_gateway.py:63`). |
| DTR-06 | Medium | `agents_debate/orchestrator.py:587` | `if self.message_gateway.check_stop():` on a process-wide gateway that is never reset. **Executed:** after one stopped debate the next returns `Stop requested via message gateway`. |
| DTR-07 | Medium | `agents_debate/core/config.py:261` | `timeout: int = Field(default=300, ...)` is read by nothing. No wall-clock limit; pause waits for ever and holds a slot. |
| DTR-08 | Medium | `agents_debate/utils/memory.py:458` | `for investigation in investigations[:_MAX_CROSS_INVESTIGATIONS]:` does not skip the live debate. The coordinator's live run shows the debate's own claim returned as `[Prior debate]`. |
| DTR-09 | Medium | `agents_debate/orchestrator.py:191` | `self.checkpointer = MemorySaver()`. Nothing survives a restart; Dockerfile still says `GUI SHELL ONLY`. |
| DTR-10 | Medium | `.trivyignore.yaml:10` | `expired_at: 2026-11-20` on all eight exceptions. Main fails by date since yesterday. |
| DTR-11 | Medium | `tests/test_circuit_breaker.py:41` | `node = create_agent_node(agent)` has no gateway, so the privacy test never meets the debug line at `agent_node.py:318`. **Executed:** with a gateway the agent name is printed. |
| DTR-12 | Low | `agents_debate/cli.py:116` | A second prompt now comes before the CLI check; a scripted run with no CLI exits 0. |

### Lead verification

| Lead | Result | Evidence |
|---|---|---|
| D5 | Root cause found: **the test**. | Its fake LLM raises only when the prompt contains `Please conduct a quick research analysis.`; commit `5503ef7` removed that sentence from `debate_agent.py`. Not terminal width, not environment, not capture. It is 1 of 24 failures. |
| D9 | Both still true. | `MemorySaver` at `orchestrator.py:191`; Dockerfile line 1. |
| D4 | Built on. | The 2509-line `gui/app.py` hides a second run loop (DTR-02). |
| D6 | Confirmed. | 13 warnings in the full run, the legacy `DebateAgent` DeprecationWarning among them; the D5 test uses the legacy path. |
| D8 | Extended. | The 20-investigation fallback also returns the live debate (DTR-08). |
| D1, D2, D3, D7 | Not rechecked. | Outside this role. |
| CI | Runs the suite on Python 3.13 for every PR and for main. | `ci.yml`. PR status on GitHub not checked (no network). |

### Recommendations

1. Do not merge PR #2 until tests, black and ruff are green.
2. Give interruptions a step budget and refuse them past a cap.
3. Make the GUI worker call `run_debate()` and delete the copy.
4. Share one child-process runner between providers; run the same process tests on both.
5. Queue interruptions; write every accepted human message to the transcript.
6. Add a wall-clock limit and a pause limit; wire or delete `DebateConfig.timeout`.
7. Renew or remove the expired Trivy exceptions today.
8. Add an opt-in live smoke per provider and record its last pass.

### Three tests that would have caught real bugs

1. **Ten interruptions into a 3x5 debate on the real graph**: expect 15 speeches, 10 Human messages, a Judge message. Catches DTR-01 and DTR-05.
2. **Drive the GUI worker with fake agents and a fake memory repo**: expect the topic in the memory title, the third start refused, an `_aborted` archive after a forced crash. Catches DTR-02.
3. **Every provider against a fake CLI that never reads stdin, with a 1 MiB prompt and a 2 s timeout**: expect a failure result within 6 s. Catches DTR-04.

### Two limits to set before the next run

1. **Interventions per debate** (suggest 50), counted in the graph step budget and refused, not crashed, past the cap.
2. **Wall-clock time per debate** (suggest 180 minutes) with a pause limit (suggest 60 minutes), ending at the Judge with the reason `Time limit reached`.

### What this role would do first

Write test 1 above, watch it fail with `GraphRecursionError`, and fix the one-line budget at `orchestrator.py:57` together with the cap in the gateway. It is the smallest change that removes the only path where a normal user action destroys a finished, paid-for debate, and it turns the README promise that you can interrupt at any time into something a test holds true.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| One run path for every surface | Two run loops. `DebateOrchestrator.run_debate()` (orchestrator.py:550-660) takes a slot, starts the memory investigation, exports, cleans up. `debate_worker` in gui/app.py:1020-1053 calls `graph.invoke` directly and does none of that. Tests cover the first only. | A single `run_debate(output_dir=None, on_event=None)` used by CLI, GUI, Feishu and any future HTTP or MCP start route. It owns: slot acquire and release, memory investigation start with the real topic, deadline, export (completed or aborted), provider cleanup. Surfaces only build a config and render events. | Add `output_dir` to `run_debate()`; replace the body of `debate_worker` with one call wrapped in `suppress_debate_content_output()`; delete `finalize_worker_after_exception`; add one GUI-worker test with fake agents. |
| A per-debate limits block that the graph enforces | Limits are scattered and partly dead: max 6 agents and 20 rounds in config, recursion limit `2*N*R+10` in orchestrator.py:57, `DebateConfig.timeout` read by nothing, no cap on interruptions, no wall-clock limit, pause without deadline, 2-debate cap skipped by the GUI. | One `LimitsConfig`: max_rounds, max_agents, speech_timeout_seconds, max_duration_minutes, max_interventions, max_pause_seconds. The recursion limit is derived from it (`2*N*R + 10 + 4*max_interventions`). The moderator ends the debate with a named reason when a limit is hit, and the Judge still runs, so a limit never looks like a crash. | Add the three missing fields to TerminationConfig with defaults (180 minutes, 50 interventions, 3600 s pause); read them in graph_recursion_limit, ModeratorNode.__call__, MessageGateway.request_interrupt and wait_if_paused; pass `timeout` to the provider. |
| One gateway per debate, addressed by debate id | CLI, webhook and Feishu share one process-wide `MessageGateway` through `get_message_gateway()`; the GUI makes its own per session. Stop is sticky across debates, one pending interruption overwrites the last, and `/api/control/*` cannot name a debate. | `DebateOrchestrator` always owns a fresh gateway with a FIFO queue of interventions. A small registry maps debate id to gateway. Control calls become `pause(debate_id)`, `resume(debate_id, message)`, `stop(debate_id)`, `intervene(debate_id, text, target)`; with one live debate the id may be omitted. This is also the hook a remote agent or an MCP tool would use to join a debate. | Step 1: deque inside MessageGateway and reset-on-setup when no debate is active (about 20 lines). Step 2: registry keyed by `orchestrator.thread_id`, and have webhook_server and commands look up by id with a single-debate default. |
| Shared child-process runner for all CLI providers | ClaudeCodeProvider._run_cli (providers/claude_code_provider.py:224-322) has a writer thread, reader thread, deadline, output cap and group kill. CodexProvider.call_agent (codex_provider.py:150-195) re-implements it without the writer thread and without tests. | `providers/process.py: run_cli(cmd, stdin_text, cwd, env, timeout, max_output_bytes) -> (stdout, error)` plus a `stop()` handle. Each provider only builds the command line and parses output. One parametrized test file runs timeout, stop, non-zero exit, big output and never-reads-stdin against every registered provider, so a third provider gets the same proof for free. | Move `_run_cli` and `stop` into the new module unchanged, call it from both providers, parametrize the existing five process tests in tests/test_claude_code_provider.py over `['claude_code', 'codex']` with a fake script per provider. |
| A local gate that tells the truth about three test tiers | One tier is automated: 1003 hermetic tests with fakes (359 `monkeypatch.setattr` calls in 51 of 82 files, fake CLI scripts, fake memory repo). The live probes in tests/acceptance/scripts/ are run by hand and leave no record in the repo. The house rule says 'no mocks, real APIs'; the suite does the opposite by design and the CI comment says so. | `scripts/gate_local.sh` with three named tiers and a printed summary: (1) hermetic: pytest, ruff, black, on Python 3.13; (2) process: the fake-CLI tests against both providers; (3) live, opt-in with `--live`: one 1-round debate per logged-in provider and one memory write and recall against `AGENTS_MEMORY_DSN`, each skipped loudly with the name of the missing key. The last pass date of tier 3 is written to docs/changelogs/. | Wrap the existing commands from ci.yml in a shell script; add `--live` that runs tests/acceptance/scripts/run_live_e03.py and live_agents_memory_boundary.py with their confirm flags; print 'SKIPPED: <key name> not set' instead of passing silently. |

## Keys this role needs (names only)

- `ANTHROPIC_API_KEY (or a logged-in `claude` CLI)`: A live one-round debate through the Claude Code provider, the only way to prove the real CLI flags and JSON output.
- `OPENAI_API_KEY (or a logged-in `codex` CLI, optionally CODEX_HOME)`: A live Codex debate; today the coordinator's run stops at 'Codex CLI is not logged in', so the `--search exec` command line is unproven.
- `AGENTS_MEMORY_DSN`: Live write and recall against agents_memory, including the check that a debate does not recall its own claims as prior findings.
- `MODERATOR_LLM_PROVIDER, MODERATOR_LLM_API_KEY, MODERATOR_LLM_MODEL`: The LLM early-stop and Judge summary path; without them only the heuristic path is exercised.
- `FEISHU_APP_ID_1..4, FEISHU_APP_SECRET_1..4, FEISHU_VERIFICATION_TOKEN_1..4, FEISHU_GROUP_CHAT_ID`: Live Feishu group interruptions and @mentions, where the lost-message and overwrite cases in DTR-05 happen.
- `DEBATE_CONTROL_TOKEN`: The /api/control pause, resume and stop routes on a running webhook server.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| DTR-01 | CONFIRMED | Reproduced on the real compiled graph with fake agents and no guard found. Interruptions arriving before a speaker's pre-speech check: 3 agents x 5 rounds (limit 40), 2x3 (limit 22) and 6x20 (limit 250) all succeed with 0-3 interruptions and all fail with 4, 5 or 8, so the spare budget is fixed regardless of debate size. A GUI-style replay (graph.invoke with thread_config) raised 'GraphRecursionError: Recursion limit of 40 reached'; gateway.check_stop() was False so gui.finalize_worker_after_exception returns ('error', None, ...); orchestrator._debate_active was False, export_partial_checkpoint() returned None and the outputs dir was empty. gui/app.py only calls persist_runtime_archive when runner.status == 'finished'. gui/interventions.py also calls provider.stop() on every accepted intervention, so in the GUI each one aborts the in-flight speech and takes the 2-step detour. README line 26 says 'you can interrupt at any time'. Via run_debate() the same case returns success False with an _aborted archive. Two details differ from the write-up and do not change the verdict: at exactly 4 interruptions the Judge message was already in the checkpoint (the run is still reported failed); at 8 interruptions one speech was also missing (14 of 15, 117 of 120). Critical stands: transcript and conclusion are lost on the GUI path for a headline feature. |
| DTR-02 | CONFIRMED | Line 1036 is as quoted. Executed: four GUI-style workers (same calls as gui/app.py:1020-1036) had 4 debates in flight at once with MAX_CONCURRENT_DEBATES = 2, and both slots of the semaphore were still free. grep finds no try_acquire_debate_slot, stop_all_providers, start_investigation or _debate_active in gui/; the only GUI limit is one running debate per Streamlit session. start_investigation is called only at orchestrator.py:582 inside run_debate(), and MemoryClient._topic is set only there, so the GUI falls to the lazy path at utils/memory.py:596 ('Untitled debate'). _debate_active is set only inside run_debate() (orchestrator.py:603), so export_partial_checkpoint() returns None for GUI debates (observed None in the replay). The comment at gui/app.py:2437 credits run_debate's finally block, which the GUI never reaches. tests/test_stop_and_abort.py has 7 orchestrator.run_debate() calls; no test drives run_debate_thread/debate_worker, and tests/test_gui_hardening.py:1150 itself says it tests 'the path the GUI worker mirrors'. README line 108 states the 2-debate cap. I did not re-run the memory-title case with a fake repo; that part rests on the static read. |
| DTR-03 | CONFIRMED | Line 821 is as quoted. The single test fails with 'assert 0 == 2'. git grep finds that sentence at agents_debate/agents/debate_agent.py:206 on main 981a27c and only in the test at f6d2a8d, so the fake LLM no longer raises. <review-scratch>/ad-pytest-full.log ends '24 failed, 979 passed'; its errors include 7x 'cli has no attribute ClaudeCodeProvider' and 8x lambda TypeErrors against check_environment(provider_type=...), plus the Trivy date tripwire. black 26.10.1 --check on agents_debate/ gui/ tests/: 13 files would be reformatted. ruff: 3 F841 errors in tests (run with local ruff 0.17.1, CI pins 0.16.10; F841 is in both). Hosted CI agrees: PR #2 head is f6d2a8d and its 'test' job is failing now (so are 'secrets' and 'container-audit'). One count is off: commit 5503ef7 touched 6 test files, not 7 (28 product files is right). The 'merged unnoticed' scenario needs someone to merge over a red check, but the measured facts hold and High fits a gate that cannot currently signal a new regression. I did not classify each of the 24 failures individually. |
