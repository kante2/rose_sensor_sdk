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
source "$project_dir/sh_folder/insta360_setup.bash"
exec ros2 launch "$project_dir/src/rose_sensor_bringup/launch/insta360_x5.launch.py" "$@"
