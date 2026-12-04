# 2026-11-21 · Rescue Waves 1 and 2

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
Findings logged while working: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md).

## What was done

- **Wave 1 (this repository, 14 rows).** The 24 red tests fixed; the GUI image moved to an
  Alpine base so the OS scan has no HIGH, and the expired scan exceptions removed; a local gate
  (`scripts/gate_local.sh`) and a pre-push hook replace CI; the Claude debater runs on an allow
  list (`--tools WebSearch`, no MCP servers, no operator settings); Codex is off unless
  `AD_ENABLE_CODEX=1`; a failed CLI call is a failure, not a speech, and the CLI exits non-zero;
  interruptions have their own step budget; the message gateway is per debate and queues;
  memory says why it was refused and no longer recalls the running debate or stores the
  template as decided; the Feishu door checks the group and refuses stale requests; secrets
  are `SecretStr` and leave the debate state; the GUI loads `.env`, binds to loopback and
  survives a refresh; the CLI has one parser and rejects unknown arguments.
- **Wave 2 (agents_memory, 11 rows).** The gateway refuses encoded `?`, `#`, `;` and control
  characters; rate limits count callers and spare health probes; the gateway starts without a
  RAGFlow build; keys expire, a reset revokes them and minting asks for the password; the
  retention job and the restore runbook tell the truth; index copies go through an outbox;
  recall reads newest first and lists page; one error envelope; Chinese-aware recall; the
  link base for mailed links; the membership lookup function (migration 0022).
- **Review per wave.** A reviewer and a skeptic on each wave's diff: 22 findings, the three
  confirmed Highs fixed. A close-out pass fixed 15 more small gaps.
- **Checks, run by the coordinator.** Clean-environment `pytest`: 1084 passed, 0 failed,
  2 skipped (no QA database). Local gate: every step passes except `secrets-history` (waits
  on I-001). Live read canary: REFUSED. `agents-debate --quik x` exits 2. agents_memory full
  gate: PASS, restore drill included. 100 of 100 fast `GET /health` answered 200. The memory
  gateway starts with no RAGFlow build.

## What was not done

- Wave 0 is the owner's: credential rotation (I-001), decisions D1-D6, optional `codex login`.
- Six new findings stay open, each with a later plan row (two belong to the GUI's own run
  loop, row 3.4).
- The Codex read canary was not run: Codex is not logged in on this host.
- No live Feishu, no live RAGFlow. Nothing pushed.
