# 11 · AI Software Developer

**Lens:** agent backends, provider CLI, prompts, HITL interrupt, citations, memory, flow-control LLM
**Score:** **4.5 / 10**
**Bottom line:** The Claude Code CLI backend is built sensibly (argv list, stdin instruction, process-group kill), but the HITL layer and the product claims do not match the code: pause never pauses, an interrupted speech is recorded as "(Speech failed...)" instead of being ghost-discarded, "citation verification" is a regex format check plus prompt text, the Feishu control API is unauthenticated on 0.0.0.0 and injects text into Bash-capable agents, and the Docker image ships without the only agent backend the GUI accepts. Ship-blocking until the two Criticals and the pause/ghost/packaging Highs are fixed.

Findings below were written by the ai software developer reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

Reviewed on branch `final-version` by reading the real files. Note up front: `origin/main` contains only `LICENSE` and `.gitignore`; the product exists only on `final-version`, so a default clone is empty.

### Score

| Dimension | Score (0-10) | Why |
|---|---|---|
| Provider CLI (subprocess, kill) | 7 | argv list + stdin instruction + `start_new_session` + `killpg` are correct (`claude_code_provider.py:97-143`); exit code, stderr, and `is_error` are ignored (F10). |
| LLM trust boundary / tools | 3 | `permission_mode="auto"`, Bash/Write/Edit advertised, no allowlist by default, cwd is the server cwd, and untrusted chat text enters the prompt (F6, F1). |
| HITL: pause / stop / interrupt / ghost | 3 | Pause never blocks (F4); killed speeches are recorded as `(Speech failed...)` rather than ghost-discarded (F3). Stop itself works. |
| Research / citations | 3 | Regex format checks only; arXiv/PMID/NCT hardcoded `verified=True`; README claims verification (F5). |
| Memory integration | 5 | Graceful degradation is real; Scope import fallback is broken and stance mapping is never applied (F9). |
| Flow-control LLM (moderator/judge) | 5 | Optional with heuristic fallback (good); round advance miscounts interrupts and the termination prompt keys mismatch the schema (F8, F11). |
| Packaging / deploy of the backend | 2 | Wheel omits every subpackage (F7); Docker image has no Claude CLI so the GUI cannot start (F2). |
| **Overall** | **4.5** | Two Criticals, five Highs. |

### Strengths (verified)

- Injection-safe subprocess: the CLI is launched from an argv list with the instruction on stdin (`agents_debate/providers/claude_code_provider.py:97-104, 132-143`). No `shell=True` anywhere.
- Process-group kill is implemented properly: `start_new_session=True` (line 139) and `os.killpg(os.getpgid(proc.pid), signal.SIGKILL)` (line 62), with a `proc.kill()` fallback.
- agents_memory is a soft dependency with a fail-fast reachability probe (`agents_debate/utils/memory.py:94-104`).
- Flow-control LLM is genuinely optional; moderator and judge both handle `llm_client is None` (`orchestrator.py:180-187`, `moderator_node.py:377-378`, `judge_node.py:75-76`).
- The ProviderAgent prompt is concrete: fixed answer structure, per-reason round tags, and explicit no-fabrication rules (`provider_agent.py:146-176`).

### Findings (worst first)

**F1 Critical: unauthenticated control API + optional webhook token + 0.0.0.0** (`agents_debate/server/webhook_server.py:87-92, 214-235, 249, 286`). `if event.token:` means an event without a token skips verification. `/api/control/pause|resume|stop` have no auth; `resume` calls `gateway.request_interrupt(message)`, and that text becomes a Human message (`agent_node.py:210-214`) fed to the next CLI agent through history (`provider_agent.py:93, 132-133`). Combined with F6 this is remote prompt injection into a tool-enabled agent.

**F2 Critical: Docker image has no agent backend.** `Dockerfile` installs gcc, requirements, streamlit; no Node or `claude`. The GUI disables Start when the CLI is missing: `gui/app.py:852 disabled=not cli_provider.is_available()`. README.md:182 documents `docker compose up -d`. HEALTHCHECK uses `curl`, which `python:3.11-slim` lacks.

**F3 High: interrupted speech is not ghosted.** `provider_agent.py:104-113` raises `RuntimeError("speech aborted by interrupt...")` with a comment promising silent discard. `agent_node.py:268-270` only catches `InterruptException`; the catch-all at `agent_node.py:400-411` appends `(Speech failed: ...)` to `messages`. README.md:217 says ghost mode means the human voice always wins.

**F4 High: pause is a no-op.** `message_gateway.py:151-160 request_pause()` sets `pause_requested` but never calls `pause_event.clear()`; no file in the repo does. `wait_if_paused` (`:247`) returns immediately while the event is set. `gui/app.py:923-925` flips the UI to paused while the worker keeps calling `claude -p`.

**F5 High: citation verification is prompt-only.** `state.py:349-363` are regex format checks; lines 407, 421, 435 hardcode `verified=True`. No DOI/URL resolution exists in `agents_debate` (grep shows only Feishu API calls). README.md:61 and :217 claim verification. When research is off, `gui/app.py:840` disallows WebSearch/WebFetch but the prompt (`provider_agent.py:158-160`) still demands tool-verified sources.

**F6 High: tool surface vs untrusted input.** `claude_code_provider.py:29 permission_mode="auto"`, `:138 cwd=work_dir or os.getcwd()`, `:233-241` lists Bash/Write/Edit. Default GUI config sets no `allowed_tools` (`gui/app.py:838-842`). Feishu messages are queued into agent prompts (`feishu_longpoll_client.py:358`). The shipped example uses `"permission_mode": "bypassPermissions"` with Bash (`examples/test_feishu_provider_agent.py:89-97`).

**F7 High: wheel omits subpackages.** `pyproject.toml:55 packages = ["agents_debate"]`. `build/lib/agents_debate` contains only `__init__.py __main__.py cli.py commands.py orchestrator.py`; `build/lib/agents_debate/agents` does not exist. Editable installs hide it.

**F8 Medium: round advance counts interrupt messages.** `moderator_node.py:281-286` counts distinct AGENT-role senders in the last N messages; interrupt messages use the default `MessageRole.AGENT` (`state.py:284`) with `agent_name="Human"` (`agent_node.py:210-214`), so {A, Human, B} advances a 3-agent round before C speaks.

**F9 Medium: MemoryRepo mapping gaps.** `memory.py:114-118` supports two import paths for `MemoryRepo`, but `:450` and `:461` import `Scope` from only the first; the failure is swallowed into `enabled=False` (`:153-156`). `:231` and `:336` pass a constant `_STANCE_MAP.get("neutral")`; ProviderAgent's stance is the placeholder `"neutral"` (`provider_agent.py:59`) that `agent_node.py:381` persists.

**F10 Medium: CLI failures are invisible.** `claude_code_provider.py:143, 159` drop stderr and the exit code; `_parse_output` (`:200-216`) never checks `is_error` and never sets `error`, so users see `failed to speak: None` or an error string posted as an argument.

**F11 Medium: termination prompt keys mismatch schema.** `prompts/__init__.py:283-288` asks for `agreement_level`/`exploration_score`; `moderator_node.py:409-422` requires `consensus_level`/`convergence_score`, and the regex fallback (`:445-451`) reads the same missing keys, yielding 0.0.

**F12 Medium: defaults contradict the stated architecture.** `orchestrator.py:49 use_provider_agent=False`, `:236-244` builds `DebateAgent`, `quick_debate` uses `DebateOrchestrator()` (`:446`), `cli.py:50-53` demands `OPENROUTER_API_KEY`, `docs/architecture/overview.md:15` recommends PersonaAgent; CLAUDE.md:30-33 forbids all of that. `codex_provider.py:15-39` is a stub still reachable via `create_provider`. `orchestrator.py:203, 244` read `enable_research` from a config that has no such field (`core/config.py:130-186`).

### Lead verification

| Lead | Result |
|---|---|
| 1 empty main | Confirmed: `git ls-tree origin/main` = `.gitignore LICENSE`. |
| 2 license | Confirmed: `LICENSE` is MPL-2.0; README.md:7,244 and pyproject.toml:14,19 say MIT. |
| 3 TerminationNode | Confirmed dead: `add_node` only at orchestrator.py:270, 278, 284. |
| 4 thread_id | Confirmed: orchestrator.py:349, gui/app.py:504; low impact since `MemorySaver()` is per orchestrator (orchestrator.py:73). |
| 5 webhook auth | Confirmed (F1). |
| 6 Docker | CLI missing and curl missing confirmed (F2); streamlit is installed separately in the Dockerfile; compose uses `FEISHU_APP_ID` while code reads `FEISHU_APP_ID_{i}` (feishu_provider.py:438). |
| 7 skipif | **Not a bug.** pytest evaluates string conditions with `os` in scope; `tests/test_basic.py:104` is valid. The three script-style tests are real (0-1 `def test_` each, `__main__` blocks). |
| 8 packages | Confirmed (F7). |
| 9 pause | Confirmed (F4). |
| 10 enable_research | Confirmed (F12). |
| 11, 12 docs | Confirmed: HOW_TO_DEBATE.md is under examples/; no config/ dir. |
| 13 gui size | Confirmed 1524 lines. |
| 14 permission_mode | "auto" is a valid CLI mode per `claude --help`; risk is as described in F6. |
| 15 misc | CodexProvider stub confirmed; no `.github/`; python floor 3.10 (pyproject) vs 3.11+ (README). |

### Recommendations

1. Authenticate `/api/control/*`, reject token-less webhook events when a token is configured, default host to 127.0.0.1.
2. Give debate agents a read-only tool allowlist and a tempdir `work_dir`; remove `bypassPermissions` from examples.
3. Clear `pause_event` in `request_pause`; route the aborted-speech error to a silent `goto="moderator"`.
4. Implement real DOI/URL resolution behind `verified`, or rename the field and soften the README.
5. Switch to `packages.find`, build a wheel in CI, and import from it.
6. Install the Claude CLI in the Docker image or remove the Docker section.
7. Default `use_provider_agent=True`; make `check_environment` probe `claude --version`; raise for `codex`.
8. Filter round-advance counting to `agent_order` members; align the termination prompt keys with the schema.
