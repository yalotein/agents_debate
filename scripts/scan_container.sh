#!/usr/bin/env bash
# Build the GUI image and fail on any HIGH or CRITICAL OS-package CVE.
# Local-gate step (this repo has no CI). Needs Docker; Trivy runs as a pinned
# container, so nothing is installed on the host. A missing Docker is a
# failure, not a skip.
set -euo pipefail
cd "$(dirname "$0")/.."

TRIVY_IMAGE="aquasec/trivy:0.76.0@sha256:2416d1f74045b57274df1a340eee6b510cacd73c66a6ccb8da092b117eb7d222"
TAG="${AD_SCAN_TAG:-agents-debate:scan}"

command -v docker >/dev/null || { echo "scan_container: docker not found" >&2; exit 1; }
docker build -q -t "$TAG" . >/dev/null
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v agents-debate-trivy-cache:/root/.cache \
  -v "$PWD/.trivyignore.yaml:/work/.trivyignore.yaml:ro" \
  "$TRIVY_IMAGE" image --skip-version-check --scanners vuln --pkg-types os \
  --severity HIGH,CRITICAL --ignorefile /work/.trivyignore.yaml \
  --exit-code 1 "$TAG"
