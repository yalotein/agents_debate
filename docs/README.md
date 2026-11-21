# agents_debate Documentation

Documentation for the agents_debate multi-agent debate platform.

## User guides

| Document | Content |
|---|---|
| [Installation](installation.md) | Requirements, pip/Docker install, GUI launch, optional integrations |
| [Architecture](architecture.md) | Components, debate lifecycle, HITL and memory design |
| [API Reference](api.md) | Python API, configuration models, CLI, Feishu integration |
| [Deployment](DEPLOYMENT.md) | Local source path, package boundary, Docker limitation, and remote security contract |
| [Secrets](usage/secrets.md) | `secrets.env`: the template, the generator, the loader, gate tier 2 |

## Feature guides

| Document | Content |
|---|---|
| [agents_memory Integration](agents_memory_integration.md) | Shared memory across debates: setup, tuning, failure behavior |
| [Feishu Setup Guide](feishu_setup_guide.md) | Create Feishu apps, configure multi-bot debates |
| [Feishu Mention Guide](FEISHU_MENTION_GUIDE.md) | @mention interrupts and human-in-the-loop in Feishu |
| [Resource Citations](resource_citations.md) | How agents cite sources and how citations are stored |
| [引用来源与状态说明](resource_citations_zh.md) | 中文说明引用格式、URL 响应状态与 JSON 导出语义 |
| [How to Debate](../examples/HOW_TO_DEBATE.md) | Interactive CLI walkthrough |
| [English UI walkthrough](assets/demo-video/demo.en.mp4) | English interface and captions; real Codex CLI debate on the Kimi K3 in-house model evaluation case, through the result |
| [中文 UI 演示](assets/demo-video/demo.zh.mp4) | 中文界面与字幕；展示 Kimi K3 自研模型候选评估的真实 Codex CLI 辩论及结果 |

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
- [plans/](plans/README.md) — plans board; proposed: [2026-11-21 rescue and harden the three-layer system](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md) with its [target design](plans/2026-11-21-three-layer-rescue/design/README.md)
- [learning/](learning/README.md) — post-mortems and debugging notes
- [assets/](assets/README.md) — screenshots and the demo video
- [release_notes_v0.1.0.md](release_notes_v0.1.0.md) — notes for the 0.1.0 release
  - [2026-09-04 review lessons](learning/2026-09-04-review-lessons.md)
  - [2026-09-04 A scanner that carries the secret](learning/2026-09-04-a-scanner-that-carries-the-secret.md)
  - [2026-09-04 A docs-truth pass is a bug hunt](learning/2026-09-04-docs-truth-pass-finds-code-bugs.md)
  - [2026-09-04 Check the ref before you quote it](learning/2026-09-04-check-the-ref-before-you-quote-it.md)
- [changelogs/](changelogs/README.md) — dated change entries
- [issues/](issues/README.md) — open follow-ups with owners
- [HANDOFF.md](HANDOFF.md) — current state for the next person
