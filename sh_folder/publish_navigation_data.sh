#!/usr/bin/env bash
# Go2 and Scout share the same MID-360 inputs for rose_navigation.
set -e
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$script_dir/launch_livox.bash" navigation_sensors.launch.py "$@"
