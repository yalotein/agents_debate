# scripts

Repository scripts. The secret scanner lives here.

| Path | What it is |
| --- | --- |
| [scan_secrets.py](scan_secrets.py) | File |
| [scan_container.sh](scan_container.sh) | Builds the GUI image and fails on any HIGH or CRITICAL OS CVE (pinned Trivy in Docker, honours `.trivyignore.yaml`) |
