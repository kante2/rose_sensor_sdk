#!/usr/bin/env bash
set -e
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p build
touch build/COLCON_IGNORE

build_lidar() (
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
)

build_camera() (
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
)

build_bridge() (
    source /opt/ros/humble/setup.bash
    export CMAKE_BUILD_PARALLEL_LEVEL="${CMAKE_BUILD_PARALLEL_LEVEL:-2}"
    export MAKEFLAGS="${MAKEFLAGS:--j$CMAKE_BUILD_PARALLEL_LEVEL}"
    colcon --log-base build/ros-log build --base-paths src/unitree_go src/rose_go2_bridge \
        --build-base build/ros-build --install-base build/ros-install \
        --packages-up-to rose_go2_bridge --cmake-args -DBUILD_TESTING=OFF
)

build_go2() {
    cmake -S third_party/unitree_sdk2 -B build/unitree-sdk2-build \
        -DBUILD_EXAMPLES=OFF -DCMAKE_INSTALL_PREFIX="$PWD/build/sdk2-install"
    cmake --install build/unitree-sdk2-build
    cmake -S src/rose_go2_receiver -B build/go2-build \
        -Dunitree_sdk2_DIR="$PWD/build/sdk2-install/lib/cmake/unitree_sdk2" \
        -DCMAKE_RUNTIME_OUTPUT_DIRECTORY="$PWD/build"
    cmake --build build/go2-build
}

case "${1:-}" in
    lidar) build_lidar ;;
    camera) build_camera ;;
    go2) build_go2 ;;
    bridge) build_bridge ;;
    all)
        build_lidar
        build_camera
        build_go2
        build_bridge ;;
    *) echo 'Usage: scripts/build.sh {lidar|camera|go2|bridge|all}' >&2; exit 2 ;;
esac
