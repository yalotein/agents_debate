# 2026-09-04 · Hardening milestones M1 to M4

Branch: `fix/harden-from-review-2026-09-04` (off `final-version`) · Plan:
[2026-09-04-harden-and-fix-from-review](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md)
· Six commits, `597a07b` through `1fe66f6`

## What was fixed

**M1, correctness that was silently wrong** (`597a07b`)

- `request_pause()` never cleared `pause_event`, so `wait_if_paused()` returned
  immediately and the GUI Pause button did nothing for the life of the app.
  It now clears the event; `resume()` releases it; the dead
  `pause_requested`/`check_pause` pair is gone.
- No `recursion_limit` was passed to `graph.invoke`, so three agents past
  eight rounds died with `GraphRecursionError` after every speech had already
  been paid for. Both invoke sites now pass a computed limit.
- `packages = ["agents_debate"]` shipped a wheel of five top-level modules
  that could not be imported. Now `packages.find`.
- `TerminationConfig`, `FlowControlConfig` and `MemoryConfig` are exported, as
  the README and `docs/api.md` already assumed.
- `enable_research` became a real `DebateConfig` field instead of a key read
  from `model_dump()` that Pydantic had already dropped.
- The termination prompt asked for `agreement_level` and `exploration_score`
  while the parser required `consensus_level` and `convergence_score`.
- `AgentType` was imported by a test and an example but defined nowhere.
- `streamlit` was missing from `requirements.txt`.

**M2, debates that stopped early** (`52e1b52`)

- The round advanced after every single speech, because "everyone has spoken"
  counted distinct senders among the last N messages, a window that straddled
  the previous round. Three agents over five rounds delivered eight speeches.
  Now a round ends when every active debater has spoken in that round.
- The stage ladder concluded on round five regardless of `max_rounds`, so a
  twenty-round debate ended a quarter of the way in. Stage is now derived
  from round position.
- The max-rounds check fired as the final round began, cutting it to one
  speaker. It now waits for the round to finish, in both the moderator and
  the heuristic.
- `consensus_threshold`, `convergence_threshold` and `idle_rounds` were never
  read and the reported consensus was a constant 0.5. The heuristic now
  measures word overlap between consecutive rounds and honours the thresholds.

**M3, an open control plane** (`05e9daa`)

- The Feishu webhook verified its token only when the caller chose to send
  one. It is now required whenever configured, compared with `compare_digest`.
- `from_env()` never loaded `FEISHU_VERIFICATION_TOKEN_{i}`, so the server had
  nothing to compare against even when the operator had set it.
- `/api/control/*` and `/api/status` had no authentication while the server
  bound `0.0.0.0`. They now require `X-Debate-Token`, return 503 when
  `DEBATE_CONTROL_TOKEN` is unset, and the server binds loopback by default.
- Debaters ran with Bash, Write, Edit and Task available in the server's
  checkout. They are denied by default and speeches run in a scratch tempdir.
  The GUI composed a list that replaced those defaults; it now extends them.
- The long-poll path treated the debaters' own replies as human interrupts.
- A speech killed by an interrupt was posted as "(Speech failed: ...)"
  instead of being discarded.

**M4, a suite that fails when this comes back** (`6ebeb01`, `772af9f`, `1fe66f6`)

- 62 tests pass with `claude` absent from PATH, up from 22. New files cover
  the gateway, the graph driven by fakes, and webhook plus control auth.
- `test_human.py` had no test function and printed "Test passed" during
  collection. Two live scripts that ran real paid debates moved to
  `examples/run_provider_*.py`.
- `.github/workflows/ci.yml`: tests without the CLI, ruff, black, a wheel
  built and imported in a clean venv, and the secret scan.
- `scripts/scan_secrets.py` tells a placeholder from a credential and has its
  own self-test. Two follow-up commits removed real credentials that the
  first version of the scanner had used as fixtures and quoted in a comment.
- The committed Firecrawl key and both Feishu app secrets are replaced with
  environment references and placeholders.

## Verification

```
pytest tests/ -q                 62 passed, 1 skipped   (claude absent from PATH)
ruff check agents_debate/ scripts/    All checks passed
black --check agents_debate/ gui/ scripts/   46 files unchanged
python3 scripts/scan_secrets.py  No credential-shaped strings in tracked files
```

Behavioural evidence, with fake agents and no CLI: 3x5, 2x3, 4x2, 2x1, 3x10
and 6x20 debates each deliver `agents * rounds` speeches with an even
per-round split; a paused gateway blocks a waiting thread and releases on
resume; a token-less webhook is 401 and an unconfigured control API is 503.

## Still required from the owner

**Rotate the Firecrawl key and both Feishu app secrets at their providers.**
The literals are out of the working tree but remain in git history. Also
pending: the license alignment, the Docker decision applied (M5), the docs
truth pass (M6), and pushing `final-version` to `main` with a `v0.1.0` tag.

Related: [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix plan]], [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-plan|hardening plan changelog]], [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m5-m6|M5-M6 changelog]], [[apps/agents_debate/docs/review/2026-09-04-multi-role-repo-review/01-findings-register|2026-09-04 findings register]]
