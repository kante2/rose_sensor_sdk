#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
key=$(sha256sum Dockerfile | cut -d" " -f1)
exec docker compose -f docker-compose.yml build --build-arg "ROSE_SDK_FINGERPRINT=$key" "$@" sensors
