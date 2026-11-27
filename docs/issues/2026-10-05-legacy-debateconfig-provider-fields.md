# 2026-10-05 · Legacy provider fields still on `DebateConfig`

Status: closed (the 2026-11-21 rescue plan, Wave 3 row 3.2, `ab4d1ad`) · Priority: P3 · Owner: unassigned
Source: [close-review-gaps plan M4.8](../plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) ·
[M4 changelog deferral](../changelogs/2026-10-05-m4-hardening.md) ·
independent review of the M4/M5 milestone commits (2026-10-05)

## Problem

Plan M4.8 said "drop the legacy `ai_provider`/`model`/`api_key` fields
from `DebateConfig` (grep first for readers)". The grep stops the drop:
the fields have live readers. `orchestrator.setup()` builds the
flow-control LLM (Moderator early-stop + Judge conclusion) from them when
neither `flow_control` nor `MODERATOR_LLM_*` is set
(`agents_debate/orchestrator.py`, legacy branch), and user-facing entry
points still configure them: `examples/quick_start.py`,
`examples/run_provider_debate.py`, `examples/feishu_debate_config.py`,
the demo scripts, and `tests/test_user_path_polish.py`.

Removing them today would silently downgrade every one of those entry
points to heuristic flow control.

## Why the deferral was restated

The M4 changelog deferred retirement to "M5.4 (quick_start polish)", but
M5.4 landed honoring `MODERATOR_LLM_*` in `quick_start.py` without
retiring the fields — the examples keep the legacy default deliberately
(quick_start must run with no keys at all). The deferral was left
dangling against a closed milestone, so it now lives here.

## Pick this up when

The flow-control LLM has one configuration surface (e.g. `flow_control` /
`MODERATOR_LLM_*` everywhere) and the examples no longer need the
debate-wide fields as the zero-config default.

## What to do then

1. Migrate the readers: `orchestrator.setup()` legacy branch, the
   examples above, `tests/test_user_path_polish.py`.
2. Delete `ai_provider`/`model`/`api_key` from `DebateConfig`
   (`agents_debate/core/config.py`).
3. Decide what "no flow LLM configured" means for the examples
   (heuristic flow control is the honest zero-config answer).
4. Close this issue in [README.md](README.md) with the commit.

## Related

- [M4 hardening changelog](../changelogs/2026-10-05-m4-hardening.md)
- [M5 features changelog](../changelogs/2026-10-05-m5-features.md)
- [[apps/agents_debate/docs/plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps|close-review-gaps plan]]
- [[apps/agents_debate/docs/changelogs/2026-10-05-m4-m5-review-fixes|M4/M5 review-fixes changelog]]

## Closed

The [board](README.md) closed I-026 when the 2026-11-21 rescue plan's Wave 3, row 3.2, deleted the fields with the flow-control model; this status line was set to match the board on 2026-11-27.
