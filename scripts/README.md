# scripts

Repository scripts: the local gate, its pre-push hook and the scanners it runs.

| Path | What it is |
| --- | --- |
| [gate_contract.sh](gate_contract.sh) | The memory contract test alone (`tests/contract/test_memory_front_door.py`) with the tier-2 setup, for agents_memory's gate (its step `ad-contract`), so both repos' gates run the same file. `AD_GATE_AM_ROOT` and `AD_GATE_PG_PORT` as for tier 2; a skip exits 1 |
| [gate_local.sh](gate_local.sh) | The local gate. Tier 1 (default, no services): tests, ruff, black, mypy, the three secret-scan modes, dependency and container audit, wheel build. `--tier 2` adds step `tier2` from [gate_tier2.sh](gate_tier2.sh): a throwaway Postgres container and the agents_memory platform on loopback, then the tests marked `tier2`. Prints `SKIPPED: <step or key name>` for a missing tool, runtime or checkout; a skip is not a pass |
| [gen_secrets.sh](gen_secrets.sh), [secrets.sh](secrets.sh) | Make and load the host's `secrets.env` from [`config/secrets.env.example`](../config/secrets.env.example); see [docs/usage/secrets.md](../docs/usage/secrets.md) |
| [hooks/pre-push](hooks/pre-push) | Runs the gate before each push. Install: `git config core.hooksPath scripts/hooks` |
| [scan_secrets.py](scan_secrets.py) | Fails on credential-shaped strings in tracked files, candidate paths (`--candidate`), Git history (`--history`, minus the reviewed rows in [`config/secrets-history-allow.txt`](../config/secrets-history-allow.txt)) or release archives (`--artifacts`) |
| [scan_container.sh](scan_container.sh) | Builds and scans both the `api` (web app built first) and `runner` (pinned Claude Code CLI from npmjs) targets, failing on any HIGH or CRITICAL OS CVE (pinned Trivy in Docker, honours `.trivyignore.yaml`) |
