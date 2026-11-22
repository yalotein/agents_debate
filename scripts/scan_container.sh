#!/usr/bin/env bash
# Build the API and the runner image and fail on any HIGH or CRITICAL OS-package CVE.
# The API image copies web/dist: build the web app first (the gate's web step does).
# Local-gate step (this repo has no CI). Needs Docker; Trivy runs as a pinned
# container, so nothing is installed on the host. A missing Docker is a
# failure, not a skip.
set -euo pipefail
cd "$(dirname "$0")/.."

TRIVY_IMAGE="aquasec/trivy:0.76.0@sha256:2416d1f74045b57274df1a340eee6b510cacd73c66a6ccb8da092b117eb7d222"
# One tag per checkout: worktrees gating at once must not scan each other's build.
TAG="${AD_SCAN_TAG:-agents-debate:scan-$(basename "$PWD" | tr -c 'a-zA-Z0-9_.-\n' '-')}"

command -v docker >/dev/null || { echo "scan_container: docker not found" >&2; exit 1; }

# scan TARGET TAG: build one target of the Dockerfile under TAG and scan it.
scan() {
  local old new
  old=$(docker image inspect -f '{{.Id}}' "$2" 2>/dev/null || true)
  docker build -q --target "$1" -t "$2" . >/dev/null
  new=$(docker image inspect -f '{{.Id}}' "$2")
  # The build this one replaced is left untagged (about 1 GB); drop it so runs do not fill the disk.
  if [ -n "$old" ] && [ "$old" != "$new" ]; then docker image rm "$old" >/dev/null 2>&1 || true; fi
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v agents-debate-trivy-cache:/root/.cache \
    -v "$PWD/.trivyignore.yaml:/work/.trivyignore.yaml:ro" \
    "$TRIVY_IMAGE" image --skip-version-check --scanners vuln --pkg-types os \
    --severity HIGH,CRITICAL --ignorefile /work/.trivyignore.yaml \
    --exit-code 1 "$2"
}

scan api "$TAG"
# The runner image (Claude Code CLI inside); tests/runner/test_runner_image.py runs this tag.
scan runner "$TAG-runner"
