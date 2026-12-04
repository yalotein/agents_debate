# 2026-09-04 · Docker image cannot run a debate

Status: closed (the 2026-11-21 rescue plan, row 10.2, 2026-11-23: `7369363`, `3ae56bf`) · Priority: P2 · Owner: unassigned
Source: [review C-07](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical)
· Plan: [M5](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md)

## Problem

`docker compose up` starts a Streamlit shell that cannot run a debate. The
remaining release blocker is fundamental:

1. **No agent backend.** The image installs `gcc` and `g++` and never installs
   Node or `@anthropic-ai/claude-code`, while `gui/app.py` disables Start when
   `claude --version` fails. Every debater is a CLI session.

Historical build, Python-floor, and healthcheck defects were fixed. Compose
previously forwarded singular Feishu variables that the code did not read;
the v0.1 Path B cleanup now removes integration credentials from this
unsupported shell instead of implying that they work there.

## Decision taken 2026-09-04

Remove the Docker promise from the READMEs and `docs/installation.md` rather
than ship a broken path, and keep the files with a GUI-only banner. The pip
path works and is what the README now documents.

## What to do when this is picked up

1. Install Node and `@anthropic-ai/claude-code` in the image; document and test
   mounting the CLI's credential directory so the container can authenticate.
2. Mount only the minimum Claude credential state without copying it into an
   image layer, log, or release artifact.
3. Export only the integration variables that the code actually reads.
4. Keep the loopback port binding and put a tested TLS/authenticated ingress
   in front for remote use.
5. Run the full local and remote acceptance matrix, including restart,
   concurrency, resource limits, and credential cleanup.

## Done when

`docker compose up -d` reports healthy, and a debate started in the
containerised GUI produces speeches. Add a CI job that builds the image and
asserts `claude --version` inside it.

## Related

- [Durable checkpoint issue](2026-09-04-durable-checkpoint-store.md)
- [Hardening changelog](../changelogs/2026-09-04-hardening-m1-m4.md)
- [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m5-m6|harden-and-fix M5-M6 changelog]]
- [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix-from-review plan]]

## Closed

The [board](README.md) closed I-015 when the 2026-11-21 rescue plan's row 10.2 built the runner image; this status line was set to match the board on 2026-11-27.
