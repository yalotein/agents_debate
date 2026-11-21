# workflows

Continuous integration workflow, kept for reference. It is not a gate: the owner
ruled on 2026-11-21 that this repo uses no CI. The gate is
[`scripts/gate_local.sh`](../../scripts/gate_local.sh), run by the pre-push hook
(see [CONTRIBUTING.md](../../CONTRIBUTING.md)); it runs the same steps.

| Path | What it is |
| --- | --- |
| [ci.yml](ci.yml) | Runs Python tests, packaging, dependency/container/security scans on supported branches, pull requests, manual runs, and `v*` tags. |
