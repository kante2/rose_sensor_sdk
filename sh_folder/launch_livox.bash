#!/usr/bin/env bash
set -e

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
launch_file="${1:?Missing Livox launch file}"
shift
livox_setup="$project_dir/build/livox-install/local_setup.bash"
livox_node="$project_dir/build/livox-install/livox_ros_driver2/lib/livox_ros_driver2/livox_ros_driver2_node"
if [[ ! -f "$livox_setup" || ! -x "$livox_node" ]]; then
    printf 'Build livox_ros_driver2 first with %s/sh_folder/build_mid360.sh\n' "$project_dir" >&2
    exit 1
fi

source /opt/ros/humble/setup.bash
source "$livox_setup"
if [[ "$launch_file" == navigation_sensors.launch.py && -f "$project_dir/build/insta360-install/local_setup.bash" ]]; then
    source "$project_dir/sh_folder/insta360_setup.bash"
fi
exec ros2 launch "$project_dir/src/rose_sensor_bringup/launch/$launch_file" "$@"
