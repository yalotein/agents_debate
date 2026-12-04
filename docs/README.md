# agents_debate Documentation

Documentation for the agents_debate multi-agent debate platform.

## User guides

| Document | Content |
|---|---|
| [Installation](installation.md) | Requirements, the README's quick start step by step (agents_memory first, then `secrets.env`, provision and migrate), one debate in-process without the service, the web app, Docker |
| [User guide](user_guide.md) | For the people who use the product: sign in, teams, members, invites and access keys, create and follow a debate in the web app, take a human seat, read the result, publish to memory and start a follow-up, the Feishu page; then the same from the CLI, the HTTP API and MCP |
| [Architecture](architecture.md) | Components, debate lifecycle, people in the room and memory design |
| [API Reference](api.md) | Python API, configuration models, CLI, the debate API |
| [Deployment](DEPLOYMENT.md) | Local source path, the API and runner services, package boundary, Docker image, and remote security contract |
| [Secrets](usage/secrets.md) | `secrets.env`: the template, the generator, the loader, gate tier 2 |
| [Feishu bridge](usage/feishu-bridge.md) | `agents-debate bridge feishu`: one debate in one Feishu group, sender bindings, the inbound gate, the owner's live-group steps |
| [Live proof](usage/live-proof.md) | `scripts/live_proof.sh`: the acceptance proof of goal conditions 4 and 5 on a throwaway stack — two browsers on one debate with a local, a connected and a remote A2A seat, its result, a follow-up that recalls it, and the same debate from the CLI, the HTTP API and MCP; what each clause rests on in the evidence bundle, the exit codes, and the run without a debater login |

The three user-facing documents also have a Chinese mirror, kept in step with its English source (rule 4 in [`CLAUDE.md`](../CLAUDE.md); `tests/test_doc_mirrors.py` compares the headings, the fenced code and the relative links of each pair):

| Chinese mirror | Mirror of |
|---|---|
| [中文 README](../README_zh.md) | [README.md](../README.md) |
| [安装指南](installation_zh.md) | [Installation](installation.md) |
| [用户指南](user_guide_zh.md) | [User guide](user_guide.md) |

The one other Chinese document is [引用来源与状态说明](resource_citations_zh.md), listed under Feature guides: an older note of its own, not a mirror.

## Feature guides

| Document | Content |
|---|---|
| [agents_memory Integration](agents_memory_integration.md) | Memory through agents_memory's HTTP front door: the seven tools, the handshake, errors |
| [Resource Citations](resource_citations.md) | How agents cite sources and how citations are stored |
| [引用来源与状态说明](resource_citations_zh.md) | 中文说明引用格式、URL 响应状态与 JSON 导出语义 |
| [How to Debate](../examples/HOW_TO_DEBATE.md) | `agents-debate run` and the Python API |

## Product review

| Document | Content |
|---|---|
| [New-user experience review](user_experience_review_for_new_users.md) | Product observations and proposed improvements; proposals are not a feature-completion checklist |

## Design & process

- [review/](review/README.md) — code and repository reviews
  - [2026-11-21 three-layer review](review/2026-11-21-three-layer-review/README.md) — agents_debate PR #2 and agents_memory v0.3.1 against the purpose; 17 roles, 48 root causes, twelve results measured by running the code
  - [2026-10-04 multi-role re-review](review/2026-10-04-multi-role-repo-review/README.md) — ten seats, re-checks the 2026-09-04 fixes, reproduced findings, remediation waves
  - [2026-09-04 multi-role repository review](review/2026-09-04-multi-role-repo-review/README.md) — five roles, ten dimensions, verified findings, remediation plan
  - [2026-09-01 code quality report](review/code_quality_report_20260901.md) — lint/format cleanup report
- [plans/](plans/README.md) — plans board; in progress, every plan row done and the owner's items open: [2026-11-21 rescue and harden the three-layer system](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md) with its [target design](plans/2026-11-21-three-layer-rescue/design/README.md)
- [learning/](learning/README.md) — post-mortems and debugging notes
  - [2026-09-04 review lessons](learning/2026-09-04-review-lessons.md)
  - [2026-09-04 A scanner that carries the secret](learning/2026-09-04-a-scanner-that-carries-the-secret.md)
  - [2026-09-04 A docs-truth pass is a bug hunt](learning/2026-09-04-docs-truth-pass-finds-code-bugs.md)
  - [2026-09-04 Check the ref before you quote it](learning/2026-09-04-check-the-ref-before-you-quote-it.md)
  - [2026-10-05 Close review gaps lessons](learning/2026-10-05-close-review-gaps-lessons.md)
  - [2026-11-22 Parallel lanes and the local gate](learning/2026-11-22-parallel-lanes-and-the-local-gate.md)
  - [2026-11-30 Notes waves and what they taught](learning/2026-11-30-notes-waves-and-what-they-taught.md)
  - [2026-12-04 What releasing 0.2.0 taught](learning/2026-12-04-what-releasing-0.2.0-taught.md)
- [release_notes_v0.2.0.md](release_notes_v0.2.0.md) — notes for the 0.2.0 release of 2026-12-04: what a person can do now, how to try it, what is inside, upgrading from 0.1.0, and the open items
- [release_notes_v0.1.0.md](release_notes_v0.1.0.md) — notes for the 0.1.0 release
- [changelogs/](changelogs/README.md) — dated change entries
- [issues/](issues/README.md) — open follow-ups with owners
- [HANDOFF.md](HANDOFF.md) — current state for the next person
