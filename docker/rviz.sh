#!/usr/bin/env bash
# Run as the desktop user through Linux's abstract X11 socket on the host network.
set -eu
: "${DISPLAY:?Run this from the Jetson graphical desktop}"
exec docker exec --user "$(id -u):$(id -g)" -e DISPLAY="$DISPLAY" rose-sensors /sensor/src/rose_sensor_view/jazzy.sh
