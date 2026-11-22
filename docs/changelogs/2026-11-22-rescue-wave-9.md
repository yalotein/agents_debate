# 2026-11-22 · Rescue Wave 9: remote agents over A2A

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-176 to NEW-196). Rulings F44-F46: [design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

Wave 9 ran in its own worktree beside Waves 6 and 7 and was brought onto the review branch
after its check passed.

## What was done

- **A2A seats (9.1).** A workspace owner registers a remote agent with
  `agents-debate agents register NAME --kind a2a --card-url URL --credential-stdin`; the
  Agent Card is fetched and pinned, the credential is sealed with `AD_SECRET_KEY` and never
  returned. `agents.check` compares the card again, and a changed card is refused at start
  until an owner accepts it. The runner sends a turn, polls it and cancels it at the deadline
  or on a stop. Remote text is fenced and capped at 256 KiB. HTTP+JSON binding only (F44).
- **One egress guard (9.2).** `agents_debate/net/egress.py` resolves a host once, refuses
  loopback, private, link-local, CGNAT, multicast, reserved, site-local and NAT64 addresses,
  connects to the address it checked and never follows a redirect. The A2A client and the
  citation link checker both use it, each with a wall-clock limit.
- **Review.** 9 findings; the one High (a slowly fed reply could keep an A2A call past its time
  limit) was confirmed by the skeptic and fixed with the rest.
- **Close-out.** A probe with the stored credential is owner-only (F45);
  `AD_A2A_ALLOW_LOOPBACK` replaces `AD_A2A_ALLOW_PRIVATE` (F46); oversized card numbers give a
  clean error; the load caps of design 11 (one turn per agent, 4 calls per workspace, 16 per
  runner).
- **Gate fix.** Each container-audit run left a ~1 GB image behind; four lanes filled Docker's
  disk. The scan now removes the build it replaced and tags per checkout.
- **Check, run by the coordinator.** `gate_local.sh --tier 2` on the lane: tests 1025 passed;
  tier 2 106 passed, including the conformance tests against a server built with the official
  `a2a-sdk` (duplicate send gives one speech, slow task cancelled, changed card refused until
  accepted, private address refused) and a debate with a `claude_code`, a `connected` and an
  `a2a` seat that completes. Every step PASS except `secrets-history` (I-001). The lane also
  ran that mixed debate once with the real Claude CLI: completed, 9 speeches accepted.
- **On the review branch.** After the cherry-pick, tier 2 106 passed; tier 1 had 2 failures,
  both NEW-178: two tests that import agents_memory, which a clean `uv sync --all-extras`
  removes. They go with the memory DSN path in row 8.1. The same clean sync showed the gate
  tools pip-audit and build were never in the lock (NEW-197, fixed).

## What was not done

- Real remote agents need their owners' card URLs and credentials (owner item); only
  throwaway local values were used.
- Recall is not sent to A2A seats; the switch and its test come with row 8.2.
- After a runner crash an A2A turn is asked again with a new message id instead of polling the
  known task (accepted shortcut, NEW-182). The load caps count within one runner (NEW-196).
- The agents_memory gate leaks its images the same way (NEW-195): its close-out.
