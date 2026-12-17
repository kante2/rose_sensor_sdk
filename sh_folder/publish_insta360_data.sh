#!/usr/bin/env bash
# Standalone X5 camera, no navigation or LiDAR processes.
set -e
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
install_dir="$project_dir/build/insta360-install"
if [[ ! -f "$install_dir/local_setup.bash" || ! -x "$install_dir/insta360_x5_ros2/lib/insta360_x5_ros2/insta360_x5_node" ]]; then
    printf 'Build the X5 driver first: %s/sh_folder/build_insta360.sh\n' "$project_dir" >&2
    exit 1
fi
source /opt/ros/humble/setup.bash
source "$install_dir/local_setup.bash"
deps="$project_dir/build/insta360-deps/opt/ros/humble/lib"
if [[ -d "$deps" ]]; then
    export LD_LIBRARY_PATH="$deps:${LD_LIBRARY_PATH:-}"
fi
exec ros2 launch "$project_dir/src/launch/insta360_x5.launch.py" "$@"
