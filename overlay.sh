#!/usr/bin/env bash
# Overlay incoming X5 and MID-360 data without starting any drivers.
set -e
cd -- "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
source ./source.sh
build_dir="$PWD/build/rose-sensor-view"
mkdir -p "$build_dir"
touch build/COLCON_IGNORE
cmake -S src/rose_sensor_view -B "$build_dir" -DROSE_HOST_DISPLAYS=ON \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/build/rviz-install" > "$build_dir/configure.log"
cmake --build "$build_dir" --target rose_overlay --parallel "${BUILD_JOBS:-2}"
if [[ ${1:-} == --build-only ]]; then exit 0; fi
: "${DISPLAY:?Run this command in a Jetson desktop terminal.}"
exec "$build_dir/rose_overlay" "$@"
