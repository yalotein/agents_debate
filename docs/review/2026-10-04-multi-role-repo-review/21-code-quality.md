# 21 · Code Quality

**Score: 5.5** (September: 5.0) · Findings CQ-01…CQ-11 · Skeptic verdicts: CQ-02 CONFIRMED High; CQ-01 and CQ-03 DOWNGRADED to Medium (print output is still captured by service managers; the 500-line rule is a docs convention the prior review itself rated Medium).

## Where the score moves

The September review scored 5.0 on three structural complaints: dual agent stacks, a 1523-line GUI monolith, and print-only logging. The M1-M6 harden plan fixed correctness, and it shows where you look: 62/62 tests pass, the gateway, webhook auth, and memory integration each have dedicated test files, there is not a single bare `except:` in the tree, and the dependency pins (pydantic 2.11, langgraph 0.3, httpx 0.28) are modern with mypy and black configured. That is why the score rises to 5.5 rather than staying flat. It does not rise further because all three original structural complaints are still present, and one of them — file size — got worse in a specific, trackable way.

## The 500-line rule now has five offenders, and I-014 knows about two

`wc -l` over the package gives: gui/app.py 1523, core/state.py 582, providers/feishu_longpoll_client.py 581, nodes/moderator_node.py 569, utils/memory.py 510 — and orchestrator.py sits at 476. Issue I-014 names only gui/app.py and core/state.py, which means three over-limit files have no tracked exit plan. The longpoll client is the most concerning of the untracked ones: one 581-line class carries HTTP transport, pagination, dedup, message classification, and interrupt routing — exactly the logic that is already duplicated (below), and it cannot be unit-tested without spinning the polling loop. The cheapest correction is bookkeeping first: update I-014 to name all five files with their split targets, then split in risk order — longpoll client and moderator_node are pure logic and testable, gui/app.py goes last.

## Logging: 258 prints, zero logging imports

The single most mechanical, highest-leverage cleanup in the repo. grep counts 258 `print(` calls across `agents_debate/` and finds `import logging` in exactly zero files. The GUI is actually clean (gui/app.py has zero prints; it uses `st.*` throughout, which proves the team knows the discipline). The weight sits in the long-running components: feishu_longpoll_client.py has 46, commands.py 44, cli.py 23, webhook_server.py 22. The failure mode is concrete: the longpoll loop catches every polling error at line 434, prints, and retries every five seconds forever — run under a service manager, that is an unstructured failure loop with no level or timestamp. Converting the top three files is a single no-behavior-change commit covering 113 prints, ~70% of the total. (The skeptic kept this at Medium rather than High: print still reaches stdout, and the prior review rated the same finding Low.)

## Feishu send failures are swallowed, and the transcript lies

The nastiest quality bug in the repo: both agents' send-to-Feishu paths (`feishu_agent.py:261`, `feishu_provider_agent.py:177`) print the failure and then `return response` as if the speech succeeded. The skeptic confirmed the nuance makes it worse, not better: `send_message`'s 3× backoff catches only `requests.exceptions.RequestException`, so an HTTP-200-with-Feishu-error-code (plain `Exception`) is swallowed on attempt one. A Feishu token expiry mid-debate produces a completed, archived run whose turns never reached the group. Retry-then-raise, or at minimum mark the message unsent in state.

## The dual stacks are not just size debt — they have started to drift

FeishuDebateAgent (legacy, agents/feishu_agent.py:146) and FeishuProviderAgent (provider stack) both ship, and examples/feishu_debate.py:88 still imports the legacy one, so deletion is blocked. The costly part is visible in the code: both agents carry a near-identical 30-line "@mention precheck before sending" block — feishu_provider_agent.py:134 even carries the comment `# This matches the logic in FeishuDebateAgent`, a copy-paste confession. And they have already diverged: the legacy copy aborts on any interrupt, the provider copy only when the interrupt targets a different agent. Which behavior is correct? Nothing in the repo answers that. Both copies also hardcode `["Bot_1", "Bot_2", "Bot_3"]` (feishu_agent.py:246, feishu_provider_agent.py:158), so a fourth or renamed agent silently never receives pending-mention interrupts. Extracting one `gateway.precheck_speech(agent_name, roster)` helper fixes the duplication, the drift, and the hardcoded roster in one move.

## Dead code and deprecated patterns

`TerminationNode` (nodes/termination_node.py:14) is defined and exported but never wired into any graph; `call_agent_streaming` (claude_code_provider.py:266) has zero callers and still uses bare `subprocess.run` (see the reliability file); `CodexProvider` is a shipped stub with 4 TODOs. Delete rather than comment — git history preserves. Two files still use pydantic v1-style `class Config:` (core/persona.py:51, core/config.py:193) on a pydantic>=2.11 pin — a two-line fix to `model_config = ConfigDict(...)` that kills the deprecation warnings today and an import break later.

## Smaller but cheap wins

Two example trees: root `examples/` holds 37 files of which 15+ are named `test_*.py` but are live-API probes, not tests (pytest only skips them because pyproject.toml:68 sets `testpaths = ["tests"]`); a second smaller tree lives inside the package at `agents_debate/examples/`. Rename the probes to `check_*`/`demo_*` and fold the in-package tree into the root. Silent `except Exception: pass` at utils/memory.py:377 and :439 hides memory-backend degradation invisibly — convert to logged debug once logging exists. Language mix: Chinese default personas (`"辩论参与者"` in core/config.py:75 and core/persona.py:28), Chinese runtime strings in nodes/agent_node.py:72 (`收到 {sender_name} 的艾特: ...`), and Chinese comments in the longpoll client (feishu_longpoll_client.py:59, :102) sit in an otherwise-English codebase with an English-only docs rule.

## What is genuinely good

The test suite is real, not ceremonial — gateway, webhook auth, memory, and human-in-the-loop each have focused files, all green. Error handling is never untyped (zero bare `except:`). The GUI layer's discipline (zero prints, i18n via get_text()) shows the standards exist in-house. Type hints run through the orchestrator and nodes hot path. And with exactly four TODOs — all inside one clearly labeled reserved stub — the core logic is not TODO-riddled.

## What this role would do first

1. **Commit 1 — print-to-logging in the three hot files.** Convert `print()` to `logging` in `providers/feishu_longpoll_client.py` (46), `commands.py` (44), and `cli.py` (23) with a single `basicConfig` entry point. 113 prints, no behavior change, verified by the 62-test suite. This makes every subsequent failure — including the swallowed sends above — actually observable.
2. **Commit 2 — two-line pydantic modernization plus honest issue tracking.** Replace `class Config: arbitrary_types_allowed = True` with `model_config = ConfigDict(arbitrary_types_allowed=True)` in `core/persona.py:51` and `core/config.py:193`, and update issue I-014 to name all five over-500-line files so the deferred split plan tracks reality instead of two of five.
