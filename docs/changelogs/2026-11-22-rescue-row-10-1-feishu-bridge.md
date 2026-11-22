# 2026-11-22 · Rescue row 10.1: the Feishu bridge as an API client

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md), row 10.1.
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-280 to NEW-293). Rulings F65, F66: [design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

Row 10.1 ran in its own worktree and was brought onto the review branch (`1325dd4`..`c96f61d`,
web types `620f6fe`).

## What was done

- **The bridge.** `agents-debate bridge feishu` is its own process and an API client of the
  debate service (decision D2), acting through a key a workspace owner issues. It follows a
  debate through the event stream, posts each accepted speech and the final result (or the
  "no synthesis" state) to the group, replies to every command with its result, and tells a
  sender why a message was dropped. Long posts go in pieces with one id each, reused on retry.
- **One inbound gate.** One route for Feishu's event push: verification token and signature
  (encrypt key required), a body cap, a replay window, a per-read timeout, a 15 s deadline per
  request and at most 32 at once. A workspace owner binds each Feishu sender to an
  agents_memory account (`bridges.bind`); commands run as that account, so the API's own host
  check decides (F65).
- **Review.** 10 findings, no High: slow senders, a restart that skipped events, a stale-event
  answer loop, pieces over Feishu's size limit, replay after a restart and more; fixed, the
  design text corrected by the coordinator.
- **Check, run by the coordinator** on the review branch: the 21 bridge tests on a fresh tier-2
  stack (real Postgres, agents_memory, the API and a runner, a local fake Feishu) passed: a
  speech posted, a host's pause and resume answered, a non-host refused with the reason, an
  unbound sender told why, a duplicate delivery made once, a long result in pieces sent once
  each through a failure and a restart. The merge gate: web PASS, tier 2 121 passed.

## What was not done

- The live Feishu group check: blocked on the owner (rotated Feishu secrets, a public address
  with TLS); the steps are in [docs/usage/feishu-bridge.md](../usage/feishu-bridge.md).
- The Integrations/Feishu web page; a traceback on a late request deadline: join row.
