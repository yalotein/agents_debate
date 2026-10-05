# 01 · Findings Register

Deduplicated on `(file, first 60 chars of summary)` across 10 reviewers (~110 raw findings). `reported_by` lists every reviewer that hit the same defect; the first keeps the row. Skeptic verdicts: **CONFIRMED** / **DOWNGRADED** (new severity kept, reason retained) / **REFUTED** (rejected rows at the bottom) / **NEW** (critic-filed, critic-verified by read). Fixes and directions live in the role files; this register carries the one-line fix.

**Status column** (added at M6 closure, 2026-10-05): `fixed (<commit>)` cites the
commit that closed the row, verified against the tree at closure time —
M1 `c720cab`, M2 `cd5941a`, M3 `d1b63a9`, M4 `38fff29`/`6e1504a`/`85bc0fc`/`a1c203e`,
M5 `3eb19e1`/`40d6bd9`/`a034234`, M4/M5 review fixes `dc6bcd9`, records pass
`b32b373`/`cc7974e`. `deferred (I-0xx)` points at the open issue carrying the
written reason. Rows the closure verification found only partly landed say so.

## Critical

| ID | Finding (file:line) | Reported by | Verdict | Fix size | Status |
|---|---|---|---|---|---|
| C-01 | v0.1.0 tag and GitHub release do not exist while CHANGELOG.md:7 says "First tagged release" and docs/release_notes_v0.1.0.md:4 declares `**Tag**: v0.1.0` | PM | CONFIRMED | 1 git command + release | deferred (I-002) — M0.4, Frank; release notes corrected and unblocked by `cd5941a` |
| C-02 | Repo is private with no release/tarball; README.md:112's first quick-start command (`git clone`) fails for the README's stated audience (stranger, ⭐ ask at :249) | PM, USR | CONFIRMED | visibility decision + docs pass | fixed 2026-10-05 — decision (Frank): repo stays private; the audience is the in-house dev worker ("Yalotein fella") and collaborators. README/README_zh re-addressed (issues → docs/issues/, clone → you-already-have-the-checkout); public flip still gated on I-001 rotations |

## High

| ID | Finding (file:line) | Reported by | Verdict | Fix size | Status |
|---|---|---|---|---|---|
| H-01 | Python floor is 5-way inconsistent: pyproject.toml:10 `>=3.13` vs README.md:8,105 "3.11+" vs CONTRIBUTING.md:10 vs ci.yml:17,43 "3.11" vs Dockerfile slim base; installation.md:7 and :81 contradict each other; pip refuses the documented interpreter (reproduced) | ARCH, FS, PM, USR | CONFIRMED | 1 line + docs pass | fixed (`c720cab`) — floor 3.13 aligned across pyproject/README×2/CONTRIBUTING/Dockerfile/installation/CI |
| H-02 | CI on main red since 2026-09-26 (5 consecutive failures, unrecorded anywhere): wheel job dies at pip Requires-Python refusal; test job's Lint step fails with 418 ruff errors (301 auto-fixable); no job ever runs 3.13 (.github/workflows/ci.yml:17,43) | TST | CONFIRMED | `ruff --fix` + matrix | fixed (`c720cab`) — causes root-caused (ruff 0.16 widened defaults, not rot; scope pinned, matrix 3.13-only, wheel job installs `whl[server]`); the green GitHub run lands when Frank pushes (origin/main last ran red 2026-09-26, run 36234252931) |
| H-03 | Dual dependency declarations with different operators AND different sets: requirements.txt == pins vs pyproject >= floors; pyproject omits fastapi/uvicorn/streamlit/requests/psycopg2-binary/cryptography, so `pip install agents-debate` yields a wheel whose webhook server silently disables (webhook_server.py:13-18 `FASTAPI_AVAILABLE=False`) (requirements.txt:8, pyproject.toml:26-36) | ARCH | CONFIRMED | deps list + lockfile | fixed (`c720cab`) — `server`/`gui`/`memory` extras; requirements.txt is `-e .[...]`; CI asserts `FASTAPI_AVAILABLE` on the wheel |
| H-04 | Citation "verified" is a regex: state.py:409/:423 stamp `verified=True` on arXiv/PMID pattern match; validate_doi is regex (state.py:351-357); nothing fetches; fake ids pass (reproduced); 0 resources across all 56 archives (reproduced); extraction runs after the speech, so README.md:218 "verified before they're spoken" is false in mechanism too | AID, FEAT | CONFIRMED | 10 lines honest / ~80-150 real | fixed (`d1b63a9` honest flags + `40d6bd9` existence checks) — `format_valid` vs `verified` split, then bounded HEAD/ranged-GET verification with cache and budget |
| H-05 | @mention replies are generated blind: agent_node.py:92 writes `temp_state["context"]`, zero readers anywhere; mention content not in history during generation (skeptic refuted the alternate channel); reply also drops resources (CRIT-04) | AID | CONFIRMED | ~30 lines | fixed (`d1b63a9`) — `extra_context` wired through `generate_response`, mention text delivered as delimited external input, resources carried |
| H-06 | Webhook event auth fails open when a bot has no FEISHU_VERIFICATION_TOKEN_n (webhook_server.py:135-137 `if expected_token and ...`); content reaches request_interrupt and "/"-commands reach pause/stop unauthenticated; tests/test_webhook_auth.py:60-63 pins the fail-open as intended | AID, SEC | CONFIRMED | ~15 lines | fixed (`d1b63a9`) — `strict_bot_tokens=True` 503s token-less bots off-loopback; url_verification still answers |
| H-07 | Documented example binds the webhook to all interfaces: examples/feishu_debate.py:221 `host="0.0.0.0"` overrides run_server's 127.0.0.1 default (webhook_server.py:317, warning at :325-326) — combined with H-06, unauthenticated remote control on the documented path | SEC, FEAT | CONFIRMED | ~2 lines + fail-closed rule | fixed (`d1b63a9`) — binds `WEBHOOK_HOST` default 127.0.0.1 (examples/feishu_debate.py:156) |
| H-08 | No HTTP timeout on the Feishu ingest path (the default transport per docs/feishu_setup_guide.md:75): feishu_provider.py:72, feishu_longpoll_client.py:72,118; a half-open socket freezes the poll thread with no error — interrupts silently die while the debate runs on | AID, REL | CONFIRMED | ~8 lines | fixed (`d1b63a9`) — `REQUEST_TIMEOUT=(5, 30)` on every ingest call; consecutive-failure counter logged |
| H-09 | The documented Feishu entrypoint `python examples/feishu_debate.py` (README.md:159) runs the legacy LLM-API stack: FeishuDebateAgent (feishu_debate.py:45,87-88) with `AI_PROVIDER=minimax` default (:49,:111), contradicting README.md:106 "no LLM API keys needed" and :218 "Debaters are Claude Code CLI sessions"; no provider mode exists in that script | FEAT | CONFIRMED | ~30-60 lines | fixed (`d1b63a9`) — script builds `FeishuProviderAgent`s via `create_feishu_provider_agent`; minimax path gone (source-asserted) |
| H-10 | Feishu send failures swallowed: feishu_agent.py:261 and feishu_provider_agent.py:177 print then `return response` — and send_message's retry catches only RequestException, so an HTTP-200-with-error-code is swallowed on attempt 1; transcript diverges from what the group saw | CQ | CONFIRMED | retry/raise + marker | fixed (`d1b63a9`) — retry backs off on API error codes; exhausted retries raise so the node records the failure |
| H-11 | Issue board stale: docs/issues/README.md:17-18 rows I-017 ("awaiting review") and I-002 ("needs gh auth") describe a push that happened 2026-09-26; no changelog records the merge | PM, ARCH | CONFIRMED | docs rows | fixed (`b32b373`) — I-017 closed with the push facts; board truth pass |
| H-12 | docs/HANDOFF.md:13 (State block dated 2026-09-04): "GitHub default `main` is still empty (two files)" — contradicts the pushed main; no later slice corrects it | PM | CONFIRMED | ~15 lines | fixed (`b32b373`) — State block rewritten 2026-10-04 |
| H-13 | LONGPOLL_STATUS.md:17,19 reference nonexistent root `examples/check_feishu_setup.py` + `test_feishu_api.py` (real files live in agents_debate/examples/); :43 shows doubled path that only accidentally resolves from a parent dir | PM, ARCH, USR | CONFIRMED | ~6 lines | fixed (`cd5941a`) — one example tree; every referenced path exists |
| H-14 | Citation/structured-content layer has zero tests: no test calls extract_resources_from_text or asserts the verified flag; all fakes return empty claims — the reproduced H-04 bug is invisible to the suite | TST | CONFIRMED | 2-3 test files | fixed (`d1b63a9` test_citations.py + `40d6bd9` test_citation_check.py, offline fixtures) |
| H-15 | ClaudeCodeProvider — the highest-blast-radius code (killpg, timeout, stream-json parse) — has zero behavioral tests; only a bare import in the CI wheel job; graph tests use fakes with provider=None | TST | CONFIRMED | fake-claude test file | fixed (`38fff29`) — tests/test_claude_code_provider.py drives a fake `claude` from PATH |
| H-16 | CHANGELOG.md:32 claims "Cross-debate memory recall is available via the API/CLI" — cli.py contains no memory code; recall is discarded at provider_agent.py:89 (critic-filed) | CRIT | NEW | 1 line correction | fixed (`cd5941a` struck the claim; `3eb19e1` made recall real end-to-end) |

## Medium (downgraded from High by skeptics)

| ID | Finding (file:line) | Reported by | Verdict | Downgrade reason | Status |
|---|---|---|---|---|---|
| M-A | Process-global MessageGateway: nodes re-bind the module global (orchestrator.py:89; moderator_node.py:42; feishu_provider_agent.py:140; webhook_server.py:262-284) — pause/stop for one debate would hit all debates in a process | ARCH | DOWNGRADED | Latent: no shipped entry point hosts two debates; GUI resets between runs and enforces one at a time | deferred — plan out-of-scope with that written reason; revisit when anything hosts two debates per process |
| M-B | Consensus score: LLM-authored float or Jaccard word-overlap (moderator_node.py:514), rendered "Consensus NN%" (gui/app.py:1304); heuristic fallback disclosed in architecture.md:72 and changelog | FEAT | DOWNGRADED | Labeling/overstatement issue, not missing feature; fallback disclosed | fixed (`a034234`) — a level prints only when round-vocabulary overlap was measurable; GUI shows n/a otherwise |
| M-C | Memory recall computed then discarded (agent_node.py:263 → provider_agent.py:89); record_citation/close_investigation unwired; recall scoped to current investigation. Critic dissents (wiring is severed, CHANGELOG claims it works — see H-16) | FEAT | DOWNGRADED | Write path works; recall gap is v0.2-disclosed in README:231 | fixed (`3eb19e1`) — cross-investigation recall into a delimited MEMORY CONTEXT block; citations recorded; investigation closed; two-debate test |
| M-D | docker-compose.yml:34-35 forwards singular FEISHU_APP_ID/SECRET the code never reads; MINIMAX_*/MODERATOR_LLM_*/WEBHOOK_*/DEBATE_CONTROL_TOKEN not forwarded; GUI never load_dotenvs so bots are invisible in-container regardless | FS | DOWNGRADED | Tracked in open issue I-015 on a README-disclaimed Docker path | deferred (I-015) |
| M-E | 258 print() calls, zero `import logging` in the package (feishu_longpoll_client.py 46, commands.py 44, cli.py 23, webhook_server.py 22); gui/app.py clean | CQ | DOWNGRADED | Output still reaches stdout/journald; prior review rated the same finding Low | partial — longpoll/commands/cli converted and PII gated behind `DEBATE_DEBUG=1` (`85bc0fc`); webhook_server.py keeps its 22 prints, no logging → remainder deferred (I-027) |
| M-F | Five files over the 500-line convention (gui/app.py 1523, state.py 582, feishu_longpoll_client.py 581, moderator_node.py 569, memory.py 510) while I-014 tracks two | CQ | DOWNGRADED | Docs convention, no runtime impact; prior review rated Medium; deferral reasoned | deferred (I-014, updated by `cd5941a` to name all five) |
| M-G | No reaper on host death: start_new_session detaches the CLI tree; no signal/atexit handler in gui/app.py or cli.py; worker is a daemon thread | REL | DOWNGRADED | Deliberate paths all reap via provider.stop(); orphans die on EPIPE; Docker PID namespace dies with container | fixed (`38fff29`) — SIGINT/SIGTERM/atexit reapers in cli.py and the GUI stop provider trees and clean scratch dirs |

## Medium (as filed)

| ID | Finding (file:line) | Reported by | Status |
|---|---|---|---|
| M-01 | docs/architecture.md:51 and diagram :23-27 draw a termination node and agent→agent chaining that do not exist; TerminationNode (nodes/termination_node.py:14) is dead but exported | ARCH, FEAT, CQ | fixed (`a1c203e`) — node deleted everywhere; topology section redrawn to the Command-routed graph |
| M-02 | Legacy stacks still exported and example-referenced: orchestrator.py:11 imports DebateAgent; DebateConfig carries ai_provider/model/api_key with a stale `anthropic/claude-3-5-sonnet:beta` default (config.py:148-152) | ARCH, CQ | deferred (I-026) — the fields and the DebateAgent branch have live readers (flow-control fallback + examples); stale default still at config.py:149 |
| M-03 | DebateState has no reducers (six hand-rolled `state["messages"] + [...]` in agent_node.py); dead fields human_interrupt_requested/message (state.py:160-161) | ARCH | fixed (`a1c203e`) — `append_messages` helper for all agent_node sites; dead interrupt fields dropped (gateway owns interrupts) |
| M-04 | Dual changelogs: root CHANGELOG.md vs docs/changelogs/ with no tag reconciling them | ARCH | fixed (`cd5941a`) — root CHANGELOG cross-references docs/changelogs/ (release history vs dated entries) |
| M-05 | GUI not in the wheel and relies on a sys.path hack (gui/app.py:21); "pip install, one command" cannot launch the UI | ARCH | fixed by decision (`cd5941a`) — README Deployment records: wheel ships engine + server, GUI runs from a checkout |
| M-06 | Debater sandbox omits Read/WebFetch/WebSearch/Skill (claude_code_provider.py:26): injected text can read host files and exfiltrate via WebFetch; no untrusted-data delimiters around gateway-injected text (provider_agent.py:142) | AID, SEC | fixed (`38fff29`) — Read/WebFetch/Skill denied by default + BEGIN/END EXTERNAL INPUT delimiters (mention path got them in `d1b63a9`) |
| M-07 | Prompt References block (provider_agent.py:167-173) vs parser that scrapes only DOI/arXiv/PMID/NCT (state.py:368-426); titles become "Paper with DOI"; feishu_provider_agent.py:209 unclosed-bold typo | AID | fixed (`d1b63a9`) — prompt asks for the inline identifiers the parser reads; typo gone |
| M-08 | call_agent_streaming uses bare subprocess.run (claude_code_provider.py:305): unkillable by stop(), orphans grandchildren on timeout; zero callers | AID, REL, CQ | fixed (`38fff29`) — one shared Popen spawn path for call and streaming; stop() kills the group |
| M-09 | FeishuProviderAgent lacks the ghost-mode raise (feishu_provider_agent.py:126-127 returns "(failed to speak)" pseudo-utterance); mention-precheck copy-pasted and drifted vs feishu_agent.py:227; both hardcode ["Bot_1","Bot_2","Bot_3"] (:158/:246) | AID, CQ | partial — ghost-mode raise + shared `precheck_speech` (`85bc0fc`); the Bot_1..3 roster hardcode remains (feishu_provider_agent.py:177) → deferred (I-027) |
| M-10 | Ingest errors swallowed into stdout prints with PII: raw group content, sender ids, tracebacks (feishu_longpoll_client.py:206-233, 381-382; webhook_server.py:146-257; message_gateway.py:54-56) | AID, SEC | fixed (`85bc0fc`) — logging with raw-payload dumps gated behind `DEBATE_DEBUG=1` |
| M-11 | Dedup trim on unordered set evicts arbitrary ids (feishu_longpoll_client.py:193-194): busy groups re-process messages → duplicate interrupts | AID, REL | fixed (`38fff29`) — ordered seen-handling (tests/test_longpoll_dedup.py) |
| M-12 | Dockerfile HEALTHCHECK uses curl absent from the slim base (Dockerfile:56-57): container permanently unhealthy | FS | fixed (`c720cab`) — python urllib one-liner healthcheck |
| M-13 | outputs/ resolved CWD-relative by both writer and reader (export.py:109; gui/app.py:1206): archives invisible when launched from another directory | FS, FEAT, CRIT | fixed (`6e1504a`) — package-root anchored with `AGENTS_DEBATE_OUTPUTS_DIR` override; writer and reader agree |
| M-14 | Stop's SIGKILL can surface as "Debate error" banner (gui/app.py:946-957 worker except) contradicting the stopping hint (:271); should synthesize finished-on-stop | FS | fixed (`6e1504a`) — worker except checks `check_stop()`; stop synthesizes finished-on-stop |
| M-15 | cache_resource runtime store attaches any new browser session to the running debate (gui/app.py:394-412): cross-user control on a shared host, no auth | FS | fixed (`6e1504a`) — owner-session guard; a second browser spectates |
| M-16 | CHANGELOG.md:22 lists "Docker deployment" under 0.1.0 Added while README.md:179-186 says not supported | PM | fixed (`cd5941a`) — dated strikethrough correction |
| M-17 | CONTRIBUTING.md:27 "Before you push" with no branch/PR model; dead conda env name (vs HANDOFF) | PM | partial — floor line fixed (`c720cab`); "Before you push" still has no branch/PR model and the conda name drifts (CONTRIBUTING `agents_debate` vs environment.yml `agents-debate`) → deferred (I-027) |
| M-18 | docs/plans/README.md:26 next-action still lists merge-then-push steps that are complete | PM | fixed (`cc7974e`) — the 2026-09-04 plan row reads closed with the facts |
| M-19 | quick_start.py hardcodes `AI_PROVIDER = MINIMAX` + MINIMAX_API_KEY (examples/quick_start.py:59,82): judge silently degrades to template conclusion with no MODERATOR_LLM_* honor | USR | fixed (`a034234`) — quick_start honors `MODERATOR_LLM_*`; runs without a MINIMAX key |
| M-20 | Private gateway hostname shipped as MINIMAX_BASE_URL default in .env.example:17 AND as code default in utils/llm.py:212 (value redacted; location only) | USR, SEC | fixed (`cd5941a`) — purged from tree and the historical review record; MiniMax now requires an explicit base URL |
| M-21 | UI defaults to Chinese for an English-first README (gui/app.py:373); selector buried in sidebar | USR | fixed (`a034234`) — default derives from browser locale; availability of the choice shown once |
| M-22 | `claude --version` verifies existence not login (README.md:117 vs prereq :106); no expectation-setting on debate duration ("3 minutes" is the video) | USR | fixed (`a034234`, `dc6bcd9`) — GUI checks `is_available()` once per render with a timing estimate; README states 1–5 min/speech, 15–60 min/debate |
| M-23 | Default conclusion is a static template (judge_node.py:104): all 56 archives end in it when no flow LLM is configured | FEAT | fixed (`a034234`) — `build_fallback_conclusion` derives it from state, labeled heuristic summary |
| M-24 | record_citation and close_investigation exist, tested, and have zero production callers (utils/memory.py:296,207; speech persists only first 500 chars, agent_node.py:401) | FEAT | fixed (`3eb19e1`) — both wired on the provider path |
| M-25 | Structured argumentation contract is prompt-only; StructuredDebateAgent (structured_agent.py:13) never on the product path; no compliance validator | FEAT | fixed (`a034234`, `dc6bcd9`) — `validate_agent_result` + `speech_tag_compliance` with GUI badge |
| M-26 | provider_type="codex" passes setup and fails N speeches later as "(failed to speak: not implemented)" (codex_provider.py:39; orchestrator.py:74) | FEAT | fixed (`a034234`) — setup() fails fast with a fix hint |
| M-27 | pydantic v1-style `class Config:` on a >=2.11 pin (core/persona.py:51; core/config.py:193) | CQ | fixed (`85bc0fc`) — `model_config = ConfigDict(...)` |
| M-28 | Two example trees; 15+ live-API scripts named test_*.py in root examples/ (pytest-safe only via testpaths, pyproject.toml:68) | CQ | fixed (`cd5941a`) — one tree; probes renamed demo_*/check_* with a regenerated index |
| M-29 | Secret scanner has no hostname/URL allowlist rule (scripts/scan_secrets.py:35) — exactly why M-20 survived CI | SEC | fixed (`cd5941a`) — endpoint-host allowlist rule with self-test fixtures |
| M-30 | No failure circuit-breaker: a dead CLI burns its full 300s timeout once per speech slot and the moderator counts placeholders as spoken (agent_node.py:422-433; moderator_node.py:315-322); nothing ever sets is_active on failure | REL | fixed (`38fff29`) — 3 consecutive failures deactivate the agent; all-inactive ends the debate |
| M-31 | /api/control/stop sets a flag on the module-global gateway — decorative unless the webhook server shares the debate process (webhook_server.py:279-284); even co-hosted, stop latency bounded by provider timeout | REL | documented (`dc6bcd9`) — routes and docs/api.md state the co-hosting scope; the module-global refactor stays deferred with M-A |
| M-32 | GraphRecursionError abort exports nothing: export runs only on the success path (orchestrator.py:384-390 vs except :400-406); crowd-driven abort loses the whole transcript | REL | fixed (`38fff29`, tagged `aborted` by `dc6bcd9`) — checkpointer snapshot exported on the crash path |
| M-33 | CI lint excludes tests/ entirely; no GUI tests (ci.yml:31-34) | TST | fixed (`85bc0fc` lint scope, `6e1504a` tests/test_gui_hardening.py) |
| M-34 | mypy configured + in dev extras, never installed or run anywhere | TST | deferred (I-025) — cleanup first (120 errors), else the job keeps main red |
| M-35 | orchestrator.setup() covered only by the credential-gated skipped test (tests/test_basic.py:104-124) | TST | fixed (`a034234`) — codex fail-fast and polish paths exercise setup() without credentials |
| M-36 | "One env var to enable memory" is false for the README's audience: requires the private agents_memory package, silently no-ops otherwise (README.md:94,174 vs memory.py:115-124) (critic-filed) | CRIT | fixed (`cd5941a`) — README states the prerequisite; MemoryClient warns loudly when the DSN is set without the package |
| M-37 | docs/api.md:60 documents `python examples/quick_start.py "Topic here"` — no argv support exists (quick_start.py:97) (critic-filed) | CRIT | fixed (`cd5941a`) — claim dropped |
| M-38 | @mention reply path drops resources: agent_node.py:95 unpacks `_resources`, :109 never passes them (normal path does at :391) (critic-filed) | CRIT | fixed (`d1b63a9`) |

## Low

| ID | Finding (file:line) | Reported by | Status |
|---|---|---|---|
| L-01 | create_initial_state scrambles configured order: `insert(0, ...)` per supporter (state.py:191) — reproduced: X,Y,Z,W configured → Y,W,X,Z | ARCH | fixed (`a1c203e`) — stable partition supporters→neutrals→opposers, declared order kept (test_supporter_order.py) |
| L-02 | control_resume parses body with no guard (webhook_server.py:267-269): non-JSON POST → 500 | FS | fixed (`38fff29`) — guard + capped replay |
| L-03 | Dockerfile stale "streamlit not in requirements" comment (:32-33) + base tag below both candidate floors (:10) | FS | fixed (`c720cab`) — base 3.13-slim; stale comment gone with the extras-based install |
| L-04 | Classifier advertises 3.11 while requires-python rejects it (pyproject.toml:21); name agents-debate vs import agents_debate | PM | fixed (`c720cab`) — classifiers say 3.13 (name/import split is intentional packaging) |
| L-05 | README quick start never mentions .env; installation.md:24 inserts `cp .env.example .env` as a step — two step-counts for one path | USR | residue — README's Feishu quick start names `.env` (:161, predates the review); installation.md keeps the cp step → deferred (I-027) as cosmetic drift |
| L-06 | parse_structured_response slices first-to-last fence (prompts/structured.py:219): prose fences break the parse silently | AID | deferred (I-027) — the fence slicing is unchanged at closure (M4's header listed it; verification says otherwise) |
| L-07 | Silent except-pass blocks (utils/memory.py:377,439; gui/app.py:577,604,1085) | CQ | deferred (I-027) — bare `except Exception: pass` blocks remain (memory.py:394,407 at closure) |
| L-08 | Mixed-language defaults/strings/comments (core/config.py:75; core/persona.py:28; agent_node.py:72,105; feishu_longpoll_client.py:59,102) | CQ | deferred (I-027) — Chinese defaults remain at the cited spots (persona.py:28, config.py:75) |
| L-09 | No dependency vulnerability scan in CI; no Dependabot (ci.yml:22) | SEC | fixed (`cd5941a`) — non-blocking pip-audit job; Dependabot not added |
| L-10 | Scratch mkdtemp dirs never reclaimed (claude_code_provider.py:69) | SEC, REL | fixed (`38fff29`) — cleanup() rmtrees; reapers call it |
| L-11 | Ghost-mode race: raise keys off gateway flags at kill-instant; flags can be consumed first (provider_agent.py:116-118) | REL | deferred (I-027) — the raise still keys off gateway flags (provider_agent.py:134-135 at closure) |
| L-12 | Export only at finish: a restart mid-debate loses the runtime store + MemorySaver checkpoint (gui/app.py:597-605) — bounded by I-016 scope | REL | deferred (I-016) — now bounded by the abort-path export (`38fff29`) |
| L-13 | LLM SDK default timeouts (600s × 2 retries) with no explicit policy (utils/llm.py:46,105,159,218) | REL | fixed (`d1b63a9`) — `timeout=30, max_retries=1` on the flow clients |
| L-14 | Webhook event delivery untested: tests post an empty event, assert only status codes (test_webhook_auth.py:19) | TST | fixed (`d1b63a9`) — realistic `im.message.receive_v1` fixture lands in the gateway |
| L-15 | 14 live-API test_*.py scripts in examples/ | TST | fixed (`cd5941a`) — renamed demo_*/check_* |
| L-16 | "Research reports enabled" printed on the provider path where enable_research changes nothing (orchestrator.py:230) | FEAT | fixed (`dc6bcd9`) — gated to the legacy path |
| L-17 | README_zh.md:12 dead anchor; `## 🎁 What you get` section header missing (critic-filed) | CRIT | fixed (`cd5941a`) — header added |
| L-18 | ENVIRONMENT.md:28-29 committed personal note about local venv resolving langgraph 1.2.9 vs pinned 0.3.21 (critic-filed) | CRIT | fixed (`cd5941a`) — replaced with the pyproject-extras story |
| L-19 | examples/HOW_TO_DEBATE.md:15,:29 teaches legacy persona path + dead conda env (critic-filed) | CRIT | fixed (`cd5941a`) — rewritten around provider agents |

## Unverifiable from the tree

| Item | Note | Status |
|---|---|---|
| I-001 secret rotation | The Firecrawl key and two Feishu app secrets remain in git history (commits `ebc893e`, `1c67537`); rotation happens at the providers and cannot be confirmed from the repo. Owner: Frank. | open (I-001) — Frank confirms at the providers (M0.3) |

## Rejected during verification

None. All 25 High/Critical findings sent to skeptics came back CONFIRMED (18) or DOWNGRADED-with-reason (7); zero were refuted.

## Dropped at intake

Zero findings were dropped for missing quotes or missing fix/direction; every reviewer returned the full schema.

## Closure summary (2026-10-05, M6)

Of 82 rows: 65 fixed with a cited commit, 10 deferred to open issues
(C-01→I-002, M-D→I-015, M-F→I-014, M-02→I-026, M-34→I-025, L-12→I-016,
L-06/L-07/L-08/L-11→I-027), 4 partially fixed with the remainder in I-027
(M-E, M-09, M-17, L-05), 1 deferred by plan decision (M-A), 1 documented-only
(M-31, refactor folded into M-A), 1 open on a Frank decision (C-02). The
deferral reasons live in [docs/issues/README.md](../../issues/README.md); the
M0 release operations (C-01 tag/release, C-02 visibility, I-001 rotations)
stay Frank-owned.
