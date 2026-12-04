# 10 · Purpose architect

**Lens:** the three layers against the stated purpose
**Score:** **4.4 / 10**
**Bottom line:** Each repo works alone on its happy path, but the three-layer system the PURPOSE describes does not exist yet. The memory layer (agents_memory) is solid. The discussion layer (agents_debate) runs local Claude or Codex CLI debates. The information exchange layer has no owner: the only A2A code is a test rig with fixed replies, and no remote agent can join a debate. The one seam that does exist, debate to memory, is refused by the current memory release at its documented defaults, and without an LLM key a template is saved to memory as a settled conclusion. The one structural decision the owner has to make: is agents_debate the hub that other agents join over a network protocol (then it needs a debate API, one join protocol, and memory reached only through the agents_memory keyed front door), or does it stay a local app that drives CLIs on one machine? Today the code is the second and the PURPOSE describes the first.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Purpose architect: functionality design against the PURPOSE

**Score: 4.4 / 10.** Each repo works alone on its happy path. As a three-layer system, one layer is missing and the seam between the other two is refused by the current memory release.

### Scope read

AD (`f6d2a8d`): `README.md`, `CLAUDE.md`, `docs/architecture.md`, `docs/HANDOFF.md`, `docs/agents_memory_integration.md`, `orchestrator.py`, `core/config.py`, `core/state.py`, `core/message_gateway.py`, `agents/*.py`, `nodes/agent_node.py`, `nodes/judge_node.py`, `providers/__init__.py`, `providers/base.py`, `utils/memory.py`, `utils/export.py`, `cli.py`, `pyproject.toml`, `Dockerfile`, two open issue files.

AM (`5677bdf`): `README.md`, `docs/architecture/overview.md`, `multi-agent-a2a.md`, `agent-services.md`, `orchestrator.md`, `component-status.md`, `docs/usage/row-level-security.md`, `extensions/platform/orchestrator.py`, `agent_graph.py`, `a2a_web.py`, `extensions/memory/rls.py`, `repo_base.py`, `repo_reads.py`, `migrations/0018_rls_prepare.sql`, `extensions/testing/demo_agent/main.py`.

Six probes were executed with fake agents and stub stores. No model, server, container or database was started.

### Layer map

| Layer | Code today | Missing |
|---|---|---|
| Memory | AM `extensions/memory/` (Postgres, row-level security, MCP, HTTP, `am` CLI) | A debate-shaped record: claim, rebuttal, ruled out |
| Discussion | AD `orchestrator.py` and `nodes/` (a LangGraph hub) | Mixed backends, resume, a real conclusion without an API key |
| Information exchange | Nothing owns it. AM has a test-only A2A rig. AD has Feishu and an in-process gateway | A way for a remote agent to join a debate, and a debate API |

### What is good

- AD `agents_debate/providers/base.py` is a small, checked contract (`AgentProvider`, `enforce_agent_result_contract`). It is the right place to plug in a new kind of agent.
- AD `agents_debate/providers/claude_code_provider.py:56` passes only an allowlist of environment names to the CLI child. Debate text is treated as untrusted.
- AD `agents_debate/orchestrator.py` owns the run honestly: one thread id per debate, signal reapers, a partial export tagged aborted.
- AM `extensions/memory/migrations/0018_rls_prepare.sql` enforces workspace isolation inside Postgres, not only in Python.
- AM `extensions/memory/server_tools_investigations.py` already has the verbs a debate needs: start, finding, ruled out, provenance, recall.

### Findings, worst first

1. **ARCH-01 High, cross-repo.** AD `agents_debate/utils/memory.py:87` `tenant: str = "agents_debate",` with user `debate_system`. AM `extensions/memory/migrations/0018_rls_prepare.sql:48` refuses that pair: `OR (p_tenant !~ '^team_' AND p_tenant IS DISTINCT FROM p_user)) THEN`. Against v0.3.x, debate memory turns itself off with one warning. Static read of both repos; AD's 30 memory tests pass because they use fakes.
2. **ARCH-02 High, AD.** `nodes/judge_node.py:212` `self._close_memory_investigation(simple_conclusion)` saves the no-LLM template as `decided`. The next debate shows it as `[Settled]`. Executed.
3. **ARCH-03 High, cross-repo.** AM `extensions/testing/demo_agent/main.py:358` `# question param is intentionally not used by this stub)`. The only A2A code answers with fixed text. `create_provider("a2a")` raises. No remote agent can join a debate.
4. **ARCH-04 High, AD.** `orchestrator.py:423` `provider_type=self.provider_type,`. One backend per debate; per-agent `model` and `system_prompt` are dropped. Executed: a Claude-versus-Codex config builds two Claude agents.
5. **ARCH-05 Medium, AD.** `nodes/agent_node.py:54` `claim=response[:500],`. Memory holds speech openings, not claims and rebuttals. Source stance is always `uncertain`.
6. **ARCH-06 Medium, AD.** `agents/feishu_agent.py:13` `class InterruptException(Exception):` is a second class with the same name as `nodes/agent_node.py:20`. A Feishu @mention becomes `(Speech failed`. Executed.
7. **ARCH-07 Medium, AD.** `agents/feishu_provider_agent.py:131` `instruction = self._build_instruction(` leaves out `memory_context`. The Feishu copy of ProviderAgent has drifted.
8. **ARCH-08 Medium, AD.** `orchestrator.py:195` `self.message_gateway = message_gateway or get_message_gateway()`. One sticky stop flag for the whole process. Executed.
9. **ARCH-09 Medium, AD.** `utils/export.py:47` `return Path(__file__).resolve().parents[2] / "outputs"`. A wheel install saves archives in site-packages. Executed.
10. **ARCH-10 Medium, AD.** `orchestrator.py:191` `self.checkpointer = MemorySaver()`. No resume after a restart.
11. **ARCH-11 Medium, cross-repo.** AD `utils/memory.py:151` `from extensions.memory.repo import MemoryRepo, Scope`. A private import plus a database login, with no contract test in either repo.
12. **ARCH-12 Low, AD.** `core/config.py:85` `default="辩论参与者",`. A debate has no language setting.

### Answers to the role questions

- **LangGraph.** AD uses it for real routing (`Command(goto=...)` from a moderator hub). But checkpoints are memory-only, and human interrupts go through thread flags, not graph interrupts. AM's graph is three nodes in a straight line, compiled per request (`extensions/platform/agent_graph.py:464`); three plain function calls would do the same.
- **Parallel stacks.** Six agent classes exist. The orchestrator builds only `ProviderAgent` and `HumanAgent`. The legacy direct-LLM stack is about 2,500 packaged lines. The two files named orchestrator do different jobs: AD runs debates, AM runs one chat step. They do not overlap.
- **Default path.** It matches the docs: `DebateOrchestrator()` builds `ProviderAgent` on `claude_code`.
- **Non-editable install.** The wheel builds and imports (executed). Archives go to the wrong place (ARCH-09). The GUI is not packaged, as documented. The memory extra does not install the memory package.
- **Extension point.** `AgentProvider` plus a two-entry dict at `providers/__init__.py:31`. `cli.py:63` also needs `readiness()`, which the base class does not define.
- **Which agents can be invoked today.** Claude Code CLI, Codex CLI (one kind per debate) and a human. No remote agent.
- **The split.** Leaky. AD imports AM internals with a database login. AM's secrets template carries AD's `MODERATOR_LLM_*` names. A2A sits under AM's test folder.

### Lead verification

| Lead | Result |
|---|---|
| D1, D3, D7, X1 | Confirmed and built on (ARCH-03) |
| D2 | Confirmed, and worse: the direct path is refused by AM 0.3.x (ARCH-01, ARCH-11) |
| D6 | Confirmed; the legacy stack is about 2,500 lines |
| D8 | Confirmed (ARCH-05) |
| D9 | Run now. Both still true and honestly labelled: `Dockerfile:1`, `orchestrator.py:191` (ARCH-10) |
| D10 | The 2026-10-04 item M-A was deferred until a second concurrent debate shipped. It shipped on 2026-11-02 (ARCH-08) |
| M5, M6 | Confirmed; AM documents A2A as a demo and test protocol |
| D4, D5, M1 to M4 | Not rechecked by this role |

### Recommendations

1. Fix the memory seam identity and add one real-database contract test to the AM local gate.
2. Stop saving the no-LLM summary as a decided finding.
3. Add a per-agent provider to `AgentConfig` and reject unknown fields.
4. Define the Feishu interrupt exception once; make `FeishuProviderAgent` a subclass.
5. Give each orchestrator its own gateway; fix the archive folder for wheel installs.
6. Move the debate memory client to the AM HTTP front door with `AGENTS_MEMORY_API_KEY`.
7. After the owner picks the join protocol, add an A2A provider and make a debate a resource with an id.
8. Take the legacy direct-LLM agents out of the package; run Judge and Moderator through a provider.

### What this role would do first

Run the five-line live check from AD `docs/agents_memory_integration.md` against an agents_memory 0.3.1 database as `am_app`. Both code bases say it will be refused. If it is, land the tenant fix (about 8 lines) and put one real-database contract test into the AM local gate, so the two repos can never drift apart silently again. Everything else in the PURPOSE depends on memory actually being written.

### The one structural decision

Is agents_debate the hub that other agents join over a network protocol, or a local app that drives CLIs on one machine? Today the code is the second. The PURPOSE describes the first. Choosing the hub means three things follow: a debate gets an id and an API, one join protocol is picked and owned by the debate repo, and memory is reached only through the agents_memory keyed front door.

*Not checked:* ARCH-01 was not run against a live database. `ragflow/`, the Streamlit GUI code and `~/Projects/setup-pigsty` (named in the relayed request) were outside this step.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| One participant model, any backend per seat | DebateOrchestrator(provider_type=...) picks one backend for every debater. AgentConfig has no provider field and silently drops unknown fields. The provider registry is a two-entry dict inside create_provider. cli.py needs readiness(), which the base class does not define. | AgentConfig {name, stance, role, provider, model, system_rules, endpoint (for remote kinds)} with unknown fields rejected. A module-level PROVIDERS table with register_provider(name, cls). AgentProvider defines readiness() with a default. Seat kinds: claude_code, codex, a2a, human. One debate can mix them, and the archive records the backend of each seat. | Add the provider field and extra='forbid'; change orchestrator.py:419-426 to use agent_config.provider or self.provider_type and pass the model; move the dict in providers/__init__.py to module level; add a default readiness() to providers/base.py; probe once per distinct provider. |
| Information exchange layer: one join protocol, owned by the debate repo | agents_memory holds a house A2A protocol (POST /a2a/call with X-Agent-API-Key, X-Caller-Agent, X-Request-ID) whose only server is the test demo agent with fixed replies, plus a browser relay in extensions/platform/a2a_web.py. agents_debate has Feishu and an in-process gateway and no network protocol. | agents_debate ships both directions on the same wire shape. Outbound: A2AProvider lets a remote agent take a seat (action debate_turn). Inbound: /a2a/call on the existing FastAPI app with actions start_debate, get_debate, post_message, so other agents can call a debate. The request and response models live in one small shared module with a drift test in both repos. The agents_memory relay lists the debate service as an allowlisted peer. | Step 1: A2AProvider only (about 80 lines) and a real debate_turn handler in the demo agent, tested against the existing three-agent fleet. Step 2: mount the inbound route in server/webhook_server.py behind DEBATE_CONTROL_TOKEN. Step 3: move the models out of extensions/testing. |
| Memory through the front door, with a debate-shaped record | MemoryClient imports extensions.memory.repo in-process and connects with a database login and a self-declared tenant and user. One finding is the first 500 characters of a speech. The conclusion is always stored as decided. Recall is the first 20 investigations, unsorted. | MemoryClient calls POST /am/v1/tools/{name} with AGENTS_MEMORY_API_KEY; the server resolves the identity. Record: investigation = one debate; finding = one tagged reason with detail {agent, stance, round, rebuts}; a refuted claim becomes record_ruled_out; the conclusion is decided only when a judge model wrote it. Recall = recall_investigation for this debate plus search_memory across debates, newest first. | First the tenant fix (ARCH-01). Then swap the transport inside MemoryClient while keeping its method names, so nodes do not change. Then change _store_speech_memory to write one finding per tagged reason and pass the real stance. |
| A debate is a resource: the same five verbs on CLI, HTTP and MCP | The CLI is flags only (--quick, --demo, --rounds, --agents). Control routes (/api/control/pause, resume, stop) carry no debate id and act on a process-wide flag. Results are JSON files in outputs/. There is no MCP server. | CLI: agents-debate run \| list \| show <id> \| export <id> \| resume <id> \| stop <id> \| doctor. HTTP: POST /api/debates, GET /api/debates, GET /api/debates/{id}, POST /api/debates/{id}/messages, POST /api/debates/{id}/control/{pause\|resume\|stop}. MCP tools: start_debate, list_debates, get_debate, post_debate_message, stop_debate. Each debate has its own id, its own MessageGateway and a durable checkpoint. | Add a registry dict {debate_id: orchestrator} in the server process and key the control routes by id. Make list and show read outputs/*.json. Keep --quick as an alias of run. Add SqliteSaver and resume last. Wrap the HTTP routes as MCP tools with the mcp package the memory repo already uses. |
| One agent stack in the package | Six agent classes (DebateAgent, StructuredDebateAgent, PersonaAgent, ProviderAgent, FeishuAgent with FeishuDebateAgent, FeishuProviderAgent), two exception classes with one name, and about 2,500 packaged lines of direct-LLM code that golden rule 1 calls legacy. Judge and Moderator accept only a direct LLM client, so the keyless deployment never gets a real conclusion. | The package holds ProviderAgent (with a _deliver hook) and HumanAgent. Feishu is a delivery hook, not an agent class. JudgeNode and ModeratorNode accept an AgentProvider and use the same CLI as the debaters when no LLM client is set. Legacy agents move to examples/legacy or are deleted. | Subclass FeishuProviderAgent from ProviderAgent (removes about 300 lines). Define InterruptException once. Let JudgeNode take provider= and call provider.call_agent(prompt) when llm_client is None. Then move the legacy classes out, together with their tests. |
| Language is debate config, not a GUI-only feature | The Streamlit GUI and the agents_memory Workbench are bilingual. The debate config has a Chinese default role, the CLI is English only, and the demo agent's skill descriptions are Chinese only. | DebateConfig.language (en or zh) drives the default role text, the fixed prompt rules, the judge output language and the CLI messages. Both repos keep one en and one zh string table per surface with a test that the key sets match. | Add the field and a two-entry table for default role and rules. Reuse the GUI locale table for CLI strings. Copy the key-parity test idea from the agents_memory web/locales files. |

## Keys this role needs (names only)

- `AGENTS_MEMORY_DSN`: Reproducing ARCH-01 on the current direct path (am_app role of an agents_memory 0.3.1 database).
- `AGENTS_MEMORY_TEST_QA_DSN`: The 1155 database-backed agents_memory tests, including the RLS tests that a new cross-repo contract test would join.
- `AGENTS_MEMORY_API_KEY`: The target front-door path: debate memory calls over /am/v1/tools with a server-resolved identity.
- `AGENTS_MEMORY_URL (new, proposed)`: Base address of the agents_memory API for the front-door memory client.
- `MODERATOR_LLM_PROVIDER, MODERATOR_LLM_MODEL, MODERATOR_LLM_API_KEY`: A real Judge conclusion and LLM early-stop today; set the model explicitly, the built-in default model id is old.
- `A2A_ALPHA_KEY, A2A_BETA_KEY, A2A_GAMMA_KEY, A2A_WEB_KEY, A2A_FLEET_PG_PASSWORD`: Starting the three-agent A2A test fleet to test an A2A debate provider.
- `AM_A2A_WEB_PEERS_JSON`: Listing the debate service as an allowlisted peer of the agents_memory relay.
- `FEISHU_APP_ID_1..4, FEISHU_APP_SECRET_1..4, FEISHU_VERIFICATION_TOKEN_1..4, FEISHU_ENCRYPT_KEY_1..4, FEISHU_GROUP_CHAT_ID`: A live Feishu debate to confirm ARCH-06 and ARCH-07 end to end.
- `DEBATE_CONTROL_TOKEN`: The /api control routes, and the proposed per-debate routes.
- `AGENTS_DEBATE_TRUSTED_USER_HEADER, AGENTS_DEBATE_USER_ID_SECRET`: The multi-user GUI memory scope (the GUI arm of ARCH-01).
- `Claude Code CLI login and Codex CLI login (not environment keys)`: Running any real debate, and a mixed Claude-versus-Codex debate after ARCH-04.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| ARCH-01 | CONFIRMED | Every link in the chain is in the code. AD utils/memory.py:87-88 and core/config.py:122-123 default tenant to agents_debate and user to debate_system, and create_memory_client (memory.py:638-639) repeats those defaults. No CLI flag or environment variable sets the tenant. MemoryClient.__init__ probes with self._repo.list_investigations(self._make_scope()) (memory.py:141) and on any exception prints one warning and sets enabled False (142-145). AM repo_reads.py:110 opens that call with self._connect(tenant=scope.tenant, user=scope.user_id); repo_base.py:131 routes it to rls.connect, which calls am_set_context (rls.py:27). AM 0018_rls_prepare.sql:46-49 raises 42501 when the tenant does not start with team_ and differs from the user. 0019_rls_enable.sql enables RLS on every non-exempt table without FORCE, so am_app (not the owner) is subject to it. AM test_migration_0018.py:77 expects tenant u2 with user u1 to be refused. GUI arm holds: gui/auth_identity.py:81 sets only memory_config.user. The AD integration doc (docs/agents_memory_integration.md:47,85) still tells the operator to use am_app with tenant agents_debate and has no RLS or version note. No guard found. Not executed against a live database (no QA DSN in this shell; servers not started), so this rests on reading. One limit on the claim: a Python API caller can set memory.tenant equal to memory.user by hand, so 'no setting can fix it' is true only for the GUI and CLI. Severity High stands: the documented integration path does the wrong thing. |
| ARCH-02 | **[Correction]** High → Medium | The storage half is true and I reproduced it: judge_node.py:212 passes the fallback text to close_investigation, which records it with status verified (memory.py:342), mapped to decided (memory.py:46). The failure scenario is wrong. The [Settled] label (memory.py:528) is applied only to the decided axis of the CURRENT investigation (recall_investigation() with no id, memory.py:520). A new debate starts a new investigation whose decided axis is empty. Earlier debates reach it through get_relevant_claims and are labelled [Prior debate] (memory.py:541). My stubbed probe (<review-scratch>/skeptic-pa/probe_judge.py, no model, no database) printed for debate 2: `1. [Prior debate] [Heuristic summary — no judge LLM was available; derived from the debate transcript]`. So the next debate's agents are told it is a prior debate's heuristic summary with no judge, not that it was settled. [Settled] appears only in the same debate after the judge has closed it, when no agent turn follows. What remains is a mislabelled status in the memory store (the template sits under decided in agents_memory's own recall and Workbench) and a recall slot spent on a non-conclusion. That is design debt, not wrong behavior shown to debaters. The proposed fix (store the fallback as open or not at all) is still reasonable. |
| ARCH-03 | CONFIRMED | Core claim holds and matches leads D1, D3 and X1. Executed: create_provider('a2a') raises `Unsupported Provider type: a2a. Available: claude_code, codex`; AgentProvider has no readiness attribute, while cli.py:63 calls provider.readiness() unguarded. AM demo_agent/main.py:357-358 has the quoted comment and the ask_opinion branch returns three fixed sentences. AM docs/architecture/overview.md:57 calls A2A a demo and test protocol. Corrections the plan should carry: (1) 'The only A2A code is a test rig' is not accurate. AM extensions/platform/a2a_web.py is product code that makes authenticated, allowlisted A2A calls from the Workbench, and the demo agent's chat action calls an OpenAI-compatible endpoint when configured (main.py:168-181); only ask_opinion is canned. (2) The readiness point is a latent trap, not a present failure: both registered providers define readiness (claude_code_provider.py:175, codex_provider.py:87) and orchestrator.py:286-289 already falls back to is_available(). (3) Neither repo promises remote participants; AM states A2A is demo and test by owner decision. The High rating therefore rests only on the workflow's PURPOSE line, which is not in either repo and which I could not open. If the owner's purpose does not require remote agents in a debate, this is a feature request (Medium). |
| ARCH-04 | **[Correction]** High → Medium | The measurements reproduce. I ran /tmp/arch_probe_mixed.py: both agents were built with provider_type claude_code and system_prompt reached neither. orchestrator.py:419-426 passes only name, role, stance, the debate-wide provider_type, the debate-wide provider_config and system_rules. AgentConfig(provider='codex').model_dump() has no provider key, and create_provider('codex', ..., allowed_tools=[...]) raises TypeError. But the failure scenario is not on a documented path. No surface offers a per-agent backend: AgentConfig has no provider field, the CLI format is `--agents name:stance:role:ai\|human`, and README.md:87 and :118 describe 'the selected debater CLI' and `--provider claude_code\|codex` for the whole debate. The owner would have to invent a field, which pydantic ignores by default. One backend per debate is the documented design, so mixed backends is a missing feature. No entry point (CLI, GUI, examples) sets per-agent model or system_prompt; examples/run_provider_debate.py sets only temperature=0.7, which is dead. What is real: three documented AgentConfig fields are silently ignored on the default path (config.py:107 says the model 'overrides global configuration'; docs/api.md:68 lists them with no caveat), unknown fields are accepted silently, and the provider_config example in config.py:226 breaks Codex. That is dead config and documentation drift reachable only through the Python API: Medium. It returns to High only if the owner's purpose text requires different model families in the same debate; I could not open that text. |
