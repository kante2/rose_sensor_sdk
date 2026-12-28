#!/usr/bin/env bash
# Overlay incoming X5 and MID-360 data without starting any drivers.
set -e
cd -- "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
# Robot calibration uses CMU's registered scans on the navigation PC.
# With no robot argument this remains the independent raw sensor preview.
case "${1:-}" in
    go2|scout)
        robot=$1
        shift
        exec ../rose_navigation/autonomy_stack/jetson/docker.sh calibrate "$robot" extrinsic "$@" ;;
    ""|--*) ;;
    *) echo 'Usage: ./overlay.sh [go2|scout --xyz X Y Z]' >&2; exit 2 ;;
esac
source ./source.sh
deps="$PWD/build/livox-deps/opt/ros/humble"
if [[ -d "$deps" ]]; then
    export CMAKE_PREFIX_PATH="$deps:${CMAKE_PREFIX_PATH:-}"
    export LD_LIBRARY_PATH="$deps/lib:${LD_LIBRARY_PATH:-}"
fi
build_dir="$PWD/build/rose-sensor-view"
mkdir -p "$build_dir"
touch build/COLCON_IGNORE
cmake -S src/rose_sensor_view -B "$build_dir" -DROSE_HOST_DISPLAYS=ON \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/build/rviz-install" > "$build_dir/configure.log"
cmake --build "$build_dir" --target rose_overlay --parallel "${BUILD_JOBS:-2}"
if [[ ${1:-} == --build-only ]]; then exit 0; fi
: "${DISPLAY:?Run this command in a desktop terminal.}"
exec "$build_dir/rose_overlay" "$@"
