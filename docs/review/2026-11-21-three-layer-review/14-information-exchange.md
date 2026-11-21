# 14 · Information exchange layer

**Lens:** agent-to-agent and human-to-agent channels
**Score:** **3.6 / 10**
**Bottom line:** There is no information exchange layer yet. There are four separate message paths (local CLI call, terminal human, Feishu chat, a relay in the memory repo) and no shared message shape. What the memory repo calls A2A is a home-made HTTP contract whose only server is a test fixture that returns canned text. A remote agent cannot join a debate today, and one debate cannot even mix Claude Code and Codex. The good news: the debate repo's provider interface is a real, small contract, so one remote debater needs about 150 lines, not a rewrite.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Information exchange layer

**Role:** architect of how agents are invoked and connected (A2A). **Score: 3.6 / 10.**

**Bottom line.** There is no information exchange layer yet. There are four separate message paths and no shared message shape. What agents_memory calls A2A is a home-made HTTP contract whose only server is a test fixture. A remote agent cannot join a debate, and one debate cannot mix Claude Code and Codex. The provider interface in agents_debate is a real, small contract, so one remote debater costs about 150 lines.

### Scope read

- **agents_memory (5677bdf):** `extensions/platform/a2a_web.py`, `agent_graph.py`, `orchestrator.py`, `mcp_http.py`, `app_routes_agent.py`, `circuit_breaker.py`, `extensions/testing/demo_agent/*`, `config/test_agents.yaml`, `deploy/docker-compose.test.yml`, `scripts/a2a_converse.py`, `scripts/test_a2a_fleet.sh`, `tests/test_real_a2a.py`, `docs/architecture/multi-agent-a2a.md`, `agent-services.md`.
- **agents_debate (f6d2a8d):** `core/message_gateway.py`, `providers/base.py`, `providers/__init__.py`, `codex_provider.py`, `feishu_provider.py`, `feishu_longpoll_client.py`, `agents/feishu_provider_agent.py`, `agents/provider_agent.py`, `nodes/agent_node.py`, `server/webhook_server.py`, `orchestrator.py`.
- **Executed:** 58 A2A tests in agents_memory pass; 103 transport and provider tests in agents_debate pass; four small `python -c` probes (named in the findings). Nothing was started, no model was called, both trees are unchanged.

### Answers to the role questions

- **Product or test fleet?** Both, thinly. The relay `/am/v1/a2a/peers*` is a product route, HTTP only, for signed-in people. The only thing that answers A2A calls is the demo agent under `extensions/testing/`.
- **Which protocol?** A private dialect: `POST /a2a/call` with `{agent_type, action, params}` and `X-Agent-API-Key`. No agent card, no tasks, no streaming. Auth is one shared secret per caller.
- **One contract or four paths?** Four: local CLI (`AgentProvider`), terminal human (`input()` in `human_agent.py:115`), Feishu or GUI human (gateway interrupt), and the relay.
- **Is `providers/base.py` a real contract?** Yes. Two CLIs implement it and results are validated. It is blocking, one call per speech, with no message id or deadline.

### What is good

- The relay is careful: allowlist only, HTTPS or loopback, no redirects, size caps, echoed request and trace ids (`a2a_web.py:57-75, 169-180, 254-262`).
- The demo agent checks one key per caller in constant time and fails closed (`demo_state.py:146-156`).
- A broken provider result becomes a failed speech, not a crash (`providers/base.py:84-124`).
- The Feishu webhook has size, type, token, signature and replay checks (`webhook_server.py:79-140, 336-374`).
- A human interrupt kills the running CLI call (`provider_agent.py:166-180`).

### Findings, worst first

| ID | Sev | Where | Quote | What goes wrong | Fix |
|---|---|---|---|---|---|
| EXCH-01 | High | ad `providers/__init__.py:31` | `"codex": CodexProvider,` | `create_provider('a2a')` raises (executed). No remote agent can debate. | A2AProvider, about 130 lines with test |
| EXCH-02 | High | ad `orchestrator.py:423` | `provider_type=self.provider_type,` | One product per debate. `AgentConfig(provider='codex')` is silently dropped (executed). | Per-agent field, about 25 lines |
| EXCH-03 | High | am `demo_agent/main.py:318` | `@app.post("/a2a/call")` | Private dialect; only server is a test fixture; no MCP tool, so agents cannot call peers. | Name it honestly; MCP tool; public dialect later |
| EXCH-04 | High | ad `message_gateway.py:63` | `self.interrupt_message = message` | Two human comments in one poll window: the first is lost (executed). | Bounded FIFO, about 40 lines |
| EXCH-05 | Medium | am `demo_agent/main.py:180` | `"max_tokens": 120,` | The only peer answers with canned text or two sentences; `start_a2a_demo.sh` does not exist. | `debate_turn` action, delete dead settings |
| EXCH-06 | Medium | ad `feishu_longpoll_client.py:236` | `... or legacy_roles.get(name) or name` | Two copies of dispatch; long-poll turns an unknown @name into a debater and loses the text. | One dispatcher, net -55 lines |
| EXCH-07 | Medium | ad `feishu_provider_agent.py:230` | `for agent_name in ["Bot_1", "Bot_2", "Bot_3"]:` | A fourth or renamed bot's mention is not seen; a stale speech is posted first. | Loop over `state["agents"]`, 2 lines |
| EXCH-08 | Medium | ad `feishu_provider.py:202` | `requests.post(url, headers=headers, json=payload, timeout=10)` | Retry with no dedupe key posts a speech twice; half-sent long speeches. | uuid per piece (check Feishu doc first) |
| EXCH-09 | Medium | ad `webhook_server.py:504` | `gateway = get_message_gateway()` | One global gateway, no debate id: a stop or a comment hits every debate in the process. | Gateways keyed by debate id |
| EXCH-10 | Medium | ad `agent_node.py:341` | `agent_name="Human",` | Every person is 'Human'; nobody can tell who asked what. | Carry `sender`, about 15 lines |
| EXCH-11 | Medium | am `a2a_web.py:230` | `except (httpx.HTTPError, ValueError):` | A slow peer is reported as unreachable at 15 s; a retry repeats the side effect. | Split timeout clause, about 14 lines |
| EXCH-12 | Low | am `demo_agent/main.py:368` | `data = await ask_peer(p.get("target", ""), ...` | `ask_peer` lends the agent's identity; the access list is bypassed one hop away. | Pass and check the original caller |

### Lead verification

| Lead | Result here |
|---|---|
| D1 no start/list API | Confirmed. It makes EXCH-09 urgent: a start API needs a debate id on the bus. |
| D3 no A2A in agents_debate | Confirmed and executed (`create_provider('a2a')` raises). |
| CLAUDE.md on main: 'codex is a stub' | Refuted on this branch: `codex_provider.py` is a full provider and its tests pass. |
| M4 four surfaces | Refined: A2A has one surface only, HTTP (`tool-surface-parity.md:67`). |
| M6 A2A lives in agents_memory | Confirmed and narrowed: a relay client in the product, the server only in `extensions/testing/`. |
| X1 no single exchange component | Confirmed. |
| 2026-11-19 review: A2A PARTIAL | Still true in current code. |

### Smallest design for one remote A2A debater

1. `AgentConfig` gets `provider` and `provider_config`; the orchestrator uses them per agent.
2. `A2AProvider.call_agent` sends one `POST {base_url}/a2a/call` with action `debate_turn`, the caller key from `A2A_DEBATE_KEY`, a request id (also the idempotency key) and the debate thread id as trace id. Same safety rules as the relay. Failure returns a failed `AgentResult`; the existing speech breaker handles repeats.
3. The demo agent gains `debate_turn` and lists `agent_debate` as an allowed caller.
4. Config: `{name: Remote, provider: a2a, provider_config: {base_url: http://127.0.0.1:8010, agent_id: agent_alpha}}`.
5. One test: one fake local debater plus one loopback stub peer, one round; assert the remote speech is in the transcript and a 401 becomes a recorded failed turn.

Not needed yet: agent card, tasks, streaming, discovery.

### Recommendations

1. Add per-agent `provider` and reject unknown agent fields.
2. Add `A2AProvider` and its loopback test.
3. Add `debate_turn` and the `agent_debate` caller on the remote side.
4. Replace the single interrupt slot with a bounded inbox.
5. Use one dispatcher for human messages; delete the name fallback and bot literals.
6. Put one envelope (message id, debate id, sender, reply-to, deadline, idempotency key) on every message.
7. Add a Feishu dedupe key, split timeout from unreachable, pass the original caller.
8. Document the dialect honestly, delete dead A2A settings, expose `peer_call` over MCP.

**Not checked:** a live fleet, live Feishu, real Claude or Codex runs, the GUI message path, the Feishu `uuid` field and the current public A2A spec version (no network allowed).

### What this role would do first

Land EXCH-02 and EXCH-01 together: the per-debater `provider` field and a 90-line `A2AProvider`, proven by one round between a fake local debater and a loopback stub peer. That turns 'a remote agent spoke in a debate' into a passing test in a day, and every later choice (public A2A dialect, envelope, inbox) can then be judged against a working path instead of a diagram.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| Per-debater agent choice | DebateOrchestrator takes one provider_type for the whole debate (orchestrator.py:166, 423). AgentConfig has no provider field and silently drops one. The factory is a two-entry dict (providers/__init__.py:31-34). | Each agent entry says how it is driven: provider is one of claude_code, codex, a2a, human; provider_config holds that provider's settings. The debate-wide value is only the default. Unknown fields are an error. The readiness probe runs once per distinct provider. | Two optional fields on AgentConfig, one changed argument at orchestrator.py:423, extra='forbid', a loop around the existing probe. About 25 lines. is_human stays as it is; no registry class. |
| A2AProvider: one remote agent as a debater | AgentProvider.call_agent(instruction, system_prompt, work_dir) -> AgentResult is implemented by two local CLIs. No HTTP provider exists. The memory repo has a working /a2a/call contract with per-caller keys and trace ids. | A2AProvider(base_url, agent_id, caller_id='agent_debate', api_key_env='A2A_DEBATE_KEY', action='debate_turn', timeout=120). call_agent posts {agent_type, action, params:{instruction, system_prompt}, request_id} with X-Agent-API-Key, X-Caller-Agent, X-Request-ID, X-Trace-ID (the debate thread id). Rules copied from the relay: HTTPS or loopback, no redirects, 256 KiB cap, echoed request id must match. Reply text is data.reply. Any failure is AgentResult(success=False), which the existing speech breaker already counts. stop() closes the client. is_available() calls GET /health. supports_web_research() is False. | One new file of about 90 lines using httpx (already a dependency), one dict entry, 'a2a' added to the CLI choices, one test with a real loopback server. No agent card, tasks, streaming or discovery yet. Mark it in code: shortcut: private 0.1 dialect, add the public A2A message/send dialect when the first outside agent must join. |
| One message envelope and a real inbox | Four shapes: AgentResult from providers, DebateMessage in graph state (id, timestamp, role, agent_name, content, stage, round_number, metadata), a single overwrite slot plus {content, sender_id, queued_at} queues in MessageGateway, and {request_id, trace_id, action, params} in the relay. No debate id, no sender kind, no reply-to, no deadline. | One small dataclass used at every edge: message_id, debate_id, round, sender {id, kind: cli\|remote\|human\|system}, to (agent name or all), in_reply_to, content, created_at, deadline_s, idempotency_key. MessageGateway becomes one bounded FIFO of envelopes per debate id; pause, resume and stop stay as they are. | Step 1: deque instead of the four interrupt fields, plus sender (EXCH-04, EXCH-10), about 55 lines. Step 2: gateways keyed by debate id (EXCH-09), about 40 lines. Step 3: copy envelope fields into DebateMessage.metadata, which already exists, so the transcript and the memory record keep them. No new storage. |
| One dispatcher for human input | Webhook (webhook_server.py:398-454), long-poll (feishu_longpoll_client.py:390-456), GUI (request_human_intervention) and the control API (resume_with_message) each build interrupts their own way, with different unknown-name rules and hard-coded Bot_1..3 checks in two agent classes. | dispatch_human_message(gateway, content, mentions, name_map, sender) is the only place that decides: plain comment, mention of the current speaker, mention of another debater, unknown name. Transports only parse their wire format and call it. Agents ask the gateway who has pending mentions instead of naming bots. | Lift the webhook version (it has the stricter rules) into core/message_gateway.py or a sibling module, call it from both transports, delete the copies and the literals. Net about -55 lines. Existing tests test_webhook_replay.py and test_feishu_longpoll_contract.py keep guarding behavior. |
| Remote side: a debater endpoint and an agent-facing relay | The only peer is the test demo agent with canned or two-sentence replies. The relay /am/v1/a2a/peers* is HTTP only. Dead settings A2A_AGENT_ID and A2A_CONFIG_PATH point at a file that does not exist; a2a_converse.py points at a missing start script. | The demo agent gains one action, debate_turn {instruction, system_prompt} -> {reply}, model-backed, failing loudly when no model is set. test_agents.yaml lists agent_debate under external_callers and under alpha's can_be_called_by. peer_call is also offered as one MCP tool (a2a_call_peer) so a connected agent can reach an allowlisted peer. Dead settings and the bad script reference are deleted. | About 30 lines in demo_agent/main.py, 2 YAML lines, one compose env line for A2A_DEBATE_KEY, one line in gen_secrets.sh, a 30 line MCP tool that calls the existing peer_call, and a parity-doc row. Nothing in ragflow/ is touched. |
| Written delivery rules for every hop | Timeouts are scattered and disagree: relay 15 s, demo agent 30 s to peers and 20 s to its model, Claude and Codex 300 s, Feishu send 10 s with three blind retries. No hop passes a deadline or an idempotency key. No breaker on outbound peer calls. The moderator's speech breaker is the only backpressure. | One short table in the docs and matching constants: each hop has a timeout smaller than its caller's, the caller sends the remaining seconds, every retried request reuses one idempotency key, a timeout is reported as a timeout, and a remote debater that fails three speeches is muted by the existing breaker. At most one in-flight call per remote agent. | A2AProvider sends X-Request-ID as the idempotency key and never retries on its own (the debate decides). Relay: split the timeout clause (EXCH-11). Feishu: uuid per piece (EXCH-08). One docs page section. About 40 lines of code in total. |

## Keys this role needs (names only)

- `A2A_DEBATE_KEY`: New. The key agents_debate presents as caller agent_debate when it sends a debate turn to a remote peer.
- `A2A_ALPHA_KEY, A2A_BETA_KEY, A2A_GAMMA_KEY`: Per-agent keys of the demo fleet; needed to start it and to run tests/test_real_a2a.py. Made by scripts/gen_secrets.sh in agents_memory.
- `A2A_WEB_KEY`: The relay's caller key for agent_web; needed for the relay acceptance scenario.
- `A2A_FLEET_PG_PASSWORD`: Compose refuses to start the demo fleet without it.
- `AM_A2A_WEB_PEERS_JSON, AM_A2A_WEB_CALLER_ID`: The relay's peer list (holds peer keys) and caller id on the platform.
- `A2A_AGENT_LLM, RAGFLOW_LLM_BASE_URL, RAGFLOW_LLM_API_KEY, OPENROUTER_CHAT_MODEL`: Model-backed replies from the demo agent; without them a remote debater only returns canned text. Paid calls.
- `FEISHU_APP_ID_1..4, FEISHU_APP_SECRET_1..4, FEISHU_VERIFICATION_TOKEN_1..4, FEISHU_ENCRYPT_KEY_1..4, FEISHU_GROUP_CHAT_ID`: A live Feishu group test of human comments, mentions and bot sends.
- `DEBATE_CONTROL_TOKEN`: The /api/control and /api/status routes of the debate webhook server.
- `Claude Code CLI login and Codex CLI login (not env keys)`: Real local debaters to mix with the remote one.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| EXCH-01 | CONFIRMED | Could not refute. Executed on f6d2a8d: create_provider('a2a') raises 'Unsupported Provider type: a2a. Available: claude_code, codex'. cli.py:232 limits --provider to the same two values. A case-insensitive grep for a2a / agent-to-agent over the agents_debate package returns nothing, so there is no HTTP provider class anywhere. No guard elsewhere supplies the feature. High holds only on the coordinator's stated purpose (lead X1): the repo's own README and docs never promise remote debaters. One caveat the plan should use: the gap is one missing class, not an architectural block. ProviderAgent takes any AgentProvider object and DebateOrchestrator.setup(config, prebuilt_agents=...) accepts hand-built agents, so the registry entry is optional. |
| EXCH-02 | **[Correction]** High → Medium | The quoted facts are true: orchestrator.py:423 passes self.provider_type for every agent, and AgentConfig(name='remote', provider='codex') is accepted with no provider attribute (model_config is empty, so pydantic ignores unknown keys). But the claim that one debate cannot mix products is false. Executed: create_provider_agent(provider_type='claude_code') and create_provider_agent(provider_type='codex') return agents holding ClaudeCodeProvider and CodexProvider, and setup(config, prebuilt_agents=...) (documented at docs/api.md:55, used by about 12 examples) runs them in one debate. The failure scenario also needs the user to invent a field: docs/api.md:68 lists the AgentConfig fields without provider, and the package has no YAML or JSON config loader, so the only way to hit the silent drop is typing an undocumented keyword in Python. What remains is real but smaller: the CLI and GUI offer one provider per debate, unknown AgentConfig keys are ignored instead of rejected, and the prebuilt path skips the readiness probe (orchestrator.py:283). That is design debt, not wrong behavior on a documented path. |
| EXCH-03 | **[Correction]** High → Medium | Three parts hold on 5677bdf: the only /a2a/call server is main.py:318 under extensions/testing; a grep of own code for agent card, well-known, message/send, tasks/get and message/stream finds nothing; and there is no MCP tool or CLI command for peers (tool-surface-parity.md:67 shows a dash, and no a2a or peer tool exists in extensions/memory). One part is wrong: 'agents cannot use it'. The relay routes depend on require_live_principal, which accepts sk- API keys as well as sessions (extensions/platform/auth/live_principal.py:87-93), the routes declare x-am-credentials [personal, pinned] (a2a_web.py:46), a2a_web.py has no check on credential kind, and test_a2a_web.py runs the relay with an api_key principal (16 passed, 40 DB tests skipped). Any agent holding a memory key and able to make an HTTP call can use the relay today. The severity does not match either: the docs never claim the public protocol (multi-agent-a2a.md:14 calls it 'a lightweight HTTP/JSON protocol'), so no documented path behaves wrongly, and the failure scenario is hypothetical by the finding's own text (its first_check is to ask which outside agents must join, and its fix defers the public dialect until one does). The remote-debater gap is already carried by EXCH-01. What is left is naming and surface debt. |
| EXCH-04 | CONFIRMED | Could not refute. Executed twice on f6d2a8d. Directly: two request_interrupt calls both return True and check_and_clear_interrupt() returns only the second message, then None. Through the real transport: two plain text messages fed to FeishuLongPollClient._handle_message in batch order (the loop at feishu_longpoll_client.py:513-514) deliver only 'human B: consider safety'; 'human A: consider cost' never reaches the debate. No guard prevents it: the consumer in nodes/agent_node.py reads the single slot at fixed points, and all ten transport call sites (feishu_longpoll_client.py:400, 421, 449, 456; webhook_server.py:433, 443, 451, 454) drop the boolean, so a comment over the 2,000-character cap or sent after a stop is refused while Feishu still gets code 0. Two corrections to the finding's wording: each accepted call does print '[MessageGateway] Interrupt requested', so what is missing is any record of the overwrite, not all logging; and text that @-mentions an agent is also kept in a per-agent queue of 50 (queue_message_for_agent), so the loss hits un-mentioned comments and the interrupt target. The overwrite was noted as open in docs/plans/progress_summary_20260814.md:158 and neither prior review closed it. Human input silently lost on the documented Feishu path is High. |
