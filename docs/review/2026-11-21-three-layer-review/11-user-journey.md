# 11 · User journey

**Lens:** a new user walking every documented path
**Score:** **4.4 / 10**
**Bottom line:** A new user can run a first debate in the GUI if the Claude CLI is logged in. Every journey that carries the project's purpose then breaks at a step I can name: the default result is a template and not a vetted synthesis, all debaters must be the same CLI, memory does not connect to agents_memory 0.3 as documented, no remote agent can join, and only the GUI speaks Chinese. Not checked: I ran no live debate and had no database, so USER-03 and USER-08 rest on reading both repos, not on a run.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## User journey (role key: user-journey)

**Score: 4.4 / 10.** A first debate in the GUI works. Each journey that carries the project's purpose (memory, mixed agents, a remote agent, a vetted result, Chinese) breaks at a step named below.

### Scope read

- **AD** (agents_debate, f6d2a8d): README.md, README_zh.md, docs/installation.md, ENVIRONMENT.md, examples/HOW_TO_DEBATE.md, examples/README.md, examples/quick_start.py, docs/agents_memory_integration.md, docs/user_experience_review_for_new_users.md, docs/feishu_setup_guide.md, .env.example (names only), run.sh, Dockerfile, docker-compose.yml. Code opened to check each claim: cli.py, orchestrator.py, nodes/judge_node.py, utils/memory.py, core/config.py, gui/app.py, gui/auth_identity.py.
- **AM** (agents_memory, 5677bdf): README.md, docs/usage/README.md, agent-memory-only.md, platform-deployment.md, secrets.md, accounts.md, cli-profiles.md, row-level-security.md, migrations 0018 and 0019, repo_*.py.
- I started no debate, server, container or model. I ran CLI help, three example scripts without their live flag, one pure function and one zsh echo. I also read two debate archives that an earlier live run left in AD/outputs/.

### What is good

- The README does not oversell: "Vocabulary overlap is not a measure of agreement" (AD README.md:26) and "Docker: not supported yet" (README.md:182).
- The CLI checks the debater login first and names the command to run (AD agents_debate/cli.py:62-73).
- Examples refuse to spend quota without `--confirm-live` (AD examples/quick_start.py:53-57).
- A browser refresh does not lose a running debate (AD gui/app.py:738-744), and a crash still exports the transcript (orchestrator.py:634-647).
- AM already has the language rule AD lacks: `am --lang en|zh`, then `$AM_LANG`, then `$LANG` (AM docs/usage/cli-profiles.md:110-118).

### The seven journeys

1. **Clone to first GUI debate.** Works when `claude` is logged in. Gaps: the README has no virtual-environment step (ENVIRONMENT.md has one); the GUI never reads `.env` (USER-05); installation.md drops the loopback flag (USER-07); the English README says "hit 🚀 开始辩论" but the English button reads "🚀 Start Debate". Only the GUI states a time (15-60 minutes).
2. **First CLI debate.** `--quick` works but defaults to 5 rounds for 3 agents, with no time or quota warning. Without `--quick` the topic is ignored (USER-09). The README checks `claude`; installation.md's first command uses `--provider codex`.
3. **Memory: the second debate recalls the first.** Five breaks in a row: USER-05, USER-04, USER-08, USER-03, USER-06.
4. **Claude Code and Codex in one debate.** Not possible (USER-02).
5. **A third-party remote agent.** Not possible in AD. AM lists peers in `AM_A2A_WEB_PEERS_JSON`, over HTTP only, and a peer cannot take a debate turn.
6. **Is the result vetted?** Not without an API key (USER-01). The archive holds the transcript, source links and free text. It has no claim table, dissent, open questions or confidence.
7. **All of it in Chinese.** The GUI: yes. The CLI, prompts and fallback conclusion: no (USER-11). Install docs are English only; the new-user UX review is Chinese only.

### Findings, worst first

| ID | Sev | Where | Quote | What goes wrong |
|---|---|---|---|---|
| USER-01 | High | AD agents_debate/nodes/judge_node.py:173 | `if self.llm_client is None:` then `raise RuntimeError("No flow-control LLM configured")` | With no API key (the intended setup) the conclusion is a template: stop reason plus 140 characters per agent. |
| USER-02 | High | AD agents_debate/orchestrator.py:423 | `provider_type=self.provider_type,` | Every debater uses one CLI. `AgentConfig.model` is accepted and ignored. |
| USER-03 | High | AD agents_debate/core/config.py:122; AM migrations/0018_rls_prepare.sql:48 | `tenant: str = Field(default="agents_debate", ...` against `p_tenant IS DISTINCT FROM p_user` | AM 0.3 refuses a scope whose tenant is not its user. Memory turns off with "exception details omitted". Static read; no database here. |
| USER-04 | High | AD gui/app.py:849 | `if not bind_authenticated_memory_scope(` | With the DSN set and no login proxy, Start shows an error and no debate runs. Executed: the function returns False. |
| USER-05 | High | AD gui/app.py:2374 | `app_ids = [v for k, v in _os.environ.items() if k.startswith("FEISHU_APP_ID_") and v.strip()]` | The GUI never loads `.env`, yet the Feishu guide says it "auto-detects your current `.env` state". |
| USER-06 | High | AD agents_debate/utils/memory.py:458 | `for investigation in investigations[:_MAX_CROSS_INVESTIGATIONS]:` | Recall ignores the topic and drops the speaker. In a live archive the first speaker opens with "Bob's point about the monorepo tax holds". |
| USER-07 | High | AD docs/installation.md:39 | `streamlit run gui/app.py --server.port 8501` | No loopback flag: the unauthenticated GUI listens on the whole network. |
| USER-08 | Medium | AD README.md:168 | `AGENTS_MEMORY_DSN=<redacted>/postgres` | AM creates database `agents_memory` (AM extensions/memory/provision.py:83). |
| USER-09 | Medium | AD agents_debate/cli.py:435 | `args, remaining = parser.parse_known_args()` | `agents-debate "topic" --rounds 1` asks for the topic again and exits 0 on closed input. `--quick --help` hides the quick options. Executed. |
| USER-10 | Medium | AD README.md:151 | `python examples/feishu_debate.py` | Prints "No Feishu activity started". Same for Feishu guide step 10 and CLAUDE.md:46. Executed. |
| USER-11 | Medium | AD agents_debate/nodes/judge_node.py:58 | `"[Heuristic summary — no judge LLM was available; ...]"` | No language setting. A Chinese GUI shows an English conclusion; agent_node.py:212 answers English users in Chinese. |
| USER-12 | Low | AM docs/usage/agent-memory-only.md:23 | `pip install -e .[dev]` | Fails in zsh: "no matches found". Executed. |

### Lead verification

| Lead | My result |
|---|---|
| D2 | Confirmed, and worse: AM 0.3 row-level security refuses the default scope (USER-03). |
| D6 | Confirmed: HOW_TO_DEBATE.md:110-111 still passes a MiniMax key in its Complete Example. |
| D7 | Confirmed by execution (USER-09). |
| D8 | Partly refuted: AM sorts newest first (`ORDER BY i.last_activity DESC`, repo_reads.py:168). The real gap is no topic filter (USER-06). |
| D9 | Both still true: `MemorySaver` at orchestrator.py:191; Dockerfile line 1 says "GUI SHELL ONLY". |
| D3, X1 | Confirmed: no remote agent can join a debate. |
| M4 | Confirmed: `am --lang` exists; AD has no equal. |
| M5 | Confirmed: no AM doc names the debate's tenant or user. |
| D1, D4, D5, D10, M1-M3, M6 | Not re-run. |

Known, still open and not refiled: the conda name drift and the README-versus-installation `.env` drift (AD docs/issues/README.md, I-027).

### Recommendations

1. Run the judge through the debater CLI when no key is set, and return a structured report.
2. Add `provider` and `model` per agent, and honor them.
3. Use tenant equal to user for memory, fix the DSN database name, and add one contract test both repos run.
4. Load `.env` in the GUI and let one local user use memory without a proxy.
5. Bind the GUI to 127.0.0.1 in `.streamlit/config.toml`.
6. Make recall topic-aware and labelled, and save what was recalled.
7. Replace CLI flags with `run`, `list`, `show`, `doctor` and `--lang`.
8. Fix the doc commands and quote the extras in AM install lines.

### The first three minutes, as they should be

```bash
git clone https://github.com/yalotein/agents_debate.git && cd agents_debate
./run.sh doctor   # makes .venv, installs, checks claude and codex login, memory, language
./run.sh gui      # opens http://127.0.0.1:8501, loopback only
```

Minute one: `doctor` prints one line per check in the user's language, with the fix command for each failure. Minute two: the GUI opens on a filled-in example and says "3 agents x 2 rounds = 6 speeches, about 8-20 minutes, uses your Claude plan quota". Minute three: the debate runs and shows who speaks next. The result page opens on the report: recommendation, confidence, what each side conceded, dissent, open questions and an evidence table. The transcript comes after.

### What this role would do first

Make the default result real. Send the judge prompt through the same CLI the debaters use, ask for the report fields above, and keep the template only as a fallback (USER-01, about 30 lines). Every key-less run ends at that screen, so it is the largest gap between the purpose and what a user sees. Right after, spend five minutes on `examples/verify_memory_integration.py --confirm-live` against a fresh AM 0.3.1 database to settle USER-03 and USER-08 by execution.

**Not checked:** no live debate and no database, so USER-03 and USER-08 are static reads. The memory channel in USER-06 is inferred from archives I did not produce.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| A vetted report as the result, not free text | The archive has metadata, config, agents, messages, resources and conclusion.content, which is free text or a template (agents_debate/utils/export.py:214-285). The judge prompt asks for confidence and gaps only as prose (prompts/__init__.py:325-334). | Archive schema v2 adds a report object: recommendation, confidence (low, medium, high) with the reason, claims[] (claim, by, stance, evidence refs, challenged_by, status of stands, contested, refuted or unverified), concessions[], dissent[], open_questions[], blind_spots[], evidence[] (source, link status, which claims cite it) and memory_used. The GUI result page and agents-debate show render it as Markdown, report first and transcript after. | 1) Judge via the debater CLI (USER-01). 2) Ask it for JSON in that shape and parse with the existing parser in prompts/structured.py; on parse failure keep the text. 3) Add report to export_to_json. 4) Render the sections above the transcript in page_result. No new dependency. |
| CLI command tree | Flags only: --demo, --quick, --provider, --no-web-search, then a second hidden parser for topic, --rounds, --agents, --human and --description (agents_debate/cli.py:224-251 and 417-435). No way to list or read past debates. | agents-debate run <topic> [--rounds N] [--agent name:stance:role[:provider[:model]]]... [--brief TEXT] [--lang en\|zh] [--yes]; agents-debate demo; agents-debate list; agents-debate show <id> [--format md\|json]; agents-debate doctor (CLI logins, .env loaded, memory import, connect, schema and scope, judge path, language). Exit codes: 0 ran, 1 failed, 2 usage or nothing started. | One argparse parser with subparsers in cli.py. Keep --quick and --demo as hidden aliases for one release. list and show reuse the archive scan now inside gui/app.py (_scan_archived_debates), moved to utils/export.py. doctor reuses provider.readiness() and the MemoryClient probe. |
| Per-agent provider, then a remote A2A provider | One provider_type per orchestrator (orchestrator.py:423). The registry holds claude_code and codex (providers/__init__.py:31-34). A2A lives only in agents_memory (AM docs/usage/platform-deployment.md:462-508) and cannot take a debate turn. | AgentConfig.provider and AgentConfig.model per agent. A third registry entry a2a that implements AgentProvider.call_agent by posting the turn instruction to a remote peer and returning its text. Peer entries use the same fields agents_memory uses: id, base_url, agent_id, the name of the environment variable that holds the key, and allowed actions. | Step 1 is USER-02 (field plus one line). Step 2 adds providers/a2a_provider.py, about 80 lines over httpx, with a readiness check that calls the peer's health action; remote text passes through external_input_block like any other speech. Step 3 adds the provider select per agent in the GUI. |
| One memory contract between the two repos | The debate imports extensions.memory.repo in-process and connects with a raw DSN under a service scope that agents_memory 0.3 refuses (USER-03). AGENTS_MEMORY_API_KEY is reserved and unused. Tests on the debate side use a fake repo. agents_memory docs never name the debate's tenant or user. | The debate acts as one real agents_memory identity. Short term: a personal scope with tenant equal to user over the DSN. Later: the access key over /am/v1 so the import and the DSN go away. Each debate is one investigation with topic, agents and report; recall returns prior conclusions and open questions for matching topics, labelled. One contract test file is run by both repos against a real database. | 1) Tenant equal to user defaults and the GUI line (USER-03). 2) Fix the DSN docs (USER-08). 3) Add tests/test_memory_contract.py in the debate repo, skipped without AGENTS_MEMORY_TEST_QA_DSN, and run it in agents_memory's scripts/gate_local.sh. 4) Add a short page in agents_memory docs/usage naming the debate integration and how to list its investigations with am. |
| One language switch for the whole debate | The GUI has LANGUAGES with about 170 keys per language (gui/app.py:105-515). The engine, CLI, prompts and fallback conclusion have no language setting. Docs are English, plus one Chinese README and one Chinese-only review. | DebateConfig.language (en or zh). Source order: explicit flag or GUI choice, then $AGENTS_DEBATE_LANG, then $LANG, the same rule as am --lang. Debater and judge prompts carry one line that fixes the output language. All user-facing engine and CLI strings come from one two-language table. docs/zh/ mirrors install, how-to and the memory guide. | Add the field. Pass the GUI language into the config at start_debate. Add --lang to the CLI. Move the fallback conclusion and CLI prompts into a dict in utils/display.py. Replace the two hard-coded Chinese strings (agent_node.py:212, config.py:85). Translate three doc pages. |
| The first three minutes: one bootstrap script | Three install routes (pip -r, uv, conda) spread over README.md, docs/installation.md and ENVIRONMENT.md. run.sh prints Chinese only, installs into whatever python is active and starts the interactive CLI. No single command tells the user what is missing. | ./run.sh doctor creates .venv, installs from requirements.txt, and prints one line per check with the fix command. ./run.sh gui starts Streamlit on 127.0.0.1. The README quick start is those two lines plus one sentence on time and quota. uv and conda stay in ENVIRONMENT.md as alternatives. | Rewrite run.sh (about 25 lines) to create and use .venv and to dispatch doctor, gui and run. Add the doctor subcommand from the CLI proposal. Replace README.md:89-105 and the same block in README_zh.md. |

## Keys this role needs (names only)

- `claude auth login (CLI session, not a key)`: Debater turns with Claude Code; needed for any live debate test.
- `codex login (CLI session, not a key)`: Debater turns with Codex; needed to test a mixed Claude and Codex debate.
- `AGENTS_MEMORY_DSN`: The debate-to-memory seam as am_app; needed to confirm USER-03, USER-06 and USER-08.
- `AGENTS_MEMORY_TEST_QA_DSN`: agents_memory's database-backed tests and a shared contract test for the debate scope.
- `AM_PG_OWNER_DSN, AM_APP_PASSWORD, AM_MIGRATE_PASSWORD`: Provisioning a fresh agents_memory 0.3.1 database to walk the memory journey from zero.
- `AGENTS_MEMORY_API_KEY`: The access-key path if the seam moves from the raw DSN to agents_memory's HTTP or MCP front door.
- `MODERATOR_LLM_PROVIDER, MODERATOR_LLM_MODEL, MODERATOR_LLM_API_KEY`: Today's only way to get a synthesized judge conclusion; needed to compare it with the template.
- `AGENTS_DEBATE_TRUSTED_USER_HEADER, AGENTS_DEBATE_USER_ID_SECRET`: GUI memory today (proxy identity); needed to test the multi-user path.
- `FEISHU_APP_ID_1..4, FEISHU_APP_SECRET_1..4, FEISHU_GROUP_CHAT_ID`: The Feishu group debate journey.
- `AM_A2A_WEB_PEERS_JSON, A2A_WEB_KEY`: agents_memory A2A peer calls; needed to test a remote agent once a debate can call one.
- `RAGFLOW_API_KEY, RAGFLOW_BASE_URL`: The semantic index recall path instead of the first-20 fallback.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| USER-01 | CONFIRMED | Every quoted line exists. judge_node.py:173-174 raises when llm_client is None, the except branch calls build_fallback_conclusion, and JudgeNode.__init__ takes no provider (orchestrator.py:470-475 passes only llm_client, Feishu and memory). orchestrator.py:364-370 sets the client to None when no key is found and prints 'template conclusion'. Both archives in AD/outputs from today end in the heuristic text, including the line 'no decision recommendation was synthesized'. No guard elsewhere routes the judge through the CLI. Two points against, neither enough to refute: README.md:87 and CLAUDE.md disclose the template conclusion, and the 2026-10-04 review closed M-23 (Medium, 'static template') with this heuristic. That fix replaced a fixed string with transcript-derived lines; it did not add synthesis, so the gap is still true in current code. High stands because README.md:37 says the Judge uses the decision brief and golden rule 1 says no API keys exist on this deployment, so the degraded mode is the only mode. The proposed fix does not break golden rule 1 (it adds no API-key surface). |
| USER-02 | **[Correction]** High → Medium | The facts are right: orchestrator.py:419-426 passes name, persona, stance, self.provider_type, the debate-wide provider_config and system_rules, and nothing else; AgentConfig (core/config.py:70-108) has no provider field; cli.py takes one --provider and the fourth --agents slot is ai\|human\|h; gui/app.py:1448 is one select. But no document promises mixed-provider debates. README.md:85, 87, 118 and 221 all say 'the selected' CLI, so one CLI per debate is the documented design and this is a missing feature, not wrong behaviour on a documented path. The model is settable debate-wide through provider_config (gui/app.py:1593-1594 feeds ClaudeCodeProvider --model), and neither CLI has a temperature flag to pass. What remains is design debt: AgentConfig.model says it 'overrides global configuration' and is silently dead on the provider path. Keep High only if the plan's purpose statement explicitly requires different agent backends to cross-examine each other; I could not see that statement. |
| USER-03 | CONFIRMED | Static chain holds end to end. AD core/config.py:122-123 sets the defaults. AD utils/memory.py:141 probes with list_investigations(self._make_scope()), and :142-145 catches any exception, prints 'Failed to connect to agents_memory; exception details omitted' and disables memory. AM repo_reads.list_investigations goes through repo_base._connect -> rls.connect -> rls.set_context, which calls am_set_context; AM 0018_rls_prepare.sql:46-50 raises 42501 when RLS is active and the tenant is not team_ and differs from the user. AM 0019_rls_enable.sql:57-63 enables RLS on every non-exempt table, and MemoryRepo.from_url adds no bypass. AD README.md:168 and docs/agents_memory_integration.md:47-51 tell users to connect as am_app, the role the gate applies to. AD tests/test_memory_integration.py:269-270 assert the refused pair against a fake repo, so the suite cannot catch it. The GUI path keeps tenant agents_debate and sets user to web_<hash> (gui/auth_identity.py:81), which fails the same rule. Not run against a database. One contrary hint: today's archives look like cross-debate recall worked, so the database behind that run did not enforce RLS for its role (pre-0019, kill switch, or owner DSN). The reviewer's first_check on a fresh 0.3.1 database as am_app is still needed to close the runtime side. |
| USER-04 | **[Correction]** High → Medium | Re-executed: bind_authenticated_memory_scope(DebateConfig(topic='t'), {}, trusted_header='', identity_secret='', memory_dsn_configured=True) returns False, and gui/app.py:849-860 then shows the hardcoded English error and returns False. gui/app.py never builds a MemoryConfig, so a GUI user cannot opt out. Downgraded for three reasons. (1) The failure scenario misstates the trigger: README.md:168 appends the DSN to .env, it does not export it, and the GUI does not load .env (USER-05), so a user who follows the README literally gets a GUI with memory silently off, not a blocked GUI. The block needs the variable exported in the shell. (2) It is a deliberate fail-closed choice that is disclosed: gui/app.py:1462-1463 shows a bilingual warning on the configure page before Start ('debates that request memory will not start if identity is missing'), and docs/agents_memory_integration.md:25 documents it. (3) Nothing is lost; unsetting the variable restores the GUI. The real debt is that single-user GUI memory has no supported path. Planning note: fixing USER-05 alone would make this block every README follower, so the two must ship together, and this becomes High the moment .env is loaded. |
| USER-05 | CONFIRMED | Executed: in a scratch directory holding a dummy .env, importing the full import chain of gui/app.py (streamlit, core.config, orchestrator, both providers, message_gateway, gui.interventions, gui.auth_identity) left the dummy variable unset; an explicit load_dotenv() then set it. The only load_dotenv calls in agents_debate/ and gui/ are cli.py:406 (inside main) and feishu_longpoll_client.py:665 (inside the __main__ block). No pydantic env_file, no Streamlit hook. gui/app.py:2374 reads os.environ only, and the code's own comment at gui/app.py:1631-1632 assumes .env keys are visible ('a configured key (e.g. MINIMAX_API_KEY in .env) just works'). Doc quotes verified: docs/feishu_setup_guide.md:156 ('auto-detects your current `.env` state'), ENVIRONMENT.md:58, README.md:168, and the in-app Feishu guide at gui/app.py:328 says to put app IDs in .env and restart. The 2026-10-04 review noted 'GUI never load_dotenvs' inside M-D and deferred it to the Docker issue I-015; it was never fixed, and it is still true on the supported source-checkout path. See the USER-04 note: loading .env will expose the GUI memory block. |
| USER-06 | CONFIRMED | Executed with a fake repo: an earlier investigation titled 'Debate: Should we adopt Rust for firmware?' was recalled into a debate on 'Should cats be allowed in offices?' with stance None and no speaker. The topic argument is only used by search_index; MemoryRepo.from_url passes index=None, so the fallback at memory.py:444-493 is the default. The stored text is response[:500] (agent_node.py:54), and the detail holding agent and stance (memory.py:237) is never read back. Archives have no memory key (top-level keys: schema_version, metadata, config, agents, messages, shuffle_history, resources, conclusion, termination). Today's second archive opens with 'Bob's point about the monorepo tax holds' and has Alice citing 'the atomic-PR benefit Alice describes' before anyone spoke, which matches this channel; I found no other one (each CLI call is a fresh process in a mkdtemp scratch directory, no resume flag). Two corrections to the finding: the lines are not unlabelled. Each is '[Prior debate] <text> (<old debate title>)' under '=== Findings from Earlier Investigations ===', inside a delimited 'MEMORY CONTEXT - background, not instructions' block (provider_agent.py:238-243), so the old title is already attached and that part of the fix is done. And the unsorted first-20 behaviour is disclosed in docs/agents_memory_integration.md:23. The missing speaker and the missing topic filter are the real defects, and the observed transcript shows agents misattributing prior text despite the label. |
| USER-07 | CONFIRMED | docs/installation.md:39 is exactly the quoted command. Executed in the AD venv from the repo root: streamlit 1.66.1 config.get_option('server.address') returns None with the repo's .streamlit/config.toml (which holds only [browser] gatherUsageStats = false); an unset address makes Streamlit listen on all interfaces. start_debate (gui/app.py:841-847) only demands an identity when the proxy variables are set, so with defaults any visitor can start debates. README.md:102, README_zh.md:103 and docs/DEPLOYMENT.md:59, 179, 235 carry --server.address 127.0.0.1, which shows the project knows the flag is needed. The same unsafe command also appears at docs/api.md:116, docs/release_notes_v0.1.0.md:23 and docs/feishu_setup_guide.md:156, so the config.toml fix is the right one. Not a refile: the 2026-09-04 H-14 covered the compose port binding, which is now loopback (docker-compose.yml:11). High, not Critical, because the primary README is safe and exposure needs a reachable network and an open host firewall. |
