# 41 · Fix list (part 1 of 2)

Every finding with its own fix, grouped by root cause, in plan order (waves 0 to 2 in this file). Paths: `AD/` = agents_debate, `AM/` = agents_memory. '(ruling)' marks a severity set by a [coordinator ruling](01-findings-register.md#coordinator-rulings).

Parts: [1](41-fix-list.md) · [2](42-fix-list-part-2.md)

## Wave 0 · Owner actions (no code)

### RC-01 · Leaked credentials are still in git history and rotation was never confirmed

Severity Critical · AD · plan rows 0.1, 1.14

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DSEC-01 | Critical | `AD/docs/issues/README.md:28` | Rotate the Firecrawl key and every Feishu app secret that the history scan flags at the providers, then write the date in docs/issues/README.md row I-001. Rewriting history is optional once the values are dead. | 0 code lines; 1 doc line |
| CRIT-CON-02 | Medium | `AD/.github/workflows/ci.yml:131` | After rotation is recorded in I-001, add a reviewed baseline file of known history hits (`<blob id> <path>` rows) and make scan_history skip them; add one self-test that a blob outside the baseline still fails. The other choice is to rewrite history with git filter-repo and force-push; that is the owner's call and it breaks open clones and PR #2. Check the four docs/feishu_setup_guide.md hits first: by shape they look like placeholders. | about 12 lines in scripts/scan_secrets.py, 1 baseline file with 3 blob ids, 1 self-test |

## Wave 1 · Make PR #2 green and safe (AD, no rebuild)

### RC-02 · The fourth human interruption crashes a debate (graph step budget counts speeches only)

Severity Critical · AD · plan rows 1.6, 5.4

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DCQ-03 | Critical (ruling) | `AD/agents_debate/orchestrator.py:57` | Treat the limit as a runaway guard, not a schedule: `return 10 * max(1, agent_count) * max(1, max_rounds) + 50`. Add a test with ten interrupts that must still reach the judge. | 1 line plus 1 test |
| DTR-01 | Critical | `AD/agents_debate/orchestrator.py:57` | Give interruptions their own budget and stop accepting them when it is used up: add `MAX_INTERVENTIONS_PER_DEBATE = 50` to core/config.py, return `2 * agents * rounds + 10 + 4 * MAX_INTERVENTIONS_PER_DEBATE` from graph_recursion_limit, count accepted interventions in MessageGateway and return False (the GUI and Feishu already show a rejected message) past the cap. Add one test that sends 10 interruptions into a 3x5 debate and expects 15 speeches and a Judge message. | about 15 source lines, about 30 test lines |

### RC-07 · The Claude debater sandbox is a block list of seven tools; the operator's own tools and settings load

Severity Critical · AD · plan rows 1.4, 1.13

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-02 | Critical (ruling) | `AD/agents_debate/providers/claude_code_provider.py:75` | Turn the block list into an allow list: pass the CLI's built-in tool selection with only WebSearch (or none when search is off), ignore user MCP config, and load no user or project settings. Keep the deny list as a second lock. Add a test that asserts the exact argv. | about 10 lines plus one test |
| DISC-02 | Critical (ruling) | `AD/agents_debate/providers/claude_code_provider.py:75` | Switch to an allowlist: pass `--tools WebSearch` (or `--tools ""` when search is off), `--strict-mcp-config` with an empty MCP config, and `--permission-mode dontAsk`; remove 'search MCPs' from provider_rules.py:7 and provider_agent.py:266,271. Add a test that asserts these argv items. | about 12 source lines, 1 test |
| DSEC-02 | Critical (ruling) | `AD/agents_debate/providers/claude_code_provider.py:75` | Switch to an allowlist: pass `--tools WebSearch` (or `--tools ""` when research is off), add `--strict-mcp-config` and `--setting-sources ""`, and delete DEFAULT_DISALLOWED_TOOLS and the 'search MCPs' wording. As a same-day stopgap add Grep, Glob, NotebookEdit to the list. Add one acceptance probe that asks a real debater to print a canary file outside the scratch directory and fails if it can. | about 15 lines changed, about 10 deleted, 1 probe script |
| CRIT-CON-01 | High | `AD/agents_debate/providers/claude_code_provider.py:93` | Until the allow list sandbox lands, put the default back: `web_search: bool = False`, add "WebSearch" back to DEFAULT_DISALLOWED_TOOLS, make the CLI flag opt-in (`--web-search`), default DEBATE_WEB_RESEARCH to 0, default the GUI toggle to off, restore the opt-in test, and restore the deleted rule sentence in CLAUDE.md and AGENTS.md. If the owner wants search on by default, ship that in the same change as the allow list, never before it. | about 12 source lines, 1 test restored, 4 doc lines |

### RC-03 · The branch under review is red: 24 failing tests, lint and format errors, expired scan exceptions

Severity High · AD · plan rows 1.1, 1.2, 1.14

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DIFC-03 | High | `AD/tests/test_cli_arguments.py:181` | Update the test doubles (`lambda *_: True`, patch `cli.create_provider`, let the quick_debate double accept keyword arguments, add one input line for the brief) and move the check_environment block at cli.py:118-120 above the brief prompt at cli.py:115. | about 25 lines in tests, 4 lines moved in cli.py |
| DTR-03 | High | `AD/tests/test_citation_check.py:821` | Before merge: key the fake LLM on a marker the test controls (for example raise when the system prompt starts with 'You are a research analyst'), change the 8 `lambda: True` patches to `lambda *_a, **_k: True`, patch `cli.create_provider` instead of `cli.ClaudeCodeProvider`, update the 6 prompt and limit expectations, decide whether `system_rules` belongs in archives and record it in the contract test, then run `black` and remove the 3 unused variables. | about 120 test lines, 3 source lines, plus mechanical formatting of 13 files |
| DCQ-11 | Medium | `AD/tests/test_citation_check.py:822` | Make the stub match a stable marker (`"research analyst preparing evidence"`). Delete the unused `system_search_rule` assignment (provider_agent.py:265-269). Add `readiness()` to the AgentProvider base class with a default built on is_available(), which clears the cli.py:63 error and the getattr dance at orchestrator.py:286. | 1 test line, -5 lines, +6 lines |
| DISC-12 | Medium | `AD/tests/test_citation_check.py:821` | Make the fake fail on a stable signal, not prose: raise when system_prompt starts with 'You are a research analyst', and return the judge text when system_prompt is the judge prompt. Better: delete the legacy research path together with DebateAgent (D6). | 4 test lines |
| DTR-10 | Medium | `AD/.trivyignore.yaml:10` | Direction: Rebuild the image, rescan, delete the exceptions for CVEs that Debian has fixed, and renew only the rest with a new date and a named owner. First check: Run `docker build -t agents-debate:ci .` and `trivy image --scanners vuln --pkg-types os --severity HIGH,CRITICAL agents-debate:ci` without the ignore file and compare the result with the eight IDs. |  |
| DSEC-12 | Low | `AD/tests/test_gui_hardening.py:384` | Add 'system_rules' to the omitted set in that test (custom prompts are deliberately not archived, per export.py:133). | 1 line |

### RC-04 · A failed CLI call is returned as a normal speech, so the circuit breaker never trips

Severity High · AD · plan rows 1.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DCQ-01 | High | `AD/agents_debate/agents/provider_agent.py:209` | Raise instead of return: `raise RuntimeError(result.error)` at provider_agent.py:209 and feishu_provider_agent.py:201. agent_node's catch-all already writes '(Speech failed;', counts the failure, opens the circuit, and export marks the run aborted. Update the three tests that pin the fake speech. In ClaudeCodeProvider._parse_output treat `is_error: true` as failure. | about 6 source lines, about 12 test lines |
| DISC-01 | High | `AD/agents_debate/agents/provider_agent.py:209` | In both files replace the return with `raise RuntimeError("provider speech failed")`. The catch-all in agent_node.py:557 already counts failures, opens the circuit and writes the '(Speech failed; ...)' message that export.py recognises. Update the tests that assert the old string (tests/test_contract_validator.py:108,117,132; tests/test_speech_precheck.py:111; tests/acceptance/scripts/w04_cli_speech_failure.py:151,169) and add one breaker test that uses a real ProviderAgent with a failing provider. | 2 source lines changed, about 15 test lines |

### RC-05 · A failed or stopped debate reports success

Severity High · AD · plan rows 1.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DIFC-04 | High | `AD/agents_debate/orchestrator.py:624` | Return `"success": not partial_run` plus a new `"status"` field (completed, aborted, stopped, failed, refused) and an `error` text for partial runs. Make cli.py exit 3 for aborted or stopped and 1 for failed in all three modes. Update the two tests and docs/api.md:34-42. | about 15 lines of code, 2 test asserts, 1 doc paragraph |

### RC-08 · The Codex debater has a shell and can read the whole disk

Severity High · AD · plan rows 1.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DISC-03 | High | `AD/agents_debate/providers/codex_provider.py:137` | Direction: Give both CLIs one policy: no shell, no file read, web search only. For Codex either turn the shell tool off by config or run the CLI inside an OS sandbox or container that mounts only the scratch directory. First check: On a throwaway account run `codex exec --sandbox read-only` with a prompt that asks it to print a canary file placed in the home directory. If the canary appears in the last message, the hole is confirmed and the provider should be disabled for Feishu debates until fixed. |  |
| DSEC-03 | High | `AD/agents_debate/providers/codex_provider.py:137` | Direction: Remove the shell from the Codex debater (it only needs web search) or run it as a separate OS user or container that can see nothing but its own login. Until one of these is proven, mark Codex 'trusted topics only' in README and CLAUDE.md. First check: Put a canary file in the home directory, run one `codex exec --sandbox read-only` speech that is asked to print it, and see whether the text comes back. Then check `codex features list` for a switch that disables the shell tool. |  |

### RC-11 · The debate's default memory identity is refused by agents_memory 0.3, so memory is silently off

Severity High · AD · plan rows 1.8, 8.1

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-01 | High | `AD/agents_debate/utils/memory.py:87` | Make the default scope legal: tenant equal to user for the CLI (one personal scope) and tenant = user = web_<hmac> for the GUI, or a provisioned team_ tenant with a member row. Print a different warning when the store answers NOT_FOUND. Add one un-mocked seam test that runs when AGENTS_MEMORY_TEST_QA_DSN is set. | about 15 lines plus one test |
| ARCH-01 | High | `AD/agents_debate/utils/memory.py:87` | Make the scope a valid personal scope: default the tenant to the user value in MemoryConfig (core/config.py:122) and MemoryClient (utils/memory.py:87), and set memory_config.tenant = memory_user in gui/auth_identity.py:81. Add one database-backed test to the agents_memory local gate that drives the exact calls agents_debate makes as am_app with RLS on. Move old rows to the new tenant once over the owner connection. | about 8 lines in AD, one test of about 40 lines in AM, one data note |
| DSEC-04 | High | `AD/agents_debate/utils/memory.py:87` | Direction: Give the debate a real memory identity: either a team workspace (tenant 'team_<id>' with the debate user as a member) or, better, go through the memory HTTP/MCP front door with AGENTS_MEMORY_API_KEY so the memory layer decides the scope. Make the warning say 'scope refused' when the error is NOT_FOUND. First check: Run examples/verify_memory_integration.py against a v0.3.1 QA database (AGENTS_MEMORY_TEST_QA_DSN) and read whether client.enabled is True. |  |
| DUI-01 | High | `AD/gui/app.py:849` | Short term: add a 'Use shared memory' checkbox on Configure. When there is no signed-in identity, disable it with a one-line reason and set config.memory.enabled = False so the debate still starts. Do not show the green 'ready' banner when Start will fail. Move the two error sentences into the string table. Real fix: built-in sign-in, so an identity always exists. | small (about 20 lines) for the switch; large for sign-in |
| MEMA-01 | High | `AD/agents_debate/core/config.py:122` | Make the debate identity a valid personal scope: default tenant equal to user in config.py:122-123 and memory.py:87-88, set memory_config.tenant = memory_user at gui/auth_identity.py:81, and catch the refused-scope error on its own so the warning says why. Update docs/agents_memory_integration.md:85-86. | about 12 lines plus docs |
| MSEC-03 | High | `AD/agents_debate/utils/memory.py:87` | Stopgap: make the default user equal to the tenant in memory.py and core/config.py, and make the warning say the identity was refused. The real fix is MSEC-02, where the identity comes from the key. | 2 lines plus the doc table |
| USER-03 | High | `AD/agents_debate/core/config.py:122` | Make the personal scope legal: default tenant equal to user (both "agents_debate"), and set memory_config.tenant = memory_user in gui/auth_identity.py:81. Update the two test asserts. Add one contract test that runs against a real agents_memory database. Rows written under the old pair need a one-off owner-side move. | about 10 lines plus tests |
| USER-04 | High (ruling) | `AD/gui/app.py:849` | In gui/auth_identity.py, when neither AGENTS_DEBATE_TRUSTED_USER_HEADER nor AGENTS_DEBATE_USER_ID_SECRET is set, treat the GUI as single-user: keep the configured scope, turn the semantic index off and return True. Keep the fail-closed path when either variable is set. Move the two error strings into LANGUAGES. | about 8 lines plus 1 test |
| USER-08 | Medium | `AD/README.md:168` | Change the four doc lines to end in /agents_memory. Print which step failed (import, connect, schema missing, scope refused) without the exception text. | 4 doc lines plus about 10 code lines |

### RC-13 · What a debate stores is wrong: speech fragments as findings, a template as decided, every citation uncertain

Severity High · AD · plan rows 1.8, 7.5, 8.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-05 | High (ruling) | `AD/agents_debate/utils/memory.py:342` | Store the conclusion as claimed, not verified. Carry agent, stance and status into the recalled line and rename the header to 'Unverified claims from earlier debates'. Skip rows whose detail.agent is a devil's-advocate role if that role exists. | about 12 lines |
| ARCH-02 | High (ruling) | `AD/agents_debate/nodes/judge_node.py:212` | Add `decided: bool = True` to MemoryClient.close_investigation and pass False from the fallback branch at judge_node.py:212, so the template is stored with status claimed (open) or not at all. | about 6 lines plus one test |
| MEMA-04 | High | `AD/agents_debate/utils/memory.py:386` | In record_citation pass stance='support' (a speaker cites a source to back its own claim). Give record_claim_provenance a stance parameter with the same default. | 3 lines plus 1 test |
| MEMA-06 | High (ruling) | `AD/agents_debate/utils/memory.py:338` | Direction: Add a findings.resolve verb in agents_memory: append a finding_resolved event and update the projection row's status and reason. At close, the judge resolves each claim as decided, ruled out or still open, and stores the full verdict in detail.full_text. First check: Confirm a later event may update a projection row; redaction already does this for claim_content (am extensions/memory/repo_redact.py). | about 60 lines in agents_memory (the verb registry gives MCP, HTTP and CLI), about 40 in agents_debate |
| ARCH-05 | Medium | `AD/agents_debate/nodes/agent_node.py:54` | Write one finding per tagged reason paragraph instead of one per speech prefix, with detail {agent, stance, round}. Pass the speaking agent's stance into record_citation. When the judge marks a claim refuted, call record_ruled_out. | about 60 lines plus tests |
| CRIT-DOC-02 | Medium | `AD/agents_debate/nodes/judge_node.py:70` | When building the text that goes to memory, replace the last-position line of agents with `agent_state.get("is_human")` by a fixed note such as '(human statement kept in the local archive only)'. For the LLM judge branch (judge_node.py:195) either drop human messages from the memory copy or change the docs to say a summary may include them. Add one test next to tests/test_memory_recall.py:175 that runs the judge with a human debater. | about 8 code lines and 1 test of about 20 lines |
| MEMA-05 | Medium | `AD/agents_debate/nodes/agent_node.py:54` | Direction: Carry the claim graph in the existing detail JSON, with no migration: kind, agent, stance, round, replies_to (the event_id record_finding already returns) and relation (attack, support, concede, question). Have recall return these rows as a claims list. Call record_ruled_out for rejected lines of argument. First check: Check whether the debate state already knows which earlier message a speech answers (grep agents_debate/core/state.py and nodes/moderator_node.py for a reply or target field). If not, the agent prompt must ask for it. | about 60 lines in agents_debate, about 40 in agents_memory |

### RC-14 · Recall ignores the topic, returns the running debate to itself, and drops who said what

Severity High · AD · plan rows 1.8, 8.2

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DTR-08 | High (ruling) | `AD/agents_debate/utils/memory.py:458` | Add `if investigation_id == self.investigation_id: continue` at the top of the loop, and one test where the fake repo lists the live investigation. | 2 source lines, about 15 test lines |
| MEMA-03 | High | `AD/agents_debate/utils/memory.py:458` | In get_relevant_claims: skip the investigation whose id equals self.investigation_id, skip investigations whose finding_count is 0, read only the decided axis, and keep an investigation only when its title shares at least two content words with the topic. Add two tests for the two cases above. | about 15 lines plus 2 tests |
| USER-06 | High | `AD/agents_debate/utils/memory.py:458` | In the fallback keep only decided and still_open rows, prefix each with the old debate title plus the agent and stance from the finding detail, and skip investigations whose title shares no content word with the topic. Write last_memory_summary into the archive under memory.context_used. | about 25 lines plus 1 test |

### RC-16 · Without a model API key (the intended setup) there is no synthesis, and the conclusion never reaches Feishu

Severity High · AD · plan rows 1.9, 3.1, 7.5, 10.1

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DCQ-06 | High | `AD/agents_debate/nodes/judge_node.py:193` | Work out `conclusion` first (LLM answer, or build_fallback_conclusion on any failure), then run one shared tail: print, send to Feishu, close memory, append the Judge message. This also removes the RuntimeError used as control flow at line 174 and the copied tail. | about +8 / -25 lines |
| DISC-05 | High (ruling) | `AD/agents_debate/nodes/judge_node.py:58` | Let the judge use the debater CLI when no flow-control LLM exists: pass a provider (web search off) into JudgeNode and call `provider.call_agent(prompt, system_prompt=JUDGE_SYSTEM_PROMPT)` before falling back to the template. Add fixed sections to CONCLUSION_PROMPT_TEMPLATE: agreed, contested, conceded, unanswered attacks, blind spots. | about 30 lines in judge_node.py and orchestrator.py, 1 test |
| DISC-07 | High | `AD/agents_debate/nodes/judge_node.py:193` | Build the conclusion in try/except, then run the shared tail once (print, create message, send to Feishu, close memory). This removes the duplicated block. | +1 line minimal, or about -15 lines when the two branches are merged |
| USER-01 | High | `AD/agents_debate/nodes/judge_node.py:173` | In JudgeNode, when llm_client is None and the debate uses a CLI provider, send the existing CONCLUSION_PROMPT_TEMPLATE through that provider: create_provider(provider_type, web_search=False).call_agent(prompt, system_prompt=get_system_prompt("judge")). Keep the heuristic only when that call fails. Pass provider_type into JudgeNode at orchestrator.py:470. | about 30 lines plus 1 test |

### RC-20 · One process-wide, one-slot message gateway: human messages are lost, a stop sticks forever, control routes steer nothing

Severity High · AD · plan rows 1.7, 5.4, 5.6, 10.1

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-09 | High (ruling) | `AD/agents_debate/core/message_gateway.py:63` | Keep pending interrupts in the bounded queue the gateway already has for mentions and hand them over in order. When the gateway rejects a message, reply in the chat that it was too long. | about 20 lines |
| EXCH-04 | High | `AD/agents_debate/core/message_gateway.py:63` | Replace the four interrupt_* fields with one bounded deque (maxlen 50) of {message, source, target_agent, sender}. check_interrupt returns the head, clear_interrupt pops it, interrupt_requested becomes a property. In both Feishu transports, reply in the chat when request_interrupt returns False. | about 40 lines |
| ARCH-08 | Medium | `AD/agents_debate/orchestrator.py:195` | Default to a new MessageGateway() per orchestrator. In cli.py interactive mode and in the Feishu example pass get_message_gateway() on purpose, after calling reset() on it. | about 8 lines plus one test |
| DCQ-08 | Medium | `AD/agents_debate/orchestrator.py:195` | In setup(), create a fresh MessageGateway unless one was injected, and register it as the process's current gateway (a small set_message_gateway) so webhook and CLI commands reach the live debate. Move the stop check above start_investigation. | about +12 / -8 lines |
| DCQ-09 | Medium | `AD/agents_debate/nodes/agent_node.py:363` | Add `pop_pending_message(agent_name)` to the gateway that removes and returns one valid message, and use it in the node. The moderator's has_pending_messages priority check already brings the agent back for the rest. | about +10 / -8 lines |
| DIFC-01 | Medium | `AD/agents_debate/server/webhook_server.py:504` | Make the control routes look up live debates instead of the global gateway: orchestrator.py:62 already keeps `_LIVE_ORCHESTRATORS`. Act on the orchestrator whose `_debate_active` is true, return 409 `no_active_debate` when there is none, and correct the sentence in docs/api.md:146-149. | about 30 lines in webhook_server.py, 3 lines in docs/api.md, 2 tests |
| DIFC-06 | Medium | `AD/agents_debate/orchestrator.py:587` | Give each orchestrator its own gateway by default (`message_gateway or MessageGateway()`), and let commands.py and the control routes find the active debate through the live-orchestrator registry. Stop-gap: call `self.message_gateway.reset()` on every exit path of run_debate and move the stop check above start_investigation. | about 8 lines for the stop-gap; about 25 lines for per-debate gateways |
| DISC-11 | Medium | `AD/agents_debate/nodes/agent_node.py:382` | Join all pending mention texts into the one extra_context passed to the agent (one reply that answers each), and append each mention to the transcript as a Human message. | about 10 lines, 1 test |
| DTR-05 | Medium | `AD/agents_debate/nodes/agent_node.py:465` | In agent_node.py add the pending `interrupt_message` to the messages of the normal fall-through return. In MessageGateway replace the four `interrupt_*` fields with a `collections.deque(maxlen=50)` and let `check_and_clear_interrupt` pop from the left. | about 25 source lines, about 20 test lines |
| DTR-06 | Medium | `AD/agents_debate/orchestrator.py:587` | Direction: Give each debate its own gateway and let the CLI, the webhook server and the Feishu long-poll client look the gateway up by debate id instead of using one global. First check: List the nine `get_message_gateway()` call sites (commands.py, webhook_server.py, feishu_longpoll_client.py, three agents, moderator_node.py) and confirm each has a debate id or an orchestrator in reach. Stop-gap that is safe today: in `setup()`, call `self.message_gateway.reset()` when no orchestrator in `_LIVE_ORCHESTRATORS` has `_debate_active` set (4 lines). |  |
| DUI-06 | Medium | `AD/gui/interventions.py:30` | Offer two clear choices in the bar: 'Add after this speech' (default, does not stop anything) and 'Interrupt now' (says 'this discards the speech in progress'). Ask for confirmation on Stop Debate. Note that gui/app.py:83 hides every dialog, so that rule must go first. | medium |
| EXCH-09 | Medium | `AD/agents_debate/server/webhook_server.py:504` | Direction: Keep a dict of gateways keyed by the debate thread id (get_message_gateway(debate_id)), put the id in control routes (/api/debates/{id}/control/stop) and map each Feishu chat id to one debate id. First check: Confirm that the GUI and the Feishu entry point host at most one debate per process today, so the change can land before the start-debate API without breaking them. | about 40 lines |
| EXCH-10 | Medium | `AD/agents_debate/nodes/agent_node.py:341` | Add an optional `sender` to request_interrupt and the queue item; both transports pass the Feishu display name or open id; agent_node writes it into the message metadata and into the '[Interrupt from <sender>]' prefix. | about 15 lines |

### RC-21 · The Feishu inbound door: any chat member can stop or steer, requests never expire, tokens are off on loopback

Severity High · AD · plan rows 1.9, 10.1

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-04 | High | `AD/agents_debate/providers/feishu_provider.py:240` | Read chat_id from message first. In the webhook drop events whose chat_id is not FEISHU_GROUP_CHAT_ID. Run slash commands only for sender open_ids on a small allow list from the environment. | about 15 lines |
| DSEC-06 | High (ruling) | `AD/agents_debate/server/webhook_server.py:391` | Read chat_id from message.get('chat_id'); in the webhook drop events whose chat_id differs from FEISHU_GROUP_CHAT_ID when that is set; optionally limit /stop and /pause to an allowlist of sender open_ids. | about 8 lines plus 1 test |
| ADV-03 | Medium | `AD/agents_debate/server/webhook_server.py:548` | Delete the loopback exemption: always pass strict_bot_tokens=True in run_server. A bot with no token then answers 503, as it already does off loopback. | 1 line plus test updates |
| ADV-10 | Medium | `AD/agents_debate/providers/feishu_provider.py:417` | Reject a signed request whose timestamp is more than 300 seconds from now, and also drop message events whose create_time is older than the same window. | about 6 lines |
| DSEC-07 | Medium | `AD/agents_debate/server/webhook_server.py:324` | In the signature branch reject when abs(time.time() - int(timestamp)) > 300; in strict mode require an encrypt key for message events. | about 6 lines plus 1 test |
| DSEC-08 | Medium | `AD/agents_debate/server/webhook_server.py:548` | Pass strict_bot_tokens=True always in run_server and delete the loopback special case and its wording; tests pass strict_bot_tokens=False explicitly already. | about 4 lines deleted, 1 test updated |

### RC-22 · The Feishu agent stack is a drifted copy: wrong interrupt class, dropped memory, fixed bot names, two dispatchers

Severity High · AD · plan rows 1.9, 5.6, 10.1

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ARCH-06 | High (ruling) | `AD/agents_debate/agents/feishu_agent.py:13` | Define InterruptException once in agents/base.py. Delete the classes at feishu_agent.py:13 and agent_node.py:20 and import the single one in agent_node.py, feishu_agent.py and feishu_provider_agent.py. | about 6 lines plus one test |
| DCQ-04 | High | `AD/agents_debate/agents/feishu_provider_agent.py:131` | Make FeishuProviderAgent a subclass of ProviderAgent that only overrides delivery (send to Feishu, then the delay). Delete its own _build_instruction, _build_system_prompt, _build_full_persona and callback code. Stopgap if the merge must wait: pass memory_context through and reuse ProviderAgent's memory block. | about -250 lines (stopgap: +8 lines) |
| DCQ-05 | High | `AD/agents_debate/agents/feishu_agent.py:13` | Keep one definition in a new agents_debate/core/errors.py and import it in agent_node.py, feishu_agent.py and feishu_provider_agent.py. Add a one-line identity test. | about +6 / -6 lines |
| DISC-06 | High | `AD/agents_debate/agents/feishu_provider_agent.py:111` | Delete FeishuProviderAgent._build_instruction and _build_system_prompt and reuse ProviderAgent's (move the better Feishu stage tasks into the shared one). Minimal alternative: add the memory block to the Feishu instruction. | minimal: +10 lines; proper: about -120 lines |
| ARCH-07 | Medium | `AD/agents_debate/agents/feishu_provider_agent.py:131` | Make FeishuProviderAgent a subclass of ProviderAgent that overrides one `_deliver(response)` hook: the pre-send mention check (using the agent names in the debate state, not a fixed list) and the Feishu send. Delete the copied generate_response, _build_instruction and _build_system_prompt. | removes about 300 lines, adds about 40 |
| DIFC-07 | Medium | `AD/agents_debate/server/webhook_server.py:396` | Make each cmd_* function in commands.py return its text (and keep logging it), make handle_command return that text, and send it as the reply in both transports. | about 25 lines |
| EXCH-06 | Medium | `AD/agents_debate/providers/feishu_longpoll_client.py:236` | Move the routing into one function dispatch_human_message(gateway, content, mentions, name_map, sender) next to MessageGateway. Call it from both transports. Delete the `or name` fallback and the two copies. | about +45 / -100 lines |
| EXCH-07 | Medium | `AD/agents_debate/agents/feishu_provider_agent.py:230` | Loop over the real participants instead of the literal: `for agent_name in state["agents"]:` in both files. | 2 lines |
| EXCH-08 | Medium | `AD/agents_debate/providers/feishu_provider.py:202` | Direction: Send through the im/v1 messages endpoint with one uuid per piece, reused on retry. On a failed later piece, post a short 'speech incomplete' note so the group and the transcript agree. First check: Confirm in the Feishu send-message reference that the uuid request field dedupes repeats (not checked here: no network allowed). | about 15 lines |

### RC-29 · GUI setup traps: .env is never loaded, and the install guide binds the unauthenticated GUI to every interface

Severity High · AD · plan rows 1.11, 6.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| USER-05 | High | `AD/gui/app.py:2374` | Call load_dotenv() at the top of the GUI entry point, as cli.py:406 does. | 2 lines plus 1 test |
| USER-07 | High | `AD/docs/installation.md:39` | Add `[server]` and `address = "127.0.0.1"` to .streamlit/config.toml so every documented command is safe, then drop the flag from the docs. | 2 lines |

### RC-31 · The GUI is a one-person, one-tab tool: one browser session owns the debate, a refresh detaches it, and a human debater must sit at the server's terminal

Severity High · AD · plan rows 1.11, 6.2, 6.3, 6.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DUI-02 | High | `AD/gui/app.py:668` | Make the debate a server-side room: room id, owner, members with roles (owner, participant, viewer), presence list, invite link. Put start, speak, pause, stop and read behind one service that the GUI, CLI, API and MCP all call; today the page code runs the engine itself (gui/app.py:877 and :1036). Short term: let any session that holds the run id attach read-only, as the comments already say, and write the archive from the worker thread. | large (new service and data model); small for read-only attach plus worker-side archive |
| CRIT-CON-03 | Medium | `AD/agents_debate/agents/human_agent.py:115` | HumanAgent takes its turn from the per-debate inbox that information-exchange proposes (message envelope with sender id and deadline). The terminal becomes one client of that inbox. Setup fails when a human seat is configured and no input channel is attached. | about 60 source lines and 2 tests (estimate; depends on the inbox design) |
| CRIT-COV-01 | Medium | `AD/gui/app.py:668` | For runs with no proxy principal, prove ownership with an unguessable per-run owner token instead of the Streamlit session id: create `secrets.token_urlsafe(32)` in start_debate, store it in the runtime entry and in `st.query_params`, and accept it in owned_by_current_request with hmac.compare_digest. Keep the principal rule unchanged. Flip the assertion at tests/test_gui_hardening.py:958 and add one test for a wrong token. Long term this is replaced by real user sessions in the new design. | about 25 lines (gui/app.py about 15, tests about 10) |

### RC-06 · Failure causes are thrown away; one debug line prints agent names

Severity Medium · AD · plan rows 1.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DCQ-07 | Medium | `AD/agents_debate/nodes/agent_node.py:558` | Add one helper, for example agents_debate/utils/diagnostics.py `log_failure(logger, what)`: always log the exception type and stack frames (no message text, so no payload leaks); log the full text only when DEBATE_DEBUG=1. Pass AgentResult.error to it (those strings are already fixed and safe). Keep the last 2 KB of CLI stderr for DEBUG. Replace the 29 'details omitted' sites with the helper. | about +30 lines for the helper, 29 one-line edits |
| DTR-11 | Medium | `AD/tests/test_circuit_breaker.py:41` | Delete the three-line debug print at agent_node.py:317-319 and pass `message_gateway=MessageGateway()` in `run_times` so the test uses the production wiring. | 3 lines removed, 2 test lines changed |

### RC-09 · Child-process handling: Codex can block forever on stdin; a stop can be missed for a whole speech

Severity Medium · AD · plan rows 1.5, 3.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-07 | Medium | `AD/agents_debate/agents/provider_agent.py:170` | Right after registering the two callbacks, check gateway.check_stop() and gateway.check_interrupt(); if either is set, raise the existing 'speech aborted by interrupt' error. Do not retry a timeout when stop is set. | about 6 lines |
| CRIT-COV-02 | Medium | `AD/agents_debate/providers/claude_code_provider.py:28` | Add "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR" and "NO_PROXY" to _CLAUDE_CHILD_ENV, and "NO_PROXY" to _CODEX_CHILD_ENV. Add one test like tests/test_codex_provider.py:41-46 that sets the names and reads them back. Document the token path in docs/DEPLOYMENT.md next to the systemd section. | about 20 lines (2 providers 4 lines, 1 test about 12, docs 4) |
| DTR-04 | Medium | `AD/agents_debate/providers/codex_provider.py:168` | Move the Popen, reader thread, writer thread and deadline loop out of ClaudeCodeProvider._run_cli into one helper in providers/base.py and have both providers call it; this deletes about 60 lines from codex_provider.py. Copy the five process tests (timeout, stop kills child, non-zero exit, oversized output, invalid encoding) to run against both providers with `pytest.mark.parametrize`. | about 60 lines removed, 15 added, about 40 test lines |

### RC-15 · One failed memory call turns memory off for the rest of the debate and the run still reports success

Severity Medium · AD · plan rows 1.8

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-08 | Medium | `AD/agents_debate/utils/memory.py:565` | Disable only after three failures in a row, always attempt the final conclusion write, and put memory_status (writes ok, writes failed, disabled at) in the run result and the export. | about 15 lines |
| MEMA-09 | Medium | `AD/agents_debate/utils/memory.py:565` | Count consecutive failures, disable only after three, reset the count on success, and let close_investigation always try once. Adjust test_memory_write_failure_disables_memory_but_keeps_speech. | about 10 lines plus 1 test edit |

### RC-25 · CLI traps: typos exit 0 and run nothing, two readers on one terminal, documented commands that do nothing

Severity Medium · AD · plan rows 1.12

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DIFC-05 | Medium | `AD/agents_debate/cli.py:435` | Use one argparse parser with subcommands and allow_abbrev=False (the style agents_memory already uses in extensions/memory/cli/tree.py:146). Smallest step today: after line 435, call `parser.error(...)` when `remaining` is not empty and --quick is not set, and exit 1 instead of 0 at cli.py:453 when a debate was requested but did not run. | 6 lines for the stop-gap; about 60 lines net for the subcommand parser, deleting the second parser in quick_mode |
| DIFC-08 | Medium | `AD/agents_debate/cli.py:203` | Do not start the control thread when any configured agent is human (`not any(a.is_human for a in agent_configs)`), and say so in the hint. The human prompt already accepts typed input each turn. | 2 lines |
| DIFC-11 | Medium | `AD/agents_debate/server/webhook_server.py:486` | Return 422 when a non-empty body is not a JSON object and 413 when message is longer than MAX_INTERRUPT_CHARS; accept `Authorization: Bearer` as well as X-Debate-Token; return errors as {"error": {"code", "message"}}. Put new routes under /v1. | about 15 lines |
| USER-09 | Medium | `AD/agents_debate/cli.py:435` | Use one argparse parser with subcommands (run, demo, list, show, doctor). A bare topic means run. Delete the second parser in quick_mode. Exit 2 when input is closed. Print speeches = agents x rounds and the time range before starting. | about 60 lines changed, net smaller |
| USER-10 | Medium | `AD/README.md:151` | Add the mode and --confirm-live to the doc lines (README.md:151, README_zh.md:150, feishu_setup_guide.md:143 and 149, CLAUDE.md:46, AGENTS.md) and remove the two MiniMax lines from HOW_TO_DEBATE.md. | about 8 doc lines |
| DTR-12 | Low | `AD/agents_debate/cli.py:116` | Move the `check_environment(provider_type)` block above the first prompt in `interactive_mode`, so the check runs before any question is asked. | 4 lines moved |

### RC-28 · Secrets sit in config and state as plain strings; debater markdown can load remote images; NAT64 passes the link guard

Severity Medium · AD · plan rows 1.10, 4.6, 9.2

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DSEC-09 | Medium | `AD/gui/app.py:1246` | Before rendering agent, judge and moderator content, turn `![` into `!\[` (one small helper used at the four call sites). | about 8 lines plus 1 test |
| DSEC-10 | Medium | `AD/agents_debate/orchestrator.py:571` | Change the three fields (memory.dsn, memory.api_key, flow_control.api_key and the legacy api_key) to pydantic SecretStr and pass exclude for them in the model_dump at line 571; read them with get_secret_value() at the three use sites. | about 12 lines |
| DSEC-11 | Low | `AD/agents_debate/utils/citation_check.py:122` | Also refuse addresses inside ipaddress.ip_network('64:ff9b::/96') and ports other than 80 and 443. | about 4 lines plus 2 test rows |

### RC-33 · GUI rendering bugs: dollar amounts are drawn as math, raw enum names reach the screen

Severity Medium · AD · plan rows 1.11

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DUI-05 | Medium | `AD/gui/app.py:1246` | Add one helper that replaces '$' with '\$' and use it in all five st.markdown(content) calls. Add one test with the sentence from the demo. | small (about 8 lines) |
| DUI-13 | Medium | `AD/gui/app.py:1238` | Use the stance value and a translated label ('Support', '支持'). Render the opening as a card with three labelled rows (Question, Brief, Participants) built from data, not from a joined string. Move the caption and body inside the chat bubble and always print the body. | small (about 15 lines) |

### RC-53 · Settings and documents promise things the code does not keep: the memory loader turns the debate judge on with another product's key; the local secret scan is not the CI scan

Severity Medium · both · plan rows 1.13, 2.5, 10.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| CRIT-DOC-01 | Medium | `AM/scripts/secrets.sh:120` | In secrets.sh default the provider only when the variable is unset, so blank means off (`[ -z "${MODERATOR_LLM_PROVIDER+x}" ]`). Correct secrets.md:111. Add one blank-provider test in tests/test_secrets_derivation.py. Add one line to agents_debate CLAUDE.md and ENVIRONMENT.md: sourcing the memory repo's loader turns the judge model on. | about 3 script lines, 1 test of about 10 lines, 3 doc lines |
| CRIT-DOC-03 | Low | `AD/AGENTS.md:36` | Change AGENTS.md:36 to name the three commands CI runs, and say that `--history` is expected to fail until I-001 is closed. Mirror the line in CLAUDE.md and CONTRIBUTING.md, which do not mention the scan at all. | about 4 doc lines |

## Wave 2 · Harden the memory platform the product will stand on (AM)

### RC-40 · An encoded ? or # walks past six gateway deny rules

Severity High · AM · plan rows 2.1

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MSEC-01 | High | `AM/extensions/platform/gateway/policy.py:114` | In _non_canonical also deny '?', '#', ';' and any character below 0x21 or equal to 0x7f. Build the upstream URL from urllib.parse.quote(url_path) in dispatch_ragflow and dispatch_platform. Add the six probes to DENIED_FAMILIES so the existing parametrized tests cover them. | about 6 lines in policy.py and app.py, plus 6 test rows |

### RC-41 · Rate limits count places, not callers: one shared pre-auth bucket, health probes included, settings that never reach the container

Severity High · AM · plan rows 2.2

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MCQ-01 | High | `AM/extensions/platform/rate_limit.py:252` | In RateLimitMiddleware.__call__ move the exempt check above both limiters and add '/ready' to _BREAKER_EXEMPT_PATHS; turn the global bucket off by default (rate_limit_enabled default False, or treat 0 as off) and keep the per-IP window; update the default table in docs/architecture/agent-services.md. Add one test that 30 fast /health calls all return 200. | about 12 lines of code, 1 test, 2 doc lines |
| MTO-03 | High | `AM/deploy/docker-compose.platform.yml:81` | Add four lines to the platform service environment: RATE_LIMIT_PER_SECOND, RATE_LIMIT_PER_MINUTE, RATE_LIMIT_BURST_SIZE and RATE_LIMIT_IP_PER_MINUTE, each as ${NAME:-default}. Add one assertion to tests/test_compose_env.py. | about 6 lines |
| ADV-12 | Medium | `AM/extensions/platform/gateway/proxy.py:71` | Let the gateway honour X-Forwarded-For from a configured trusted-proxy list, reusing client_ip() from rate_limit.py, and document the setting next to the TLS guidance. | about 12 lines |
| MSEC-04 | Medium | `AM/extensions/platform/gateway/proxy.py:71` | Let the ClientAddress middleware take X-Forwarded-For when the peer is in a new AM_GATEWAY_TRUSTED_PROXIES list (reuse rate_limit.client_ip). Apply the per-IP limit only to requests without a valid credential and key signed-in traffic on the credential hash. | about 20 lines |
| MSEC-09 | Low | `AM/extensions/platform/rate_limit.py:401` | Delete the route; tests can call middleware.get_stats() directly. | 5 lines deleted |

### RC-42 · Operations that report success while failing: retention in Docker, restore on a fresh host, the start script, tenant residue

Severity High · AM · plan rows 2.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MTO-01 | High | `AM/deploy/docker-compose.platform.yml:140` | Add AM_RAGFLOW_TOKEN_KEYS and AM_RAGFLOW_TENANT_SALT to the retention service environment. Add "retention" to the loop in tests/test_compose_env.py for those two names. In retention_job.main, exit 2 when the index is live but index.tenants is None, so a half-configured job can never report success. | about 8 lines in 3 files |
| MTO-02 | High | `AM/docs/usage/platform-deployment.md:684` | Insert one step before dropdb: `docker compose ... run --rm provision`. Roles belong to the whole Postgres server, so they survive the dropdb that follows. Add that step to the order check in the mock test, and delete the duplicate recipe in operations.md so there is one runbook. | about 6 lines added, 15 doc lines deleted |
| MTO-09 | Medium | `AM/scripts/start_all.sh:40` | Delete the conda block and the placeholder exports. Start with `${PY:-$REPO_ROOT/.venv/bin/python} -m extensions.platform`, the same default the gate uses. | about 20 lines deleted, 3 added |
| MTO-10 | Medium | `AM/scripts/acceptance/cleanup.py:199` | Direction: Make dropping the index part of retiring a tenant in the product, count leftover ragflow_<user id> indexes in the acceptance residue, and print tenant count against a configured limit in `ragflow_tenants_cli status`. First check: On the QA Elasticsearch, count the ragflow_* indexes and total shards, and compare with the number of rows in agents_memory.ragflow_tenants. |  |

### RC-43 · The search index drifts from the store: failed copies are never retried, any error on delete counts as done

Severity High · AM · plan rows 2.6

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MCQ-02 | High | `AM/extensions/memory/ragflow_index.py:474` | Call resp.raise_for_status() right after the GET in _delete_memory_httpx, remove the 'if resp.status_code == 200:' wrapper and delete lines 474-475. delete_memory already turns the exception into False, which makes retention keep the row and retry next run. Add one test with a 503 transport expecting False. | -4 +2 lines, 1 test |
| MCQ-05 | Medium | `AM/extensions/memory/repo_index.py:114` | Direction: Make the copy repairable before making it durable: add 'am admin index rebuild --workspace <id>' that walks memories, findings, ruled_out and claim_provenance rows and calls the existing upsert_memory (it already deletes then re-uploads, so it is safe to repeat). Later replace the in-memory queue with an outbox table written in the same transaction. First check: With the DB test DSN and the recording index fake, record 3 findings while the fake raises, then confirm no code path ever calls upsert_memory for them again. | rebuild command about 60 lines plus 1 test |

### RC-44 · Recall reads the oldest rows and lists have no limit

Severity High · AM · plan rows 2.7

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MCQ-03 | High | `AM/extensions/memory/repo_reads.py:270` | Change the three SELECTs to 'ORDER BY created_at DESC, id DESC LIMIT :n' and reverse each row list in Python before the existing enumerate() so seq order is unchanged. Change the assertion in test_integrity_polish.py to check that the newest finding is present. | about 6 lines of code, 2 test lines |
| MCQ-06 | Medium | `AM/extensions/memory/repo_reads.py:168` | Add 'limit: int = 50' (1 to 200, like recall_memory) to the repo method and the tool, append 'LIMIT :limit' to the query, and have agents_debate pass limit=20. Give what_have_we_ruled_out and list_memories the same argument. | about 15 lines across 3 files, 1 test |
| MIFC-05 | Medium | `AM/extensions/memory/web/screens/memory.js:87` | Add limit (default 20, 1 to 200) and offset to list_investigations, pass them to SQL LIMIT and OFFSET at repo_reads.py:168, and give the Workbench a next-page button that uses them. Regenerate the SKILL.md verb table. | about 25 lines |

### RC-47 · Surface contract gaps: four error shapes, a parity test that cannot fail, missing idempotency keys, a local profile that is a different product

Severity High · AM · plan rows 2.8, 10.4

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MIFC-02 | High | `AM/extensions/memory/web_api.py:111` | In AmFastMCP.call_tool (server.py:130) catch ToolError; when its cause is a pydantic ValidationError, return error_body('VALIDATION_ERROR', details={'fields': [{'field': loc[0], 'reason': type}]}). Change server.py:135, server_tools_memory.py:82 and server_tools_documents.py:269 to use invalid_field(). Then delete the ToolError branch at web_api.py:110-111. | about 20 lines changed, 2 deleted |
| MIFC-03 | Medium | `AM/tests/test_surface_parity.py:64` | Add three real checks: (a) extract every callTool('name', {keys}) from web/screens/*.js with a regex and assert the name is in TOOL_ORDER and the keys are in that tool's schema; (b) for each control verb assert the method and path in cli/remote.py ROUTES exist in create_app().openapi(); (c) store the 26 input schemas with defaults as one golden JSON file. Delete test_workbench_is_absent_by_design. | about 50 test lines plus one golden file |
| MIFC-04 | Medium | `AM/extensions/memory/cli/__init__.py:56` | In _run, before serve(): if ctx.api_key is set and AGENTS_MEMORY_API_KEY is not, put ctx.api_key into os.environ[API_KEY_ENV]. | 3 lines |
| MIFC-06 | Medium | `AM/extensions/memory/server_tools_memory.py:47` | Add idempotency_key: str \| None = None to remember and pass it to record_memory; regenerate the SKILL.md table. Do the same for the other create tools when their store call supports it. | 3 lines for remember |
| MIFC-07 | Medium | `AM/extensions/memory/web/screens/memory.js:47` | Direction: Put memory_id into the index metadata when a memory is written, and return it in every search_memory hit. First check: Read RagflowIndex.upsert_memory (ragflow_index.py:354-369) and its caller in record_memory to see whether the memory row id is known when the metadata is built. |  |
| MIFC-08 | Medium | `AM/extensions/memory/cli/local.py:173` | Make the local teams list call teams.list_teams_for_user with the --as user and return the api fields. Move the all-teams view to a new operator command, am admin teams list. | about 15 lines plus 1 registry row |
| MIFC-09 | Medium | `AM/extensions/memory/cli/tree.py:86` | Write each argument once as Annotated[type, Field(description=...)] in the tool signature. The MCP schema, GET /am/v1/tools, CLI help and Skill help all read it already (verbs.py:146). Add a one-line human summary per verb for the CLI instead of the first sentence of the agent prompt. | about 110 short strings; the 20 non-obvious ones first |
| MIFC-10 | Medium | `AM/extensions/claude-code-skills/agents-memory/memory_client.py:42` | Read both names in both places, AGENTS_MEMORY_WORKSPACE_ID first, and document one of them. | 2 lines |
| MIFC-11 | Low | `AM/extensions/memory/cli/printers.py:73` | After the table, print the scalar fields that are left (next_cursor, namespace, thread_id, workspace_id) as key: value lines. | about 4 lines |
| MIFC-12 | Low | `AM/extensions/memory/server_tools_workspaces.py:121` | Make name and prompt optional in update_prompt_template and in prompt_templates.update_template, and require at least one of them. | about 8 lines |

### RC-27 · Text matching assumes spaces between words, so it fails silently on Chinese

Severity Medium · both · plan rows 2.9, 3.6

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| DCQ-10 | Medium | `AD/agents_debate/nodes/moderator_node.py:626` | Tokenise CJK text as character bigrams plus ASCII words in round_vocabulary (3 lines). Limit the URL pattern to RFC 3986 ASCII characters and strip trailing `.,;:!?*)` (2 lines). Add four test cases from the inputs above. | about 5 source lines, 4 tests |
| I18N-01 | Medium | `AD/agents_debate/nodes/moderator_node.py:626` | In round_vocabulary keep Latin words as they are and, for each run of Chinese characters, add its overlapping two-character pairs. Simulated outside the repo: the Chinese paraphrase pair then scores 0.60, an unrelated Chinese pair 0.0, English stays 0.71. Add one test with a Chinese pair. | about 8 lines plus 1 test |
| I18N-02 | Medium | `AM/extensions/memory/recall_select.py:198` | Give _tokens the same rule as I18N-01: Latin words as today, plus overlapping two-character pairs for Chinese runs (the length filter applies to Latin words only). Add a Chinese case to the recall tests. | about 8 lines plus 1 test |

### RC-45 · Key and account rules: keys never expire and can mint keys, a reset revokes nothing, RLS health is not checked at run time

Severity Medium · AM · plan rows 2.4

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MSEC-05 | Medium | `AM/extensions/platform/app.py:254` | In /ready run the existing RLS_ROLES_SQL and answer 503 with reason rls_inactive when row security is off or the role has BYPASSRLS, unless AM_RLS_OPTIONAL=1 is set. | about 8 lines and 1 test |
| MSEC-06 | Medium | `AM/extensions/platform/app_routes_keys.py:36` | Replace both strings with the one real message 'shared-scope key rejected' and make the test helper raise that text. | 3 lines |
| MSEC-07 | Medium | `AM/extensions/memory/accounts.py:317` | When a password is set from a reset link, also revoke the user's active keys (the UPDATE that accounts.disable already runs). Require an ams_ session, not a key, for POST /keys and POST /keys/{id}/rotate. | about 10 lines |
| MSEC-08 | Medium | `AM/extensions/platform/app_routes_teams.py:234` | For an account that already exists, call teams.create_invite (as POST /teams/{id}/invites does) and return 202 without account_status. Keep direct add only for the pending account the call just created. | about 12 lines |
| MSEC-10 | Low | `AM/extensions/platform/app_routes_auth.py:113` | Key the window on email plus client IP, and keep a much higher cap on the email alone. | about 4 lines |
| MSEC-11 | Low | `AM/extensions/memory/keyring.py:79` | Refuse to load when p.stat().st_mode & 0o077 is not zero, as ssh does for private keys. | 3 lines |

### RC-46 · The gateway and the Workbench need a built RAGFlow to start; an unauthenticated route reads a body of any size

Severity Medium · AM · plan rows 2.3

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| ADV-06 | Medium | `AM/extensions/platform/gateway/app.py:421` | Add one small ASGI wrapper at the gateway that counts bytes on the routes the gateway parses itself and answers PAYLOAD_TOO_LARGE past 16 MiB. Leave the streamed upload path alone; it is forwarded without buffering. | about 25 lines plus one test |
| MUI-02 | Medium | `AM/extensions/memory/web/screens/annotations.js:118` | Let the gateway start without the RAGFlow build: serve the Workbench and /am/v1, and answer RAGFlow routes with a clear 503. In the UI, read the warning code. For RAGFLOW_UNCONFIGURED hide Open, Datasets and the Annotations nav item and say 'Documents are not set up on this server' with a link to the guide. For WORKSPACE_PREPARING say 'Preparing' and retry by itself. Keep 'try again' plus a Retry button only for a real outage, and use the error style, not the info note. State the Workbench path in the memory-only guide. | about 15 lines in the gateway, 25 in the UI, 4 locale keys, one doc paragraph |

### RC-48 · The Workbench cannot show what agents learned: no evidence view, a raw 20-row list, nothing in the address, a double render

Severity Medium · AM · plan rows 2.9, 8.5

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MUI-01 | Medium | `AM/extensions/memory/web/screens/memory.js:81` | Make the detail a real page at #/memory/investigations/<id> with four blocks in this order: What matters now, Still open, Decided, Ruled out (with date). Under each claim list its evidence: source title, locator, quote and a stance tag. Show 'N items not shown' when budget.dropped is present. Rename the 'why' block to 'Summary of reasons'. Add one read that lists the claims and provenance of an investigation, and expose it in MCP, CLI and UI in the same change so parity holds. | about 120 lines of UI plus one new read tool and its CLI command |
| MUI-03 | Medium | `AM/extensions/memory/web/app.js:83` | Always render into a detached node and put it in the view only if the ticket is still the newest. Insert the node itself, not its children, because signin.js:54 keeps the `main` reference for later swaps. Add one node test that starts two renders and expects one copy. | about 4 lines plus one test |
| MUI-04 | Medium | `AM/extensions/memory/web/screens/memory.js:54` | Show 'Showing 20 of N' with Load more (the tool allows a limit up to 200; add a cursor). Add kind filter tags and a thread filter (list_memory_threads exists). Add thread and tags columns. Return the author or a can_delete flag and hide Delete when it is false. Offer ranked search (search_memory) as a second mode. | about 60 lines of UI plus one field on the tool result |
| MUI-05 | Medium | `AM/extensions/memory/web/screens/memory.js:10` | Put scope in the route: #/w/<workspaceId>/memory/investigations/<id>?q=. Put one workspace switcher in the app bar. Add a same-origin event stream for workspace events (SSE fits the CSP connect-src 'self') and patch lists in place. Until then poll Memory too and show 'updated 12 s ago'. The same stream is what a live Debates view needs. | routes about 40 lines; event stream is a new server endpoint |

### RC-50 · Gate and release discipline: nothing enforces the gate, browser tests skip silently, the release check is retried until green

Severity Medium · AM · plan rows 2.10, 10.7

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| MTO-04 | Medium | `AM/docs/changelogs/2026-11-21-release-0.3.1.md:57` | Direction: Put a bound on the oracle: at most three runs per commit, and every failed check must name a recorded provider fault or it blocks the tag. When a check fails, keep that run's tenant and its Elasticsearch index instead of retiring it. First check: Run `bash scripts/acceptance/run.sh --only assistant` twenty times with cleanup turned off for failed runs. On a 0-citation failure, query Elasticsearch for the chunk directly to see whether it is missing or only not yet searchable. |  |
| MTO-05 | Medium | `AM/tests/ui/test_workbench_content.py:13` | Add playwright to the dev extra. In the four tests/ui modules, import playwright directly once AM_UI_E2E=1 is set, so a missing package is an error, not a skip. Change the gate e2e step to `-m "e2e or ragflow"` and print the skip reasons (-rs) into the summary. | about 10 lines in 6 files |
| MTO-06 | Medium | `AM/scripts/gate_local.sh:2` | Track a three-line scripts/hooks/pre-push that runs `bash scripts/gate_local.sh --fast` and refuses the push on failure. Add `git config core.hooksPath scripts/hooks` to the dev setup in docs/CONTRIBUTING.md. Tag every commit that README points users at. | about 8 lines |
| MTO-07 | Medium | `AM/scripts/gate_local.sh:107` | In setup_db, export AM_MAINT_PW and AGENTS_MEMORY_MAINT_DSN (throwaway values, same database) and pass AM_MAINT_PASSWORD to the provision call. | 3 lines |
| MTO-08 | Medium | `AM/scripts/gate_local.sh:153` | Add one line after the ls check: run the image with `python -c` that imports extensions.platform.app, extensions.platform.gateway.app, extensions.memory.retention_job and extensions.memory.ragflow_tenants_cli and calls create_app(). | 2 lines |
| MTO-11 | Medium | `AM/scripts/gate_local.sh:93` | Resolve the runtime by name: use `container` from PATH, else `docker`, else the current path. The run, stop and rm flags the script uses are the same in both tools. | 2 lines plus one doc line |
| MEMA-11 | Low | `AM/extensions/memory/_dsn.py:73` | Log one warning when maint_dsn() falls back to the migration DSN, and say so in the issue's resolution text. | about 4 lines |
| MEMA-12 | Low | `AM/scripts/gate_local.sh:46` | Change the issue status to 'accepted with a changed target' and name the combined-coverage floor as the new bar, or add the DB-free tests the issue lists. | 1 status line, or the tests |
| MTO-12 | Low | `AM/docs/architecture/testing-and-development.md:146` | Change the line to 10/10 and the scenario list to ten names. In main.py, add `selected=all` or `selected=partial` to the summary line so a partial run cannot be read as a release run. | about 4 lines |

### RC-52 · Bilingual gaps in the memory layer: browser header beats the user's choice, CLI partly Chinese, English fragments in recall

Severity Medium · AM · plan rows 2.9, 10.4

| Finding | Severity | Where | Fix | Size |
| --- | --- | --- | --- | --- |
| I18N-05 | Medium | `AM/extensions/memory/error_catalog.py:127` | In extensions/memory/web/api.js line 27 add 'Accept-Language': currentLanguage() to the request headers (import it from i18n.js). The server rule stays as documented and the CLI already does this at cli/remote.py:44. Add one node test. | 2 lines plus 1 test |
| I18N-06 | Medium | `AM/extensions/memory/cli/__init__.py:106` | Right after parse_args set ctx = Ctx(lang=pick_cli_lang(args.lang, os.environ), json=args.json). In print_result print message_zh when ctx.lang is zh and use the label table for 'warning'. Add three header keys (workspace_id, kind, is_default) to MESSAGES. | about 10 lines plus 2 tests |
| I18N-10 | Medium | `AM/extensions/memory/recall_select.py:364` | Direction: Return the note as a code next to the summary (for example gap: 'no_provenance' or 'weak_evidence') and let each client pick the text; keep the old string fields for one release. First check: List who reads still_open, decided and what_matters_now as strings: recall.py budget packing, recall_llm.py, the Workbench and any agents_debate caller in utils/memory.py. |  |
| I18N-11 | Low | `AM/extensions/platform/app_routes_teams.py:134` | For invite only, send one mail holding both language blocks (merge the two invite files into invite.bi.txt and pick it when the reader has no saved language). Change 工作区 to 空间. Use pick_cli_lang in admin_users.py. Extend test_glossary_holds to read the mail templates and the catalog. | about 12 lines plus 1 template |
| USER-12 | Low | `AM/docs/usage/agent-memory-only.md:23` | Write pip install -e ".[dev]" in the four places. | 4 doc lines |
