# 01 · Findings Register

Deduplicated on `(file, first 60 chars of summary)` across 10 reviewers (~110 raw findings). `reported_by` lists every reviewer that hit the same defect; the first keeps the row. Skeptic verdicts: **CONFIRMED** / **DOWNGRADED** (new severity kept, reason retained) / **REFUTED** (rejected rows at the bottom) / **NEW** (critic-filed, critic-verified by read). Fixes and directions live in the role files; this register carries the one-line fix.

## Critical

| ID | Finding (file:line) | Reported by | Verdict | Fix size |
|---|---|---|---|---|
| C-01 | v0.1.0 tag and GitHub release do not exist while CHANGELOG.md:7 says "First tagged release" and docs/release_notes_v0.1.0.md:4 declares `**Tag**: v0.1.0` | PM | CONFIRMED | 1 git command + release |
| C-02 | Repo is private with no release/tarball; README.md:112's first quick-start command (`git clone`) fails for the README's stated audience (stranger, ⭐ ask at :249) | PM, USR | CONFIRMED | visibility decision + docs pass |

## High

| ID | Finding (file:line) | Reported by | Verdict | Fix size |
|---|---|---|---|---|
| H-01 | Python floor is 5-way inconsistent: pyproject.toml:10 `>=3.13` vs README.md:8,105 "3.11+" vs CONTRIBUTING.md:10 vs ci.yml:17,43 "3.11" vs Dockerfile slim base; installation.md:7 and :81 contradict each other; pip refuses the documented interpreter (reproduced) | ARCH, FS, PM, USR | CONFIRMED | 1 line + docs pass |
| H-02 | CI on main red since 2026-09-26 (5 consecutive failures, unrecorded anywhere): wheel job dies at pip Requires-Python refusal; test job's Lint step fails with 418 ruff errors (301 auto-fixable); no job ever runs 3.13 (.github/workflows/ci.yml:17,43) | TST | CONFIRMED | `ruff --fix` + matrix |
| H-03 | Dual dependency declarations with different operators AND different sets: requirements.txt == pins vs pyproject >= floors; pyproject omits fastapi/uvicorn/streamlit/requests/psycopg2-binary/cryptography, so `pip install agents-debate` yields a wheel whose webhook server silently disables (webhook_server.py:13-18 `FASTAPI_AVAILABLE=False`) (requirements.txt:8, pyproject.toml:26-36) | ARCH | CONFIRMED | deps list + lockfile |
| H-04 | Citation "verified" is a regex: state.py:409/:423 stamp `verified=True` on arXiv/PMID pattern match; validate_doi is regex (state.py:351-357); nothing fetches; fake ids pass (reproduced); 0 resources across all 56 archives (reproduced); extraction runs after the speech, so README.md:218 "verified before they're spoken" is false in mechanism too | AID, FEAT | CONFIRMED | 10 lines honest / ~80-150 real |
| H-05 | @mention replies are generated blind: agent_node.py:92 writes `temp_state["context"]`, zero readers anywhere; mention content not in history during generation (skeptic refuted the alternate channel); reply also drops resources (CRIT-04) | AID | CONFIRMED | ~30 lines |
| H-06 | Webhook event auth fails open when a bot has no FEISHU_VERIFICATION_TOKEN_n (webhook_server.py:135-137 `if expected_token and ...`); content reaches request_interrupt and "/"-commands reach pause/stop unauthenticated; tests/test_webhook_auth.py:60-63 pins the fail-open as intended | AID, SEC | CONFIRMED | ~15 lines |
| H-07 | Documented example binds the webhook to all interfaces: examples/feishu_debate.py:221 `host="0.0.0.0"` overrides run_server's 127.0.0.1 default (webhook_server.py:317, warning at :325-326) — combined with H-06, unauthenticated remote control on the documented path | SEC, FEAT | CONFIRMED | ~2 lines + fail-closed rule |
| H-08 | No HTTP timeout on the Feishu ingest path (the default transport per docs/feishu_setup_guide.md:75): feishu_provider.py:72, feishu_longpoll_client.py:72,118; a half-open socket freezes the poll thread with no error — interrupts silently die while the debate runs on | AID, REL | CONFIRMED | ~8 lines |
| H-09 | The documented Feishu entrypoint `python examples/feishu_debate.py` (README.md:159) runs the legacy LLM-API stack: FeishuDebateAgent (feishu_debate.py:45,87-88) with `AI_PROVIDER=minimax` default (:49,:111), contradicting README.md:106 "no LLM API keys needed" and :218 "Debaters are Claude Code CLI sessions"; no provider mode exists in that script | FEAT | CONFIRMED | ~30-60 lines |
| H-10 | Feishu send failures swallowed: feishu_agent.py:261 and feishu_provider_agent.py:177 print then `return response` — and send_message's retry catches only RequestException, so an HTTP-200-with-error-code is swallowed on attempt 1; transcript diverges from what the group saw | CQ | CONFIRMED | retry/raise + marker |
| H-11 | Issue board stale: docs/issues/README.md:17-18 rows I-017 ("awaiting review") and I-002 ("needs gh auth") describe a push that happened 2026-09-26; no changelog records the merge | PM, ARCH | CONFIRMED | docs rows |
| H-12 | docs/HANDOFF.md:13 (State block dated 2026-09-04): "GitHub default `main` is still empty (two files)" — contradicts the pushed main; no later slice corrects it | PM | CONFIRMED | ~15 lines |
| H-13 | LONGPOLL_STATUS.md:17,19 reference nonexistent root `examples/check_feishu_setup.py` + `test_feishu_api.py` (real files live in agents_debate/examples/); :43 shows doubled path that only accidentally resolves from a parent dir | PM, ARCH, USR | CONFIRMED | ~6 lines |
| H-14 | Citation/structured-content layer has zero tests: no test calls extract_resources_from_text or asserts the verified flag; all fakes return empty claims — the reproduced H-04 bug is invisible to the suite | TST | CONFIRMED | 2-3 test files |
| H-15 | ClaudeCodeProvider — the highest-blast-radius code (killpg, timeout, stream-json parse) — has zero behavioral tests; only a bare import in the CI wheel job; graph tests use fakes with provider=None | TST | CONFIRMED | fake-claude test file |
| H-16 | CHANGELOG.md:32 claims "Cross-debate memory recall is available via the API/CLI" — cli.py contains no memory code; recall is discarded at provider_agent.py:89 (critic-filed) | CRIT | NEW | 1 line correction |

## Medium (downgraded from High by skeptics)

| ID | Finding (file:line) | Reported by | Verdict | Downgrade reason |
|---|---|---|---|---|
| M-A | Process-global MessageGateway: nodes re-bind the module global (orchestrator.py:89; moderator_node.py:42; feishu_provider_agent.py:140; webhook_server.py:262-284) — pause/stop for one debate would hit all debates in a process | ARCH | DOWNGRADED | Latent: no shipped entry point hosts two debates; GUI resets between runs and enforces one at a time |
| M-B | Consensus score: LLM-authored float or Jaccard word-overlap (moderator_node.py:514), rendered "Consensus NN%" (gui/app.py:1304); heuristic fallback disclosed in architecture.md:72 and changelog | FEAT | DOWNGRADED | Labeling/overstatement issue, not missing feature; fallback disclosed |
| M-C | Memory recall computed then discarded (agent_node.py:263 → provider_agent.py:89); record_citation/close_investigation unwired; recall scoped to current investigation. Critic dissents (wiring is severed, CHANGELOG claims it works — see H-16) | FEAT | DOWNGRADED | Write path works; recall gap is v0.2-disclosed in README:231 |
| M-D | docker-compose.yml:34-35 forwards singular FEISHU_APP_ID/SECRET the code never reads; MINIMAX_*/MODERATOR_LLM_*/WEBHOOK_*/DEBATE_CONTROL_TOKEN not forwarded; GUI never load_dotenvs so bots are invisible in-container regardless | FS | DOWNGRADED | Tracked in open issue I-015 on a README-disclaimed Docker path |
| M-E | 258 print() calls, zero `import logging` in the package (feishu_longpoll_client.py 46, commands.py 44, cli.py 23, webhook_server.py 22); gui/app.py clean | CQ | DOWNGRADED | Output still reaches stdout/journald; prior review rated the same finding Low |
| M-F | Five files over the 500-line convention (gui/app.py 1523, state.py 582, feishu_longpoll_client.py 581, moderator_node.py 569, memory.py 510) while I-014 tracks two | CQ | DOWNGRADED | Docs convention, no runtime impact; prior review rated Medium; deferral reasoned |
| M-G | No reaper on host death: start_new_session detaches the CLI tree; no signal/atexit handler in gui/app.py or cli.py; worker is a daemon thread | REL | DOWNGRADED | Deliberate paths all reap via provider.stop(); orphans die on EPIPE; Docker PID namespace dies with container |

## Medium (as filed)

| ID | Finding (file:line) | Reported by |
|---|---|---|
| M-01 | docs/architecture.md:51 and diagram :23-27 draw a termination node and agent→agent chaining that do not exist; TerminationNode (nodes/termination_node.py:14) is dead but exported | ARCH, FEAT, CQ |
| M-02 | Legacy stacks still exported and example-referenced: orchestrator.py:11 imports DebateAgent; DebateConfig carries ai_provider/model/api_key with a stale `anthropic/claude-3-5-sonnet:beta` default (config.py:148-152) | ARCH, CQ |
| M-03 | DebateState has no reducers (six hand-rolled `state["messages"] + [...]` in agent_node.py); dead fields human_interrupt_requested/message (state.py:160-161) | ARCH |
| M-04 | Dual changelogs: root CHANGELOG.md vs docs/changelogs/ with no tag reconciling them | ARCH |
| M-05 | GUI not in the wheel and relies on a sys.path hack (gui/app.py:21); "pip install, one command" cannot launch the UI | ARCH |
| M-06 | Debater sandbox omits Read/WebFetch/WebSearch/Skill (claude_code_provider.py:26): injected text can read host files and exfiltrate via WebFetch; no untrusted-data delimiters around gateway-injected text (provider_agent.py:142) | AID, SEC |
| M-07 | Prompt References block (provider_agent.py:167-173) vs parser that scrapes only DOI/arXiv/PMID/NCT (state.py:368-426); titles become "Paper with DOI"; feishu_provider_agent.py:209 unclosed-bold typo | AID |
| M-08 | call_agent_streaming uses bare subprocess.run (claude_code_provider.py:305): unkillable by stop(), orphans grandchildren on timeout; zero callers | AID, REL, CQ |
| M-09 | FeishuProviderAgent lacks the ghost-mode raise (feishu_provider_agent.py:126-127 returns "(failed to speak)" pseudo-utterance); mention-precheck copy-pasted and drifted vs feishu_agent.py:227; both hardcode ["Bot_1","Bot_2","Bot_3"] (:158/:246) | AID, CQ |
| M-10 | Ingest errors swallowed into stdout prints with PII: raw group content, sender ids, tracebacks (feishu_longpoll_client.py:206-233, 381-382; webhook_server.py:146-257; message_gateway.py:54-56) | AID, SEC |
| M-11 | Dedup trim on unordered set evicts arbitrary ids (feishu_longpoll_client.py:193-194): busy groups re-process messages → duplicate interrupts | AID, REL |
| M-12 | Dockerfile HEALTHCHECK uses curl absent from the slim base (Dockerfile:56-57): container permanently unhealthy | FS |
| M-13 | outputs/ resolved CWD-relative by both writer and reader (export.py:109; gui/app.py:1206): archives invisible when launched from another directory | FS, FEAT, CRIT |
| M-14 | Stop's SIGKILL can surface as "Debate error" banner (gui/app.py:946-957 worker except) contradicting the stopping hint (:271); should synthesize finished-on-stop | FS |
| M-15 | cache_resource runtime store attaches any new browser session to the running debate (gui/app.py:394-412): cross-user control on a shared host, no auth | FS |
| M-16 | CHANGELOG.md:22 lists "Docker deployment" under 0.1.0 Added while README.md:179-186 says not supported | PM |
| M-17 | CONTRIBUTING.md:27 "Before you push" with no branch/PR model; dead conda env name (vs HANDOFF) | PM |
| M-18 | docs/plans/README.md:26 next-action still lists merge-then-push steps that are complete | PM |
| M-19 | quick_start.py hardcodes `AI_PROVIDER = MINIMAX` + MINIMAX_API_KEY (examples/quick_start.py:59,82): judge silently degrades to template conclusion with no MODERATOR_LLM_* honor | USR |
| M-20 | Private gateway hostname shipped as MINIMAX_BASE_URL default in .env.example:17 AND as code default in utils/llm.py:212 (value redacted; location only) | USR, SEC |
| M-21 | UI defaults to Chinese for an English-first README (gui/app.py:373); selector buried in sidebar | USR |
| M-22 | `claude --version` verifies existence not login (README.md:117 vs prereq :106); no expectation-setting on debate duration ("3 minutes" is the video) | USR |
| M-23 | Default conclusion is a static template (judge_node.py:104): all 56 archives end in it when no flow LLM is configured | FEAT |
| M-24 | record_citation and close_investigation exist, tested, and have zero production callers (utils/memory.py:296,207; speech persists only first 500 chars, agent_node.py:401) | FEAT |
| M-25 | Structured argumentation contract is prompt-only; StructuredDebateAgent (structured_agent.py:13) never on the product path; no compliance validator | FEAT |
| M-26 | provider_type="codex" passes setup and fails N speeches later as "(failed to speak: not implemented)" (codex_provider.py:39; orchestrator.py:74) | FEAT |
| M-27 | pydantic v1-style `class Config:` on a >=2.11 pin (core/persona.py:51; core/config.py:193) | CQ |
| M-28 | Two example trees; 15+ live-API scripts named test_*.py in root examples/ (pytest-safe only via testpaths, pyproject.toml:68) | CQ |
| M-29 | Secret scanner has no hostname/URL allowlist rule (scripts/scan_secrets.py:35) — exactly why M-20 survived CI | SEC |
| M-30 | No failure circuit-breaker: a dead CLI burns its full 300s timeout once per speech slot and the moderator counts placeholders as spoken (agent_node.py:422-433; moderator_node.py:315-322); nothing ever sets is_active on failure | REL |
| M-31 | /api/control/stop sets a flag on the module-global gateway — decorative unless the webhook server shares the debate process (webhook_server.py:279-284); even co-hosted, stop latency bounded by provider timeout | REL |
| M-32 | GraphRecursionError abort exports nothing: export runs only on the success path (orchestrator.py:384-390 vs except :400-406); crowd-driven abort loses the whole transcript | REL |
| M-33 | CI lint excludes tests/ entirely; no GUI tests (ci.yml:31-34) | TST |
| M-34 | mypy configured + in dev extras, never installed or run anywhere | TST |
| M-35 | orchestrator.setup() covered only by the credential-gated skipped test (tests/test_basic.py:104-124) | TST |
| M-36 | "One env var to enable memory" is false for the README's audience: requires the private agents_memory package, silently no-ops otherwise (README.md:94,174 vs memory.py:115-124) (critic-filed) | CRIT |
| M-37 | docs/api.md:60 documents `python examples/quick_start.py "Topic here"` — no argv support exists (quick_start.py:97) (critic-filed) | CRIT |
| M-38 | @mention reply path drops resources: agent_node.py:95 unpacks `_resources`, :109 never passes them (normal path does at :391) (critic-filed) | CRIT |

## Low

| ID | Finding (file:line) | Reported by |
|---|---|---|
| L-01 | create_initial_state scrambles configured order: `insert(0, ...)` per supporter (state.py:191) — reproduced: X,Y,Z,W configured → Y,W,X,Z | ARCH |
| L-02 | control_resume parses body with no guard (webhook_server.py:267-269): non-JSON POST → 500 | FS |
| L-03 | Dockerfile stale "streamlit not in requirements" comment (:32-33) + base tag below both candidate floors (:10) | FS |
| L-04 | Classifier advertises 3.11 while requires-python rejects it (pyproject.toml:21); name agents-debate vs import agents_debate | PM |
| L-05 | README quick start never mentions .env; installation.md:24 inserts `cp .env.example .env` as a step — two step-counts for one path | USR |
| L-06 | parse_structured_response slices first-to-last fence (prompts/structured.py:219): prose fences break the parse silently | AID |
| L-07 | Silent except-pass blocks (utils/memory.py:377,439; gui/app.py:577,604,1085) | CQ |
| L-08 | Mixed-language defaults/strings/comments (core/config.py:75; core/persona.py:28; agent_node.py:72,105; feishu_longpoll_client.py:59,102) | CQ |
| L-09 | No dependency vulnerability scan in CI; no Dependabot (ci.yml:22) | SEC |
| L-10 | Scratch mkdtemp dirs never reclaimed (claude_code_provider.py:69) | SEC, REL |
| L-11 | Ghost-mode race: raise keys off gateway flags at kill-instant; flags can be consumed first (provider_agent.py:116-118) | REL |
| L-12 | Export only at finish: a restart mid-debate loses the runtime store + MemorySaver checkpoint (gui/app.py:597-605) — bounded by I-016 scope | REL |
| L-13 | LLM SDK default timeouts (600s × 2 retries) with no explicit policy (utils/llm.py:46,105,159,218) | REL |
| L-14 | Webhook event delivery untested: tests post an empty event, assert only status codes (test_webhook_auth.py:19) | TST |
| L-15 | 14 live-API test_*.py scripts in examples/ | TST |
| L-16 | "Research reports enabled" printed on the provider path where enable_research changes nothing (orchestrator.py:230) | FEAT |
| L-17 | README_zh.md:12 dead anchor; `## 🎁 What you get` section header missing (critic-filed) | CRIT |
| L-18 | ENVIRONMENT.md:28-29 committed personal note about local venv resolving langgraph 1.2.9 vs pinned 0.3.21 (critic-filed) | CRIT |
| L-19 | examples/HOW_TO_DEBATE.md:15,:29 teaches legacy persona path + dead conda env (critic-filed) | CRIT |

## Unverifiable from the tree

| Item | Note |
|---|---|
| I-001 secret rotation | The Firecrawl key and two Feishu app secrets remain in git history (commits `ebc893e`, `1c67537`); rotation happens at the providers and cannot be confirmed from the repo. Owner: Frank. |

## Rejected during verification

None. All 25 High/Critical findings sent to skeptics came back CONFIRMED (18) or DOWNGRADED-with-reason (7); zero were refuted.

## Dropped at intake

Zero findings were dropped for missing quotes or missing fix/direction; every reviewer returned the full schema.
