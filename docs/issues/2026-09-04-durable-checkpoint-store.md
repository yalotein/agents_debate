# 2026-09-04 · Checkpoints do not survive a process restart

Status: closed 2026-11-27 · Priority: P3 · Owner: unassigned
Source: [review H-22](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#high)
· Plan: [M5](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md)

## Problem

`DebateOrchestrator` compiles the graph with an in-process `MemorySaver`, so a
Streamlit restart loses an in-flight debate. Compose sets
`restart: unless-stopped`, which restarts into an empty checkpoint.

## What was fixed on 2026-09-04 (M5)

The half that was a correctness bug: the checkpoint `thread_id` was the
constant `"debate_session_1"`, so two debates in one process shared a thread
and could read each other's state. Each debate now gets
`debate-<uuid4>`, and `DebateOrchestrator.thread_config()` is the single
source the GUI reads from.

## What was deliberately not done

Swapping `MemorySaver` for `SqliteSaver` adds the
`langgraph-checkpoint-sqlite` dependency and only pays off with a resume path
in the UI, which nobody has asked for. A debate runs for minutes, the GUI
already survives a browser refresh through its server-level store, and a JSON
transcript is written at the end. Speculative work was left out; this record
exists so the decision is visible rather than forgotten.

## Pick this up when

Someone reports losing a long debate to a server restart, or the product grows
debates long enough that a restart is expensive.

## What to do then

1. Add `langgraph-checkpoint-sqlite` and construct
   `SqliteSaver.from_conn_string("outputs/checkpoints.sqlite")`.
2. Surface the thread id in the Results page so a debate can be named.
3. Add `DebateOrchestrator.resume(thread_id)` and a GUI entry point.
4. Test: start a debate, kill the process, resume, assert the transcript
   continues rather than restarting.

## Related

- [Docker issue](2026-09-04-docker-image-cannot-run-debates.md)
- [Hardening changelog](../changelogs/2026-09-04-hardening-m1-m4.md)
- [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m5-m6|harden-and-fix M5-M6 changelog]]
- [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix-from-review plan]]

## Closed

The [board](README.md) moved I-016 to Closed on 2026-11-27, when the final review's records re-tested it item by item: the product path is the runner, which stores the engine's snapshot with each accepted speech and starts a reclaimed debate from it (plan row 5.2); the Streamlit GUI is deleted. The in-process Python API keeps an in-memory checkpointer by design.
