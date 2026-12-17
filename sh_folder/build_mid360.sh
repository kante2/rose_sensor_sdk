#!/usr/bin/env bash
# Build the navigation sensor driver independently of the camera and motor SDKs.
set -e
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source /opt/ros/humble/setup.bash

deps="$PWD/build/livox-deps/opt/ros/humble"
if [[ -d "$deps" ]]; then
    export CMAKE_PREFIX_PATH="$deps:${CMAKE_PREFIX_PATH:-}"
fi
export CMAKE_BUILD_PARALLEL_LEVEL="${CMAKE_BUILD_PARALLEL_LEVEL:-3}"
export MAKEFLAGS="${MAKEFLAGS:--j$CMAKE_BUILD_PARALLEL_LEVEL}"
colcon --log-base build/livox-log build --base-paths src/livox_ros_driver2 \
    --build-base build/livox-build --install-base build/livox-install \
    --packages-select livox_ros_driver2 --cmake-args -DBUILD_TESTING=OFF
