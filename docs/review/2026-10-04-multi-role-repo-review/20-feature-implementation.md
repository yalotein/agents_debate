# 20 · Feature Implementation

**Score: 6.5** (September: 4.6) · Findings FEAT-01…FEAT-12 · Skeptic verdicts: FEAT-02 (with AID-01) CONFIRMED High; FEAT-04 CONFIRMED High; FEAT-01 DOWNGRADED to Medium (write path works, recall gap is v0.2-disclosed — the critic dissents, see 30); FEAT-03 DOWNGRADED to Medium (labeling issue, fallback disclosed in architecture.md/changelog); FEAT-10 merged with FS-04; FEAT-11 merged into the dead-code register row; FEAT-12 merged with SEC-01 (confirmed High).

The September review graded 7/14 features IMPLEMENTED and scored 4.6. The harden plan closed the operational holes: pause now blocks, webhook auth is no longer skippable, the control API is disabled without a token, every debate gets its own checkpoint thread and a sized recursion limit, ProviderAgent is the default everywhere including `quick_debate`, debaters run in a scratch cwd with Bash/Write/Edit/Task denied, and Docker is honestly marked "not supported yet" (README.md:179-186). The suite is green, 62 passed / 1 skipped. What remains hollow is not plumbing — it is the four claims that differentiate this product from AutoGen-class frameworks.

## Feature grade table

| Advertised feature (README ref) | Grade | Implementing symbol | Gap |
|---|---|---|---|
| Opinion arena, staged debate (36, 78-81) | IMPLEMENTED | `ModeratorNode.__call__`, `stage_for_round` (moderator_node.py:132,351) | Fixed stage-per-round and round completion; 15/15 speeches in a 3x5 run |
| HITL interrupts + ghost mode (63, 84-85) | IMPLEMENTED | `render_intervention_panel`, `ClaudeCodeProvider.stop`, ghost paths (gui/app.py:1107-1192; claude_code_provider.py:73-88; agent_node.py:312-370) | killpg + pre/post-generation discard + priority routing all real |
| Pause / resume / stop (86) | IMPLEMENTED | `request_pause`/`wait_if_paused`/`request_stop` (message_gateway.py:150-253; agent_node.py:146-175) | Was cosmetic in September; now blocks between speeches |
| Flow-control LLM, early stop (65, 81) | IMPLEMENTED | `DebateOrchestrator.setup` + `_llm_termination_check` + `_heuristic_termination_check` (orchestrator.py:161-203; moderator_node.py:418-569) | Heuristic reads convergence_threshold/idle_rounds; env + GUI config both feed it |
| Bilingual UI (67, 89) | IMPLEMENTED | `LANGUAGES`, 5 pages (gui/app.py:85-322,1474-1519) | Full EN/中文 coverage, 106/106 key parity (critic-verified); defaults to Chinese |
| Auto-archive JSON browsable in UI (95) | IMPLEMENTED | `DebateExporter.export_to_json`, `page_result` (export.py:93-190; gui/app.py:1202-1330) | CWD-relative `outputs/` splits history if launched elsewhere (FS-04) |
| Three interfaces (88-91) | IMPLEMENTED (Feishu PARTIAL) | `cli.py`, GUI, `examples/feishu_debate.py` | CLI+GUI on ProviderAgent; documented Feishu script on legacy LLM-API stack (FEAT-04) |
| Feishu 2-4 bots, @mention, webhook/long-poll (39, 90) | PARTIAL | `MultiFeishuBotManager.from_env` range(1,5) (feishu_provider.py:441); `FeishuWebhookEvent` (webhook_server.py:116); `FeishuLongPollClient` (feishu_longpoll_client.py:21) | Entry script uses `AI_PROVIDER=minimax` LLM keys, contradicting README.md:106; webhook mode hardcodes 0.0.0.0; @mention replies generated blind (AID-02) |
| Source-traceable research + citation verification (37, 61, 218) | PARTIAL | `extract_resources_from_text` (state.py:368); prompt rules (provider_agent.py:150-180) | `verified` = regex format only (state.py:76); no code fetches any link; 0 citations across all 56 archives (reproduced) |
| Structured argumentation contract (62) | PARTIAL | `_build_instruction` "REQUIRED ANSWER STRUCTURE" (provider_agent.py:150-158) | Prompt-only; parser (`StructuredDebateAgent`) never on the product path; no compliance check |
| Judged conclusion + consensus score (36, 64) | PARTIAL | `JudgeNode.__call__` (judge_node.py:55-125) | Default run ends with the template text (judge_node.py:104; 56/56 archives); consensus is LLM-authored or Jaccard overlap, shown as "NN%" |
| Memory persistence + evidence chains (40, 94, 174) | PARTIAL | `MemoryClient.start_investigation`/`record_finding` (utils/memory.py:131,158) | Persists truncated raw speech only (agent_node.py:401); `record_citation`/`close_investigation` never called; enablement needs the private agents_memory package, not "one env var" (CRIT-02) |
| Cross-debate memory recall (231, v0.2) | DEAD (roadmap-honest) | `get_debate_memory_summary` computed then discarded (agent_node.py:263 vs provider_agent.py:89) | Write-only today; no GUI surface; CHANGELOG:32 wrongly claims it works "via the API/CLI" (CRIT-01) |
| Codex provider (231, v0.2) | DOCS-ONLY | `CodexProvider.call_agent` stub (codex_provider.py:32-40) | Returns "not yet implemented"; setup does not fail fast |
| Self-hosted / Docker one-command (98, 179-186, 232) | IMPLEMENTED (pip) / DOCS-ONLY (Docker) | Dockerfile + compose kept for GUI shell | Honestly disclosed; tracked as docs/issues I-015 |

Nine IMPLEMENTED, four PARTIAL, one DEAD plus one DOCS-ONLY stub — up from 7/6/1 in September, and every remaining PARTIAL is a differentiator claim rather than plumbing.

## Worst gaps, in one line each

FEAT-02/AID-01 (High, reproduced): "citations are verified before they're spoken" is a prompt and a regex; fake arXiv/DOI ids come back `verified=True`; 56/56 real archives contain zero citations. FEAT-03 (Medium after verdict): the "consensus score" is either an LLM-invented float or `len(current & previous) / len(current | previous)` (moderator_node.py:514) — repetition, not agreement — rendered as "Consensus 75%"; the code's own docstring concedes it ("A high value means the room is repeating itself"). FEAT-04 (High, reproduced): the advertised Feishu command runs MiniMax-keyed `FeishuDebateAgent`s (examples/feishu_debate.py:47,111), not Claude Code sessions, so that interface ships none of the citation/structured promises. FEAT-05/06 (Medium): the default conclusion is a static template, and "evidence chains" are never persisted even though the recording methods exist and are tested. FEAT-07/08 (Medium): the argumentation contract has no validator, and `provider_type="codex"` fails N speeches late.

The pattern across all of these: the code to make them true is 60-80% present (MemoryClient recall, record_citation, StructuredDebateAgent, FeishuProviderAgent, the Resources schema) but sits one wiring step off the product path. That is unusually good news for a fix plan — none of the top gaps need new subsystems.

## Stop advertising until fixed

- "citation verification" / "citations are verified before they're spoken" (README.md:61, 218) — say "citations requested, format-checked" until a fetch-based check lands.
- "conclusions carry a consensus score" rendered as a percentage (README.md:36; gui/app.py:1304) — relabel to vocabulary-overlap heuristic or implement a stance-aware score.
- "every debate persists as structured findings + evidence chains" (README.md:40, 174) — today it persists truncated claims only; and "one env var to enable" memory needs the private sibling package (CRIT-02).
- The implication that Feishu debates run Claude Code sessions with "no LLM API keys needed" (README.md:106, 218 vs examples/feishu_debate.py:47) — either migrate the script or mark the Feishu path legacy-API.

## Three key features most worth building next

1. **Cross-debate memory recall** (the v0.2 headline): thread `memory_context` into the ProviderAgent instruction, recall via `get_relevant_claims`/search_index across investigations, surface in the GUI, and state the agents_memory install prerequisite honestly. Everything else in the memory story builds on this.
2. **Code-verified citations**: bounded link/DOI checks over extracted Resources after each speech, verification status in the Sources expander and in exports. This is the claim most likely to be falsified by a skeptical user pasting a hallucinated DOI.
3. **A conclusion worth reading by default**: data-derived summary when no flow LLM is configured, plus a stance-aware (or honestly labeled) agreement metric — "topic in, conclusion out" is the product's one-line pitch and currently ends in boilerplate.

## What this role would do first

Wire memory recall end to end: append `memory_context` as a prompt block in `ProviderAgent._build_instruction`, broaden `get_debate_memory_summary` to cross-investigation search, call `record_citation` for each extracted resource and `close_investigation(conclusion)` after the judge, and add one GUI expander listing recalled prior findings. It is the smallest diff that converts the largest advertised gap into a shippable v0.2 feature, and it is verifiable with a two-debate integration test: debate two's agents must quote findings recorded by debate one.
