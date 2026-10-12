# 2026-09-04 · Docker image cannot run a debate

Status: open, deferred past v0.1 · Priority: P2 · Owner: unassigned
Source: [review C-07](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical)
· Plan: [M5](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md)

## Problem

`docker compose up` starts Streamlit and nothing else works. Four separate
faults, each independently fatal:

1. **No agent backend.** The image installs `gcc` and `g++` and never installs
   Node or `@anthropic-ai/claude-code`, while `gui/app.py` disables Start when
   `claude --version` fails. Every debater is a CLI session.
2. **Healthcheck cannot run.** `Dockerfile` health-checks with `curl`, which
   `python:3.11-slim` does not ship, so the container is permanently unhealthy.
3. **Build fails on COPY.** `.dockerignore` excludes `README.md`, which the
   Dockerfile then copies.
4. **Wrong Feishu variables.** `docker-compose.yml` exports `FEISHU_APP_ID`
   while the code reads `FEISHU_APP_ID_1` through `_4`, so bots never load.

## Decision taken 2026-09-04

Remove the Docker promise from the READMEs and `docs/installation.md` rather
than ship a broken path, and keep the files with a GUI-only banner. The pip
path works and is what the README now documents.

## What to do when this is picked up

1. Install Node and `@anthropic-ai/claude-code` in the image; document
   mounting the CLI's credential directory so the container can authenticate.
2. Replace the healthcheck with
   `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"`.
3. Stop ignoring `README.md` in `.dockerignore`, or drop the `COPY` line.
4. Export `FEISHU_APP_ID_1..4` and `FEISHU_APP_SECRET_1..4` in compose; drop
   the `./config` mount, which points at a directory that does not exist.
5. Keep the loopback port binding added in M3.

## Done when

`docker compose up -d` reports healthy, and a debate started in the
containerised GUI produces speeches. Add a CI job that builds the image and
asserts `claude --version` inside it.

## Related

- [Durable checkpoint issue](2026-09-04-durable-checkpoint-store.md)
- [Hardening changelog](../changelogs/2026-09-04-hardening-m1-m4.md)
- [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m5-m6|harden-and-fix M5-M6 changelog]]
- [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix-from-review plan]]
