# 20 · Feature Implementation

**Lens:** advertised features vs shipped code
**Score:** **4.6 / 10**
> Reviewer's original score was **46 / 100**; normalised to **4.6 / 10** for the cross-role table.
**Bottom line:** The GUI ProviderAgent path is a real debate product; clone-from-main, Docker, pip wheel, pause, CLI defaults, and several advertised knobs (consensus thresholds, structured output, research reports) do not match the README.

Findings below were written by the feature implementation reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

`agents_debate` on `final-version` is a working LangGraph debate engine with a Streamlit UI that really does drive Claude Code CLI sessions. The README, however, sells a clone-and-run product (GUI, CLI, Feishu, Docker, consensus stop, structured speeches, research reports) whose defaults, packaging, and several advertised knobs do not match that story. Score: **46 / 100**.

### Advertised-feature status

| Advertised feature | Status | Implementing function | Gap |
|---|---|---|---|
| Multi-agent staged debate | IMPLEMENTED | `ModeratorNode.__call__` / `_advance_stage` (`agents_debate/nodes/moderator_node.py:131`, `:330`) | Stage ladder includes `ADDITIONAL`. `TerminationNode` is never `add_node`'d. |
| ProviderAgent | PARTIAL | `DebateOrchestrator.setup` (`orchestrator.py:226`), `start_debate` (`gui/app.py:476`) | GUI sets `use_provider_agent=True`. Constructor default is `False`. `quick_debate()` and CLI use `DebateAgent`. `CodexProvider.call_agent` is a stub. |
| Streamlit GUI | IMPLEMENTED | `main` / `page_configure` / `page_live` / `page_result` / `page_feishu` (`gui/app.py:1473`) | Bilingual five-page app exists. File is 1524 lines. Pause is cosmetic. |
| HITL interrupt / @mention | IMPLEMENTED | `MessageGateway.request_interrupt` (`message_gateway.py:37`), `create_agent_node` ghost mode (`agent_node.py:198`), `render_intervention_panel` (`gui/app.py:1148`) | Process-group kill + queue + moderator priority jump are real. |
| Pause / resume / stop | PARTIAL | `request_stop` + `ClaudeCodeProvider.stop` work; `request_pause` (`message_gateway.py:151`) does not clear `pause_event` | Pause never blocks `wait_if_paused`. |
| Feishu 2-4 bots | IMPLEMENTED | `MultiFeishuBotManager.from_env` (`feishu_provider.py:422`, `range(1, 5)`), webhook + `FeishuLongPollClient` | Compose passes `FEISHU_APP_ID` not `FEISHU_APP_ID_1`. Webhook auth is skippable. |
| agents_memory | IMPLEMENTED | `create_memory_client` (`utils/memory.py:478`), `MemoryClient` | Optional; `AGENTS_MEMORY_DSN` is the switch. GUI recall is still a v0.2 item (CHANGELOG). |
| Research reports | PARTIAL | `DebateAgent._conduct_research` (`debate_agent.py:156`); GUI `disallowed_tools` (`gui/app.py:840`) | Not a `DebateConfig` field. ProviderAgent path does not build `ResearchReport`. DebateAgent "research" is another LLM prompt. |
| Structured output | PARTIAL | `StructuredDebateAgent.generate_response` (`agents/structured_agent.py:61`) | Examples only. Orchestrator and GUI never construct it. |
| JSON export | IMPLEMENTED | `DebateExporter.export_to_json` (`utils/export.py:93`); `run_debate` (`orchestrator.py:357`); Results page (`gui/app.py:1194`, `:1317`) | Archive export calls `export_to_json(result.get("state", {}))` which archived JSON does not contain. |
| Docker | PARTIAL | `Dockerfile` + `docker-compose.yml` | No Claude CLI in the image; HEALTHCHECK uses missing `curl`; mounts nonexistent `config/`. |
| Bilingual UI | IMPLEMENTED | `LANGUAGES` + `language_selector` (`gui/app.py:85`, `:1494`) | EN/中文 strings cover Home/Configure/Live/Result/Feishu. |
| Consensus score | PARTIAL | `JudgeNode.__call__` prints `consensus_level` (`judge_node.py:84`); Results metric (`gui/app.py:1298`) | `consensus_threshold` / `convergence_threshold` / `idle_rounds` are never read. Heuristic returns 0.3 / 0.5. |
| Flow-control LLM | IMPLEMENTED | `FlowControlConfig` (`config.py:101`); `DebateOrchestrator.setup` (`orchestrator.py:131`); `ModeratorNode._llm_termination_check` (`moderator_node.py:388`) | Optional; missing key falls back to heuristics. CLI still demands OpenRouter for the legacy path. |

### Score table

| Area | Score | Why |
|---|---|---|
| Documented clone / install | 20 | `origin/main` is LICENSE + .gitignore; wheel omits subpackages |
| GUI ProviderAgent debate | 78 | Real staged graph, HITL kill, export, bilingual shell |
| Pause / Docker / CLI defaults | 30 | Pause no-ops; Docker cannot debate; CLI wants API keys |
| Advertised extras (structured, thresholds, research reports) | 35 | Code exists off the product path or is unused config |
| Tests as proof | 40 | Hermetic tests skip orchestrator; `test_*.py` scripts lie |

### Findings (worst first)

1. **[Critical]** README clone targets GitHub default `main`, which has no product (`README.md:112`; `origin/main` = `.gitignore`, `LICENSE`).
2. **[High]** Docker one-command path has no `claude` CLI, a `curl` HEALTHCHECK on `python:3.11-slim`, a `./config` mount that does not exist, and `FEISHU_APP_ID` vs `FEISHU_APP_ID_1` (`Dockerfile:1,47`; `docker-compose.yml:15,31`).
3. **[High]** Pause never clears `pause_event`, so `wait_if_paused` does not block (`message_gateway.py:151`; `gui/app.py:923`).
4. **[High]** Webhook verifies token only when present; `/api/control/*` has no auth and binds `0.0.0.0` (`webhook_server.py:86,214,249`).
5. **[High]** `LICENSE` is MPL-2.0; README/pyproject say MIT and still name `xiaozhou` (`LICENSE:1`; `pyproject.toml:12,14,50`).
6. **[High]** `packages = ["agents_debate"]` drops `agents/`, `core/`, `nodes/`, … from a non-editable wheel (`pyproject.toml:54`).
7. **[High]** Default orchestrator and CLI are DebateAgent + OpenRouter keys, contradicting README/CLAUDE.md (`orchestrator.py:49,446`; `cli.py:45,153`).
8. **[Medium]** **[Correction]** The `skipif` string at `test_basic.py:104` is a valid pytest expression, not an always-skip; the verifier ran it with the key set and it passed. What stands: `tests/test_orchestrator_provider.py` and `tests/test_provider_agent.py` are live scripts that return silently without the CLI, and `tests/test_human.py` has no test functions.
9. **[Medium]** `TerminationNode` exported but unused; consensus thresholds never consulted (`termination_node.py:14`; `config.py:38`; `moderator_node.py:458`).
10. **[Medium]** `enable_research` is not a config field; structured output never joins the graph (`orchestrator.py:203`; `structured_agent.py:13`).
11. **[Medium]** Hardcoded `thread_id = "debate_session_1"` plus in-process `MemorySaver` (`orchestrator.py:73,349`; `gui/app.py:504`).
12. **[Medium]** 1524-line GUI, leftover PersonaAgent "recommended" docs, `HOW_TO_DEBATE.md` / `config/` 404s, Claude `permission_mode="auto"` with Bash/Write/Edit (`gui/app.py` 1524 lines; `docs/architecture/overview.md:15`; `claude_code_provider.py:29,232`).

### What is actually solid

The Live path is not vapor: `start_debate` builds `DebateOrchestrator(use_provider_agent=True)`, `_build_workflow` compiles moderator + judge + `agent_{name}` nodes, and `Command(goto=...)` routing implements speaker rotation and @mention jumps. Interrupts call `provider.stop()` (`os.killpg`) and `agent_node` drops the in-flight speech. `DebateExporter` and `outputs/debate_*.json` are produced from `run_debate()`. Memory is a real optional `MemoryRepo` wrapper. Feishu `from_env` really loads up to four bots.

### Recommendations

1. Put the product on default `main` (or document `-b final-version`) so the clone in README works.
2. Fix pause with `pause_event.clear()`; keep stop+killpg.
3. One packaging/deploy patch: `find_packages`, license alignment, Docker CLI/HEALTHCHECK/compose env, delete the `config/` mount.
4. Default the library and CLI to ProviderAgent; make OpenRouter an explicit legacy mode.
5. Delete or wire dead surface: `TerminationNode`, unused thresholds, `StructuredDebateAgent`, `enable_research`, PersonaAgent-as-recommended. Split `gui/app.py`.

Do not add a second agent stack, a Codex implementation, or CI until clone + pause + Docker + wheel match the README. Those four are the difference between a demo on `final-version` and the product the badge row claims.
