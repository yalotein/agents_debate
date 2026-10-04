# 23 · Testing

**Score: 6.5 as filed; the critic notes a month-long red CI cannot coexist with 6.5 and argues ~5.0** (September: 3.0) · Findings TST-01…TST-09 · Skeptic verdicts: TST-01 CONFIRMED High (with the lead's split attribution: wheel job dies at pip's Requires-Python refusal, lint separately at 418 ruff errors); TST-02, TST-03 CONFIRMED High.

## Verdict

The suite is unrecognizable from the 2026-09-04 snapshot that scored 3.0. It is now a real, hermetic, graph-level integration suite: 63 items collected, 62 passed plus 1 honest credential-gated skip, roughly 27-30s on the project venv. The four headline features split cleanly into two covered and two bare columns, and CI exists with teeth (tests, lint, wheel import, secret scan). The score lands at 6.5-as-filed rather than higher for one structural reason: the two features that differentiate this product — the Claude subprocess and the citation layer — are exactly the two with no tests, and the pipeline contradicts its own `requires-python` badly enough that **CI on main has been red since 2026-09-26** (the lead reproduced this; nobody had recorded it).

## What each file actually asserts

`test_basic.py` (7 items) is import/config smoke: module imports, `AgentConfig`/`DebateConfig` construction, `create_initial_state` field population, agent ordering by stance, `create_message` stamping stage/round/role. Its seventh item, `test_orchestrator_setup`, is the suite's single skip — `skipif("not os.getenv('OPENAI_API_KEY')")` — and the only place `orchestrator.setup()`'s default wiring is touched, so that path is effectively untested everywhere credentials are absent (TST-07).

`test_graph.py` (12 items) is the strongest file. It drives the real compiled LangGraph through `run_debate` with fake debaters, and asserts: node topology contains moderator/judge/one-node-per-agent; every agent speaks exactly once per round across five parametrized (agents × rounds) shapes; a Human message does not satisfy round completion; stages follow round position, and an 8-round debate yields 16 speeches with a CLOSING stage; `graph_recursion_limit` scales with agents and rounds and a 6×20 debate completes all 120 speeches; repetitive agents trigger early termination with a "converged" reason and consensus > 0.85, while varied agents run to max rounds. Two documented historical defects (round-overcount, missing recursion_limit) are pinned by name in the module docstring.

`test_message_gateway.py` (10 items) pins the pause lifecycle with real threads: `wait_if_paused` blocks while paused and is released by `resume()`; stop wakes a paused waiter; reset clears pause; interrupt round-trips through peek-then-consume without losing or duplicating.

`test_human.py` (4 items) covers `HumanAgent` metadata and that `is_human` survives config→state.

`test_memory_integration.py` (9 items) is deliberately hermetic: factory returns None absent DSN; a disabled client is a total no-op; unreachable DSN and simulated missing package both disable cleanly rather than raise.

`test_webhook_auth.py` (16 items) authenticates only: token matrices for bots and control routes, url_verification, unknown bot 404s, **unset control secret → 503 fail-closed** — and, notably, a token-less bot returning 200 by design (the fail-open the security file objects to, pinned as intended behavior).

## The coverage map, feature by feature

**Pause/resume/stop lifecycle — REAL.** Thorough at the gateway; `agent_node.py:146` consumes `wait_if_paused`, so unit level matches production wiring.

**Interrupts/HITL — PARTIAL, tilted to plumbing.** Gateway queue semantics pinned; human messages not counting as speeches pinned. Missing: no test pushes an interrupt through `agent_node` or a provider and asserts the running speech is cut and delivered (TST-04 covers the @mention branch specifically — the blind-reply bug lives exactly there).

**Structured argumentation — NONE (content).** Every fake returns an empty tuple for claims; `extract_resources_from_text` (state.py:368) has no test callers; the `verified` field is never asserted. The reproduced bug — `verified=True` on regex match — would pass this suite today, as would the same bug at state.py:423 and :437 (TST-02).

**Feishu webhook — REAL for auth, NONE for delivery.** The event body in tests is `{}`; nothing asserts a valid event lands in the gateway; `feishu_longpoll_client.py` is untouched (TST-08).

**Memory — REAL and well-scoped.** Degradation and factory logic hermetically covered; live-DB explicitly out of the unit suite and documented — the right trade.

**GUI — NONE.** gui/app.py has no tests; CI only format-checks it.

## CI read

Single-job `test` on `ubuntu-latest`, `python-version: "3.11"`, installs from requirements.txt plus ruff/black; runs `pytest tests/ -q`, then `ruff check agents_debate/` and `black --check agents_debate/ gui/`. A `wheel` job builds and installs the wheel into a fresh 3.11 venv and imports subpackages. A `secrets` job self-tests and runs the scanner. Four defects: (1) the matrix (single 3.11) contradicts `requires-python = ">=3.13"`, and the wheel install on 3.11 is refused by pip on metadata grounds — confirmed red on main since 2026-09-26 (TST-01); (2) the lint step fails with **418 ruff errors** (301 auto-fixable, mostly pyupgrade `List[x]`→`list[x]`) — a second, independent cause of the red CI nobody attributed until now; (3) `mypy` is configured in pyproject and declared in dev extras but installed and run nowhere (TST-06); (4) lint excludes `tests/`, so the test files themselves are unchecked — visible in `test_basic.py:104`, whose skipif string references `os` without importing it (TST-05). There is no coverage reporting at all.

## Test-quality nits

`test_basic.py::test_imports` ends in `assert True` — pure import smoke. `test_human.py` tests `human.name == "Alice"` after constructing with `name="Alice"` — tautological. The gateway tests use fixed sleeps but assert liveness (not completion), so they are race-resistant by construction. All dead weight that could become real assertions.

## What this role would do first

1. Unit-test `extract_resources_from_text`: DOI/arXiv/PMID fixtures asserting `verified` is False for bare regex matches — pins the state.py:409 bug the lead reproduced.
2. Test agent_node's @-mention branch with a fake agent asserting the mention context actually reaches generation (or delete the dead `temp_state["context"]` write).
3. Test `ClaudeCodeProvider`'s subprocess lifecycle with a fake `claude` binary on PATH: stop() kills the process group, timeout fires, streamed lines parse — the highest-blast-radius code in the repo currently has zero behavioral coverage.
