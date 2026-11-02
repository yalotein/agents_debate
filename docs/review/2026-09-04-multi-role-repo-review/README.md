# Multi-Role Repository Review (2026-09-04)

> Historical, time-bound review snapshot. Findings and recommendations describe the
> repository at the cited commit and are not current operational guidance. In
> particular, re-check security and deployment claims against the present source
> and the current source/tests before acting on them. Host-specific acceptance evidence is kept outside the source repository.

Full-scope review of `agents_debate` at commit `995ce76` on branch `final-version`
(the only branch that contains the product; GitHub default `main` holds two files).
Five roles (architect, AI software developer, project manager, first-time user,
full-stack developer) and five dimension specialists (feature implementation, code
quality, security, testing, reliability) each read the real tree. Every High and
Critical finding was then re-checked by an independent skeptic, and the reviewer
of record reproduced the headline bugs by running the code.

> **Bottom line:** the live path (Streamlit GUI driving Claude Code CLI debaters,
> with working stop and @mention interrupts) is real and better than most demos.
> Everything around it is not shippable: the documented clone is empty, a
> non-editable install cannot import the package, Pause is a no-op, a Firecrawl
> key and two Feishu app secrets are committed, the Feishu control plane is
> unauthenticated, the Docker image cannot run a debate, more than half the GUI
> round slider crashes the graph, and the stage ladder skips most of the rounds
> the user asked for. Roughly two days of focused work closes the gap.

## Findings at a glance

**66 unique findings** after dedup across ten reviewers: **8 Critical · 26 High · 24 Medium · 8 Low**.
62 High/Critical claims went through adversarial verification: **57 confirmed, 5 downgraded, 0 refuted.**
Two claims raised by reviewers were rejected during verification (see Methodology).

| Aspect | File | Score | Highlights |
|---|---|:---:|---|
| Executive summary | [00-executive-summary.md](00-executive-summary.md) | 4.4 / 10 | Cross-role verdict, top ten, effort table |
| Finding register | [01-findings-register.md](01-findings-register.md) | n/a | All 66 findings with severity, file:line, verdict |
| Architect | [10-architect.md](10-architect.md) | 5 / 10 | Goto-router graph, dead TerminationNode, wheel omits subpackages |
| AI software developer | [11-ai-developer.md](11-ai-developer.md) | 4.5 / 10 | Prompt injection into Bash-capable CLI, prompt-only citation checks, key mismatch |
| Full-stack developer | [12-fullstack.md](12-fullstack.md) | 4.5 / 10 | Pause no-op, Docker cannot debate, CLI on forbidden path |
| Project manager | [13-project-manager.md](13-project-manager.md) | 3.5 / 10 | Empty `main`, three licenses, stale ownership, no CI |
| First-time user | [14-user.md](14-user.md) | 4 / 10 | Clone-to-debate path breaks at four steps; stance selector ignored |
| Feature implementation | [20-feature-implementation.md](20-feature-implementation.md) | 4.6 / 10 | 14 advertised features: 7 implemented, 6 partial, 1 docs-only |
| Code quality | [21-code-quality.md](21-code-quality.md) | 5 / 10 | Four files over 500 lines, duplicate stacks, 256 prints |
| Security | [22-security.md](22-security.md) | 3 / 10 | Committed secrets, unauthenticated control API, stub signature check |
| Testing | [23-testing.md](23-testing.md) | 3 / 10 | `pytest tests/` is red on a clean checkout; zero HITL or graph tests |
| Reliability and operations | [24-reliability-ops.md](24-reliability-ops.md) | 4.5 / 10 | GraphRecursionError at max_rounds ≥ 9, no durable checkpoint |
| Completeness critic | [30-completeness-critic.md](30-completeness-critic.md) | n/a | What the nine roles missed; two bugs found only by reproduction |
| Remediation plan | [40-remediation-plan.md](40-remediation-plan.md) | n/a | Ordered fix list with file, diff size, and effort |

Dimensions covered (14): framework design, graph topology, state model, layering,
packaging, feature design, feature implementation, code quality, usage patterns,
user logic, security, testing, reliability and operations, documentation truth.

## The eight Criticals

1. **Default branch is empty.** `git ls-tree origin/main` returns `.gitignore` and `LICENSE`.
   The README clone URL (`README.md:112`) yields no product.
2. **Committed Firecrawl API key** in `.mcp.json:7`, pushed to origin in commit `ebc893e`.
   Rotate it.
3. **Two live Feishu app secrets** pasted into `docs/DEPLOYMENT.md:234-239` and `:297-302`.
   Rotate both apps.
4. **License is three things at once.** `LICENSE` is MPL-2.0; README, README_zh,
   pyproject, and CONTRIBUTING say MIT; `docs/DEPLOYMENT.md:376-378` says Apache 2.0.
5. **Feishu webhook authentication is skippable.** `webhook_server.py:87` checks the
   token only `if event.token:`; omit the field and any POST reaches `handle_command`
   or `request_interrupt`.
6. **Unauthenticated control plane feeds tool-enabled agents.** `/api/control/resume`
   injects arbitrary text that the next `claude -p --permission-mode auto` session
   reads with Bash, Write, and Edit available. Binds `0.0.0.0`.
7. **Docker image cannot run a debate.** No Claude CLI, `curl` healthcheck on an image
   without curl, `README.md` excluded by `.dockerignore` yet `COPY`'d, wrong Feishu
   env names, and a mount of a directory that does not exist.
8. **Non-editable install is broken.** `pyproject.toml:55` lists only the top-level
   package; a built wheel contains five files and `import agents_debate` fails on
   `agents_debate.core`.

## Bugs reproduced by running the code

| Bug | Reproduction | Result |
|---|---|---|
| Pause is a no-op | grep for `pause_event.clear` across the tree | zero hits; `wait_if_paused` returns at once |
| GraphRecursionError | real compiled graph, fake agents, no CLI | 3 agents × 10 rounds, 2 × 12, 6 × 20 all raise; 3 × 8 passes |
| Stage ladder eats rounds | same harness, 3 agents × 5 rounds, early stop off | 8 speeches instead of 15; A0 speaks twice, rounds 2, 3, 5 have one speaker |
| `pytest tests/` red | clean env, `claude` removed from PATH | `1 failed, 21 passed, 1 skipped` (ImportError on `AgentType`) |
| Wheel omits subpackages | `pip wheel . --no-deps` | 5 files, no `core/`, `nodes/`, `agents/` |
| Advertised lint gate fails | `ruff check agents_debate/` and `black --check` | 8 ruff errors, 2 files would reformat |

## Methodology

- **Phase A, scouting.** The reviewer of record mapped both branches, read the
  orchestrator, state, config, gateway, nodes, providers, GUI, server, tests, and
  docs, and produced fifteen leads for the fleet to confirm or refute.
- **Phase B, review.** Ten agents (five roles, five dimensions) ran in parallel on
  `final-version`, each capped at twelve findings with mandatory `file:line` and a
  verbatim quote. 117 raw findings, 66 unique after dedup.
- **Phase C, adversarial verification.** All 62 High/Critical findings were split
  into three clusters and re-checked by skeptics instructed to refute by default.
  57 confirmed, 5 downgraded (two Criticals to High for consistency; three test
  findings to Medium because one leg of each was wrong).
- **Phase D, completeness critic.** One agent audited the reviews for missed
  dimensions and README contradictions; it added five findings and flagged that
  the roles used mixed score scales.
- **Phase E, reproduction.** Pause, recursion limit, round advance, pytest, wheel
  build, and the lint gate were executed by the reviewer of record in a Python 3.11
  environment with `langgraph 1.0.5`.
- **Rejected leads.** Two claims did not survive: `@pytest.mark.skipif("not os.getenv(...)")`
  is a valid pytest string condition, not an always-skip; and the Feishu App ID in a
  screenshot is not a secret. Neither appears in the register.
- **Cost.** 14 agents, 3.05 M tokens, 506 tool calls, 29 minutes for Phases B–D.

## Score scale

All per-file scores in this review are normalised to **0–10**. Two reviewers
originally reported on a 0–100 scale (project manager 35, feature implementation
46); their files show both. The cross-role mean is **4.4 / 10**, which the
completeness critic judged consistent with the finding counts.

## Reading order for a fixer

1. [40-remediation-plan.md](40-remediation-plan.md) for the ordered fix list.
2. [22-security.md](22-security.md) before anything is exposed beyond localhost.
3. [24-reliability-ops.md](24-reliability-ops.md) for the two graph bugs that
   waste paid Claude sessions.
4. [14-user.md](14-user.md) to see the product the way a stranger does.

## Related

- Prior report: [`../code_quality_report_20260901.md`](../code_quality_report_20260901.md)
  (lint pass; its "20 passed, 1 skipped" is true only for the two hermetic files).
- Plan that produced this branch:
  [`../../plans/20260901_plan_completion_and_docs.md`](../../plans/20260901_plan_completion_and_docs.md).
- Sibling pattern this layout follows: `agents_memory/docs/review/2026-06-17-production-readiness/`.
- Closure records: [changelog](../../changelogs/2026-09-04-multi-role-repo-review.md) ·
  [lessons](../../learning/2026-09-04-review-lessons.md) · [issues](../../issues/README.md) ·
  [handoff](../../HANDOFF.md).
