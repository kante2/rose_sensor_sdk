#!/usr/bin/env bash
set -e
case "${1:-}" in
    navigation_sensors.launch.py) mode=lidar ;;
    go2_mid360.launch.py) mode=go2-lidar ;;
    mid360.launch.py) mode=collection ;;
    *) echo 'Expected a MID-360 launch file' >&2; exit 2 ;;
esac
shift
exec "$(dirname -- "${BASH_SOURCE[0]}")/../scripts/run.sh" "$mode" "$@"
