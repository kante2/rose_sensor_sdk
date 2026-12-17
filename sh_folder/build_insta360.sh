#!/usr/bin/env bash
# Build the X5 package independently of the Livox and Unitree workspaces.
set -e
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source /opt/ros/humble/setup.bash

# Also support unpacked development packages on PCs without sudo.
deps="$PWD/build/insta360-deps"
if [[ -d "$deps" ]]; then
    export PKG_CONFIG_PATH="$deps/usr/lib/$(gcc -print-multiarch)/pkgconfig:${PKG_CONFIG_PATH:-}"
    export CMAKE_PREFIX_PATH="$deps/opt/ros/humble:${CMAKE_PREFIX_PATH:-}"
fi
colcon --log-base build/insta360-log build --base-paths src/insta360_x5_ros2 \
    --build-base build/insta360-build --install-base build/insta360-install \
    --packages-select insta360_x5_ros2 --cmake-args -DCMAKE_BUILD_TYPE=Release
