# scripts

Repository scripts: the local gate, its pre-push hook and the scanners it runs.

| Path | What it is |
| --- | --- |
| [gate_local.sh](gate_local.sh) | The local gate, tier 1 (no services): tests, ruff, black, mypy, the three secret-scan modes, dependency and container audit, wheel build. Prints `SKIPPED: <step>` for a missing tool; a skip is not a pass |
| [hooks/pre-push](hooks/pre-push) | Runs the gate before each push. Install: `git config core.hooksPath scripts/hooks` |
| [scan_secrets.py](scan_secrets.py) | Fails on credential-shaped strings in tracked files, candidate paths (`--candidate`), Git history (`--history`, minus the reviewed rows in [`config/secrets-history-allow.txt`](../config/secrets-history-allow.txt)) or release archives (`--artifacts`) |
| [scan_container.sh](scan_container.sh) | Builds the GUI image and fails on any HIGH or CRITICAL OS CVE (pinned Trivy in Docker, honours `.trivyignore.yaml`) |
