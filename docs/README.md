# agents_debate Documentation

Documentation for the agents_debate multi-agent debate platform.

## User guides

| Document | Content |
|---|---|
| [Installation](installation.md) | Requirements, pip/Docker install, GUI launch, optional integrations |
| [Architecture](architecture.md) | Components, debate lifecycle, HITL and memory design |
| [API Reference](api.md) | Python API, configuration models, CLI, Feishu integration |
| [Deployment](DEPLOYMENT.md) | Docker / pip deployment options |

## Feature guides

| Document | Content |
|---|---|
| [agents_memory Integration](agents_memory_integration.md) | Shared memory across debates: setup, tuning, failure behavior |
| [Feishu Setup Guide](feishu_setup_guide.md) | Create Feishu apps, configure multi-bot debates |
| [Feishu Mention Guide](FEISHU_MENTION_GUIDE.md) | @mention interrupts and human-in-the-loop in Feishu |
| [Resource Citations](resource_citations.md) | How agents cite sources and how citations are stored |
| [How to Debate](../examples/HOW_TO_DEBATE.md) | Interactive CLI walkthrough |

## Design & process

- [architecture/overview.md](architecture/overview.md) — original architecture overview (superseded by [architecture.md](architecture.md))
- [review/code_quality_report_20260901.md](review/code_quality_report_20260901.md) — lint/format cleanup report
- [plans/](plans/) — development plans and progress notes
- [learning/](learning/) — post-mortems and debugging notes
