#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

usage() {
    echo "Usage: ./docker/run.sh {self-test|lidar|camera|both}"
    echo "Set JETSON_IP for hardware runs and X5_DEVICE for camera or both."
}

if (( $# != 1 )); then
    usage >&2
    exit 2
fi
compose=(docker compose -f docker-compose.yml)
case "$1" in
    self-test) exec "${compose[@]}" run --rm --pull never self-test ;;
    lidar) ;;
    camera|both) compose+=(-f camera.yml) ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
esac
exec "${compose[@]}" run --rm --pull never --name rose-sensors sensors "$1"
