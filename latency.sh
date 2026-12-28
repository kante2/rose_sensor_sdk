#!/usr/bin/env bash
# Compatibility entry point on the navigation PC. Start mode:=sensors first.
set -e
cd "$(dirname "$(realpath "${BASH_SOURCE[0]}")")"
robot=${1:?Usage: ./latency.sh go2|scout [--seconds 30] [--save]}
shift
exec ../rose_navigation/autonomy_stack/jetson/docker.sh calibrate "$robot" latency "$@"
