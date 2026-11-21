# 15 · Memory layer fit

**Lens:** what a debate writes to and reads from memory
**Score:** **4.0 / 10**
**Bottom line:** agents_memory is a sound store, and the five rescue items I spot-checked are fixed in the code. It does not serve adversarial debates yet. agents_debate reaches it through a private in-process import with a tenant and user it picks itself. On agents_memory 0.3.x that default scope is refused by row-level security (RLS, a database rule that hides other tenants' rows), so debate memory turns itself off behind a misleading 'Failed to connect' warning. When it does run, each speech is stored as a flat 500-character note, the record of who attacked which claim is lost, well-cited claims are marked contested, and the next debate is fed its own speeches labelled as prior debates.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Memory-layer fit (role: memory-fit)

**Score: 4.0 / 10.** agents_memory is a sound store. It does not serve adversarial debates yet, and on the current release the link between the two repos is most likely switched off.

### Scope read

- agents_memory (`the AM checkout`, 5677bdf, v0.3.1): `extensions/memory/repo*.py`, `recall*.py`, `scopes.py`, `rls.py`, `verbs.py`, `server_tools_investigations.py`, migrations 0001, 0005, 0018, 0019, the three memory architecture docs, the 2026-11-19 review README and remediation plan, the rescue track file, and four issue files from 2026-11-21.
- agents_debate (`the AD checkout`, f6d2a8d): all of `agents_debate/utils/memory.py`, the call sites in `orchestrator.py`, `nodes/agent_node.py`, `nodes/judge_node.py`, `utils/research.py`, `core/config.py`, `gui/auth_identity.py`, `docs/agents_memory_integration.md`, `tests/test_memory_recall.py`.
- Executed: the three debate memory test files (63 passed), and a probe at `/tmp/memfit-probe/probe.py` that wires the real `MemoryClient` to the real `select_salient` and `heuristic_narrative`. Postgres was replaced by in-memory rows in the same order as the SQL. No database, server or model was started.

### What is good

- The store is event-sourced with a real idempotent append (`extensions/memory/repo_base.py:141-194`).
- Row-level security (RLS, a database rule that hides other tenants' rows) has a checked gate, a policy per table and a kill switch (`migrations/0018_rls_prepare.sql:44-55`, `0019_rls_enable.sql`).
- One verb registry feeds MCP, HTTP, CLI and Skill, and one builder turns a verified key into a scope (`extensions/memory/verbs.py:47-110`, `scopes.py:23-36`).
- The pieces a debate needs already exist: ruled-out directions with a reason, and claim-to-source provenance with a stance (`repo_investigations.py:117`, `:170`).
- The debate adapter fails safe and never prints a DSN (`agents_debate/utils/memory.py:129-135`).

### Findings, worst first

| ID | Sev | Where | What | Evidence |
| --- | --- | --- | --- | --- |
| MEMA-01 | High | `ad core/config.py:122`, `am 0018_rls_prepare.sql:48` | Default scope `agents_debate` / `debate_system` is refused by RLS on 0.3.x, so memory turns off behind 'Failed to connect' | static |
| MEMA-02 | High | `ad utils/memory.py:172` | The debate holds a database login and names its own tenant; key check, membership check and revocation are skipped | static |
| MEMA-03 | High | `ad utils/memory.py:458` | Recall ignores the topic, starts with the running debate, and passes placeholders on as findings | executed |
| MEMA-04 | High | `ad utils/memory.py:386` | Every citation is stored as 'uncertain', so cited claims come back '[contested]' | executed |
| MEMA-05 | High | `ad nodes/agent_node.py:54` | Flat 500-character notes: no claim ids, rebuttal links, concessions or ruled-out ideas | executed |
| MEMA-06 | High | `ad utils/memory.py:338` | Outcome is never applied: one cut-off verdict is decided, every speech stays open forever | executed |
| MEMA-07 | High | `ad tests/test_memory_recall.py:215` | 63 tests pass against fakes that differ from the real API | executed |
| MEMA-08 | Medium | `ad docs/agents_memory_integration.md:110` | No web, MCP or CLI login can open the scope the debate writes to | static |
| MEMA-09 | Medium | `ad utils/memory.py:565` | One failed call drops every later speech and the verdict | executed |
| MEMA-10 | Medium | `ad pyproject.toml:55` | No version pin; private import; four places already drifted | executed |
| MEMA-11 | Low | `am extensions/memory/_dsn.py:73` | Maintenance role is opt-in and falls back to the table owner silently | static |
| MEMA-12 | Low | `am scripts/gate_local.sh:46` | Coverage issue closed without meeting its own acceptance line | static |

Motivating lines:

- MEMA-01: `OR (p_tenant !~ '^team_' AND p_tenant IS DISTINCT FROM p_user)) THEN`. The debate sends tenant `agents_debate` and user `debate_system`. agents_memory's own test pins the refusal: `for tenant, ok in [(team, False), ("u2", False), ("u1", True), (None, True)]:`. The defaults work only with the table-owner role, which bypasses RLS.
- MEMA-02: `return MemoryRepo.from_url(_psycopg3_dsn(dsn))`, against agents_memory's rule `No memory tool takes a tenant or user argument.`
- MEMA-03: probe output inside the work-week debate: `7. [Prior debate] work-week speech 0 (no provenance recorded yet) (Debate: Should the team adopt a four-day work week?)`.
- MEMA-04: `stance=_STANCE_MAP.get("neutral", "uncertain"),` gives `AlphaFold predicts binding pockets well enough for docking [contested]` for a claim with a 0.9-confidence source.
- MEMA-06: `summary = summary[:500]` cuts the verdict; no verb changes a finding's status.
- MEMA-07: the fake returns `why=[]`; the real type is `why: str = ""`, so the Evidence lines never print.
- MEMA-09: probe output `conclusion stored  -> False` after one failed citation write.

### Does the data model capture debate structure?

No. agents_memory stores findings (summary, detail, status), ruled-out directions, and claim-to-source provenance. It has no claim-to-claim link, no author field that recall returns, and no way to change a finding's status. agents_debate uses even less: it writes the first 500 characters of each speech as an open finding, never calls `record_ruled_out`, and maps 'disputed' to 'open'.

### Lead verification

| Lead | Result |
| --- | --- |
| D2 direct DSN, in-process import | Confirmed and extended: it also skips the key check, and the default scope is refused under RLS (MEMA-01, MEMA-02) |
| D8 'first 20, unsorted' | Partly refuted: `repo_reads.py:168` sorts by `last_activity DESC`. The real faults are no topic match and the running debate coming first (MEMA-03) |
| M5 no debate integration on the memory side | Confirmed: grep for 'debate' in `extensions/` and `scripts/` Python finds nothing |
| D10 rescue claims | Five closed items spot-checked by reading code, all fixed (below) |

Rescue spot-check (static read, not executed):

| Item | Current code | Verdict |
| --- | --- | --- |
| Gateway passes unscoped routes (the 7 Criticals) | `extensions/platform/gateway/policy.py:119-125` returns `DENY_RULE` unless a rule matches | Fixed |
| Removed member's team key on HTTP routes | `extensions/platform/app.py:301-306` wires `require_live_principal` into the datasets, agent and A2A routers; prompt templates are tool verbs behind the same guard (`verbs.py:73-76`) | Fixed |
| Retention leaves annotations (FEAT-08) | `extensions/memory/retention_documents.py:139` deletes them | Fixed |
| Dataset bound by name (ARCH-03) | `extensions/memory/scope_datasets.py:40` resolves by stored id | Fixed |
| API key as a model-visible tool argument (CRIT-03) | `extensions/memory/server.py:15-20`; no `api_key` in `server_tools_*.py` | Fixed |

Two follow-up issues are marked resolved with a gap: MEMA-11 and MEMA-12. The track's '0 deferred and 0 partial' is slightly too strong.

### Recommendations

1. Reproduce MEMA-01 on a real 0.3.1 database as `am_app`.
2. Make the debate identity a valid scope and print the real refusal reason.
3. Fix the three recall bugs in one small change (skip self, support stance, no placeholders).
4. Add one contract test that runs in both gates.
5. Move `MemoryClient` to `/am/v1/tools` with `AGENTS_MEMORY_API_KEY`; delete the DSN from the debate.
6. Agree on Debate Record v1 and add the closing outcome pass.
7. Replace disable-on-first-failure with three strikes.
8. Correct the debate docs (integration guide lines 23 and 110, README line 73).

### The one contract the two repos should share

**Debate Record v1.** One investigation per debate. Each claim is one finding whose `detail` carries `schema: debate/1`, `agent`, `stance`, `round`, `replies_to` and `relation`. Each citation is one provenance row with a real stance. At close the judge resolves every claim as decided, ruled out or still open. The scope comes only from an agents_memory API key, over `/am/v1/tools`. One test file pins all of this and runs in both gates.

### What this role would do first

Apply migrations 0001-0019 to a scratch database, connect as `am_app`, and run the 'Live end-to-end check' snippet from `docs/agents_memory_integration.md:68-76`. If it prints 'Failed to connect to agents_memory', debate memory is dead on the current release and the scope fix (MEMA-01) comes before every other item here.

Not checked: nothing was run against a real Postgres, so MEMA-01, MEMA-02, MEMA-08 and the five rescue spot-checks rest on reading code. The semantic index path and the LLM recall narrative were not exercised.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| Debate Record v1: the one contract both repos share | The contract is a Python import of extensions.memory.repo.MemoryRepo plus whatever method shapes that class has this week. Nothing is written down and nothing tests it. | A versioned JSON contract carried over the existing agents_memory tools. One investigation per debate. Each claim is one finding with detail = {schema: 'debate/1', kind: 'claim', agent, stance, round, replies_to, relation}. Each citation is one provenance row with a real stance. Close writes outcomes per claim plus the full verdict. Scope comes only from the API key. | Write the contract as one page in agents_memory docs/architecture and link it from agents_debate docs. Add the detail fields in agent_node._store_speech_memory. Add the shared contract test (MEMA-07) that asserts the fields round-trip. No migration is needed because detail is already JSON. |
| Front-door memory client | MemoryClient builds a SQLAlchemy engine from AGENTS_MEMORY_DSN and passes its own tenant and user (utils/memory.py:163-172, 571-591). AGENTS_MEMORY_API_KEY is read and never used. | MemoryClient is a thin HTTP client: POST {base}/am/v1/tools/{name} with Authorization: Bearer AGENTS_MEMORY_API_KEY. Config keeps enabled, base_url, api_key and an optional workspace_id. The methods start_investigation, record_finding, record_citation, close_investigation and get_debate_memory_summary keep their names. | Replace _create_repo and the three scope helpers with one _call(name, args) that uses requests (already a dependency). Map each wrapper method to its tool. Delete dsn, tenant and user from MemoryConfig and psycopg from the memory extra. Keep the DSN path for one release behind a deprecation warning. |
| Claim graph inside finding detail | A finding is summary plus free-form detail; the debate writes {agent, stance} and recall drops it. There are no links between claims. | record_finding returns event_id as the claim id. A reply stores replies_to = that id and relation = attack, support, concede or question. recall_investigation returns a claims list: id, agent, stance, round, relation, replies_to, status. From it a reader can list unanswered attacks (blind spots) and conceded claims. | agents_memory: select event_id in the recall findings query (repo_reads.py:266) and add a claims list to Recall.to_dict when detail.schema is 'debate/1'. agents_debate: keep a per-debate map from message id to event_id and fill replies_to from the message the speaker answers. |
| Outcome pass at debate close | close_investigation writes one decided finding with the first 500 characters of the verdict. Findings cannot change status. record_ruled_out exists and the debate never calls it. | A findings.resolve verb appends a finding_resolved event and sets the projection status and a reason. At close the judge returns a verdict per claim id; the debate calls findings.resolve for each and record_ruled_out for rejected lines of argument. An investigation with a closing event is 'complete'; one without is 'incomplete' and recall says so. | Add the verb to verbs.py and repo_investigations.py (the registry exposes it on MCP, HTTP and CLI). In judge_node, extend the summary prompt to return a list of {claim_id, outcome, reason}; fall back to leaving claims open when no flow-control model is configured. |
| Topic recall for the next debate | get_relevant_claims walks the 20 most recently active investigations, the running one first, and copies their list items, placeholders included. | One call, recall_for_topic(topic, k, budget_chars): only complete earlier debates, ranked by meaning with the existing search_memory tool under the caller's key, returning decided claims, ruled-out directions and still-open questions with the debate title and date. The running debate is excluded. | First ship the 15-line filter in MEMA-03. Then, once the client uses the front door, call search_memory with the topic, group hits by thread_id, and call recall_investigation with budget_chars for the top three. |
| Cross-repo gate and version handshake | No version pin, no shared test. agents_debate's memory tests run only against fakes; agents_memory does not know the debate exists (lead M5). | One contract test file lives in agents_memory and is run by both gates. The front door reports its contract version (for example in GET /am/v1/tools), and the debate refuses to enable memory with a clear message when the version is outside its tested range. | Add tests/test_debate_contract.py to agents_memory, driven through /am/v1/tools with a minted key on the QA database. Add a memory-contract step to agents_debate's checks that runs it when AGENTS_MEMORY_TEST_QA_DSN is set. |

## Keys this role needs (names only)

- `AGENTS_MEMORY_TEST_QA_DSN`: The 1155 database-backed agents_memory tests that skip today, and the proposed cross-repo contract test.
- `AGENTS_MEMORY_MIGRATE_DSN`: Applying migrations 0001-0019 to a scratch database so MEMA-01 can be reproduced under real row-level security.
- `AGENTS_MEMORY_DSN`: The current direct path as role am_app; needed once to confirm the RLS refusal, then retired from agents_debate.
- `AGENTS_MEMORY_API_KEY`: A personal sk_am_ key for a debate service account; the credential for the front-door client.
- `AM_MAINT_PASSWORD`: Creates the am_maint role so maintenance jobs stop falling back to the table owner (MEMA-11).
- `AGENTS_DEBATE_TRUSTED_USER_HEADER`: Testing the GUI's per-user memory scope.
- `AGENTS_DEBATE_USER_ID_SECRET`: Deriving the GUI memory user id; needed together with the trusted header.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| MEMA-01 | CONFIRMED | Every link of the chain is in the code. ad config.py:122-123 and memory.py:87-88 default to tenant 'agents_debate' / user 'debate_system'. MemoryClient.__init__ (memory.py:141) calls list_investigations(self._make_scope()); am repo_reads.py opens `self._connect(tenant=scope.tenant, user=scope.user_id)`, which goes through rls.connect -> rls.set_context -> am_set_context. 0018_rls_prepare.sql:46-49 raises 42501 when RLS is active and a non-team tenant differs from the user; 0019 enables RLS without FORCE, so only the owner role bypasses it. rls.py:29-30 turns 42501 into NOT_FOUND and memory.py:142-145 swallows it and sets enabled=False. ad docs (agents_memory_integration.md:47,84 and README.md:168) tell the operator to use role am_app. The pinning test exists at am extensions/memory/test_migration_0018.py (not tests/ as cited) with the quoted tuple list. gui/auth_identity.py:81 sets only `memory_config.user`. No guard found: nothing in ad sets tenant = user, and ad's own live acceptance script (tests/acceptance/scripts/live_agents_memory_boundary.py:107-110) also uses a tenant that differs from the user. Two corrections: it is not silent, it prints the generic 'Failed to connect to agents_memory; exception details omitted', which misleads; and RLS shipped 2026-11-21 (v0.3.0) while ad HEAD is 2026-11-16, so this is version drift, not an old bug. Not run against a database (no QA DSN in my environment); a run of the doc snippet as am_app on migrations 0001-0019 would settle it beyond static reading. |
| MEMA-02 | **[Correction]** High → Medium | The facts hold: memory.py:172 builds MemoryRepo.from_url from the DSN, memory.py:96-97 says api_key is unused, and am team-shared-memory.md:289-290 states the opposite rule. am's own threat model (team-shared-memory.md, 'What it does not protect against') says any am_app session can set its own context and that the main control is the KeyResolver check on every request, which this path skips. But the failure scenario shows no privilege gain: the person who can edit the debate config already holds AGENTS_MEMORY_DSN, and that credential gives the same access with psql, with or without agents_debate. The GUI multi-user path does not let a user pick the scope (gui/auth_identity.py:81 derives it from the trusted proxy header), and ad docs disclose that `user` is 'not authenticated end-user identity'. So this is an architecture and least-privilege debt (second app holding the trusted role; no audit identity; no revocation), not a hole an outsider can use. It becomes High only if the am_app DSN is handed to people who are not memory operators; that is a deployment fact I could not check. The proposed direction (HTTP front door with a Bearer key) is still right and would also remove MEMA-01. |
| MEMA-03 | CONFIRMED | I re-ran /tmp/memfit-probe/probe.py and got the reviewer's output: debate 2's block lists four of its own speeches as '[Prior debate] ... (no provenance recorded yet)' and nothing from debate 1; debate 3's first speaker gets '[Prior debate] No evidence gaps — every open finding has supporting provenance.' The probe's stand-in repo matches the real code where it matters: am repo_reads.py orders `ORDER BY i.last_activity DESC` and does not exclude any investigation; recall(use_llm=False) uses heuristic_narrative, whose placeholders are at recall_llm.py:192-195; from_url defaults index=None and repo_documents.py returns 'ragflow_index_not_configured', so the semantic branch cannot run through this client. In ad, the loop at memory.py:458-495 has no check against self.investigation_id and never uses `topic` on this branch; the only guard is the `text in already` dedupe at memory.py:540, which the still_open suffix defeats. No test covers self-exclusion. One part is already disclosed: agents_memory_integration.md:24 says the fallback is not a recency or semantic ranking, so 'ignores the topic' alone is a documented limit. Labelling the current debate's speeches and am placeholder text as prior findings is not documented and is wrong on the default path, so High stands. The probe replaces Postgres with in-memory rows; a run against a real QA database would confirm the ordering end to end. |
| MEMA-04 | CONFIRMED | memory.py:386 and memory.py:279 both hard-code `_STANCE_MAP.get("neutral", "uncertain")`; neither method takes a stance. am recall_select.py:330 returns contended when the only evidence is uncertain, and has_support (line 320-321) needs a 'support' row, so no debate claim can ever count as supported. Re-running the probe printed 'AlphaFold predicts binding pockets well enough for docking [contested]' and '... (only uncertain/contradicting evidence)' for a claim with a 0.9-confidence URL citation. No guard, no test and no doc line makes this a deliberate choice: agents_memory_integration.md:21 describes the support/oppose/neutral mapping for speeches and says nothing about citations. The effect is inverted labels (cited claims look weaker than uncited ones), which is wrong behaviour whenever memory is on and a speech has a source. The blast radius is small (labels in recall text; source and confidence are still stored), so a reader could argue Medium, but by the scale it is wrong behaviour on the documented path. The fix should consider the `verified` flag already in citation_details instead of a blanket 'support'. |
| MEMA-05 | **[Correction]** High → Medium | The facts hold. agent_node.py:53-58 writes the first 500 characters of a speech with status 'claimed'; memory.py:237 puts agent and stance in detail; am recall_select.py uses detail only for detail.risk (lines 285-287, 338, 430); the findings table has summary, detail and status (0001_initial.sql:52-62); nothing in agents_debate calls record_ruled_out; the probe shows 'ruled_out' maps to a status am rejects. But this is a missing feature, not a broken promise I can find in the repo. The ad README promises 'structured findings + evidence chains' (README.md:42), which is what is stored; the phrase 'cross-examination that uncovers blind spots' appears nowhere in README.md, CLAUDE.md or the integration doc, so the 'core promise' basis for High is not shown. The debate state itself has only stage names (core/state.py:23-25 REBUTTAL, COUNTER), no reply or target field, so there is no structure being dropped at the memory seam. The ValidationError scenario is latent: no product caller passes status='ruled_out' (callers use 'claimed', 'verified', 'research_report', 'research_finding'; the last two fall back to 'open'). |
| MEMA-06 | **[Correction]** High → Medium | The facts hold. close_investigation (memory.py:337-343) only records one finding with status 'verified' -> 'decided'; memory.py:235 cuts it to 500 characters; judge_node.py:114 is the only caller. In am there is no statement that updates a finding's status (grep for UPDATE ... findings / SET status finds only api_keys, invites, accounts, memories and ragflow_tenants), and recall_select.py:307-308 splits open and decided purely by the stored status with no supersede rule. The probe shows both speeches still under what_matters_now after close. But nothing documented is broken: the integration doc promises one finding per speech and a conclusion at the end, the truncation is stated in the docstring ('truncated to keep events compact'), and the full verdict stays in the local debate archive. Fixing it needs a new verb in agents_memory, which is a feature. That is design debt on the scale, not wrong behaviour on a documented path. |
| MEMA-07 | **[Correction]** High → Medium | Confirmed parts: I ran the three files and got '63 passed'; test_memory_recall.py:485 fakes `why=[]` while am repo_models.py declares `why: str = ""`, so the Evidence branch at memory.py:530-533 is dead code that no test catches (probe: type(why) = str); the fake Scope classes accept any thread id and any tenant/user pair. Refuted part: 'no test in either repo runs the debate client against the real MemoryRepo' is false as written. tests/acceptance/scripts/live_agents_memory_boundary.py builds `MemoryRepo.bound(connection)` on AGENTS_MEMORY_TEST_QA_DSN and runs start, finding, citation, recall and two orchestrated debates through the real client; installed_cli_memory_boundary.py and w12_database_gui_probe.py sit beside it. What is true is narrower: that script is manual (tests/acceptance/README.md:11 says scripts are not auto-run by pytest), no gate in either repo calls it, and it was added on 2026-11-02, before RLS; its own scope (tenant 'agents_debate_qa_<hex>', user 'isolated-boundary-test') would be refused under am_app at 0.3.x. The unit tests also say what they are ('with a fake repo', 'Hermetic unit tests (no database needed)'), so they do not lie; they leave a contract gap. That is a missing automated contract test, which is design debt. The fix is smaller than proposed: update the existing live script's scope and wire it into scripts/gate_local.sh instead of writing a new 70-line test. |
