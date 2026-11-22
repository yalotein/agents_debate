# 2026-11-22 · Rescue Wave 5: runner, events, interventions, pull seats

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-138 to NEW-175). Rulings F32-F43: [design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

## What was done

- **Run tables (5.1).** Migration 0002: turns, interventions, connected agents, seat tokens,
  runners and results; lease columns and the engine snapshot on debates, written only by runner
  definer functions (F33). A refused gate is audited through `ad_audit_denied`, capped per user
  across workspaces, and a workspace id agents_memory could never issue is refused before the
  gate (F32).
- **Runner (5.2).** `agents-debate runner` claims a queued debate with a lease and an epoch,
  stores each accepted speech with the engine snapshot in one fenced transaction, resumes a
  reclaimed debate from that snapshot, and ends the fourth reclaim as failed. `serve
  --with-runner` is loopback only. A snapshot the store refuses for good ends the debate
  `failed`/`store_rejected` (F34).
- **Events (5.3).** `events.list` with long poll and the server-sent stream with
  `Last-Event-ID` resume, presence, progress and reset frames; per-credential rates (F37).
- **Interventions and control (5.4).** A queue handed to each speaker at a turn boundary;
  start, pause, resume and stop as compare-and-set (F39); time and pause limits; a stop of a
  debate no runner holds writes its result at once; `config.interventions = "hosts"`.
- **Pull seats (5.5).** Connected agents, seat tokens (shown once, hashed), `turns.next`,
  `turns.submit`, `turns.decline`; `agents-debate seat` and `agents-debate run`;
  `debates watch`.
- **Old paths deleted (5.6).** The legacy CLI modes, the in-process Feishu stack, the webhook
  server and its control routes, the terminal human agent. The message gateway is reduced to
  the frozen Streamlit GUI's per-run channel; it goes with Streamlit in row 6.5.
- **Review.** 10 findings; the one High (speech and snapshot size limits disagreed) was
  confirmed by the skeptic and fixed with the rest in `e985b54`.
- **Close-out.** The audit flood, the STOPPED text, the result of a stop with no runner, the
  provider config allow list for Python callers, `debates watch`, the hosts-only setting, and
  three bugs the live check found: a not-logged-in debater CLI now says so and how to fix it,
  commands name themselves in errors, and followed speeches keep their paragraphs.
- **Check, run by the coordinator.** `gate_local.sh --tier 2`: tests 921 passed; tier 2 102
  passed (kill -9 runner resume, two stream readers, interventions, `seat --once` in a
  subprocess); every step PASS except `secrets-history` (I-001). Live: `serve --with-runner`
  with real Claude CLIs; a connected seat in a second process that knew only the API address
  took all three of its turns; two members followed the same stream and got the same events;
  ten interventions from both were all delivered; `debates watch` followed to the end; the
  judge seat wrote the synthesis (agreed, contested, conceded, unanswered attacks, blind spots,
  recommendation, confidence 0.6).

## What was not done

- The two-machine run of `agents-debate seat` needs a second machine (owner). The second
  process on one machine is covered.
- Codex seats are never offered until a Codex read canary passes (F35; owner row 0.4).
- A debater can answer points of a seat that never spoke (NEW-173): protocol v2 reply
  validation, taken into the join row after Waves 6 and 7.
- The full `debate-result/1` document is Wave 7; publishing to memory is Wave 8.

## Lesson

On this host the Claude CLI keeps its login in settings that a debater never loads
(`--setting-sources ""`), so a seat process without a login variable is "not logged in" while
`claude auth status` says it is. The product now quotes the CLI's own reason and names the
variables a debater reads (F18).
