# 2026-11-22 · Rescue Wave 3, and three agents_memory rows done early

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md).

## What was done

- **Wave 3, one engine (this repository, rows 3.1-3.7).** The judge runs on the debate's own
  agent CLI with web search off and returns a fixed synthesis shape; "no synthesis" is an
  honest state with a reason. The direct model API stack, the flow-control model and every
  model key are deleted, with ten dependencies. Provider and model are per seat; unknown
  config fields are an error; a seat config may set only `model`, `web_search` and `timeout`.
  The GUI worker calls the one run lifecycle. Both CLIs share one child-process runner and one
  environment allow list. Debate language is a config field with one engine text catalogue
  and Chinese-aware tokens; the vocabulary-overlap early stop is gone. Code moved to
  `agents_debate/engine/`, and a size test keeps own files under 500 lines.
- **A live-path break found and fixed.** Stripping the CLI's login variables (row 3.5) made
  every live speech fail "Not logged in" on a host whose CLI logs in through the environment,
  while readiness said ready. Ruling F18 lets a CLI's own login variables reach its child;
  readiness now makes one sandboxed call.
- **agents_memory rows 8.5, 10.4, 10.7, run early.** The Workbench evidence view (sources,
  quotes, stance, the address holds what you look at, paging, refresh); a saved account
  language used for mail; `SESSION_REQUIRED` for key sign-ins; release acceptance with a
  per-commit ledger and request-id fault attribution.
- **Reviews.** Each batch had a reviewer, a skeptic and a fix-up: three Highs confirmed and
  fixed (no judge for prebuilt seats; any caller could end a user's session through the key
  re-auth throttle; provider faults never matched to a scenario).
- **Checks run by the coordinator.** agents_debate gate: every step passes except
  `secrets-history` (I-001). Live Chinese debate with no agents_debate model key: completed,
  judge-seat synthesis, no English system line. Read canary: REFUSED. agents_memory full gate:
  PASS.

## What was not done

- The mixed Claude+Codex check: SKIPPED until `codex login` (owner row 0.4).
- Five new findings stay open, all Low, each with its plan row.
- Rulings F13-F24 were taken by the coordinator under the goal's rule (stricter on security,
  smaller in code); the owner can reverse any of them.
