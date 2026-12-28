#!/usr/bin/env bash
# Host (Humble) launcher. Keep legacy collection topics distinct from navigation.
set -e
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
launch_dir="$project_dir/src/rose_sensor_bringup/launch"
mode=${1:-}
if (( $# )); then shift; fi

case "$mode" in
    lidar) launch=navigation_sensors ;;
    all)
        launch=navigation_sensors
        set -- start_camera:=true start_go2:=true "$@" ;;
    both) launch=navigation_sensors; set -- start_camera:=true "$@" ;;
    camera) launch=insta360_x5 ;;
    go2) launch=go2_lowstate ;;
    bridge)
        source /opt/ros/humble/setup.bash
        if [[ -f "$project_dir/build/ros-install/unitree_go/share/unitree_go/local_setup.bash" ]]; then
            source "$project_dir/build/ros-install/local_setup.bash"
        elif [[ -f "$HOME/unitree_ros2/cyclonedds_ws/install/local_setup.bash" ]]; then
            source "$HOME/unitree_ros2/cyclonedds_ws/install/local_setup.bash"
        else
            echo 'Build the Go2 messages first with ./scripts/build.sh bridge' >&2
            exit 1
        fi
        export PYTHONPATH="$project_dir/src/rose_go2_bridge:${PYTHONPATH:-}"
        export ROSE_NETWORK_CONFIG="${ROSE_NETWORK_CONFIG:-$project_dir/src/rose_sensor_bringup/config/network.yaml}"
        exec /usr/bin/python3 "$project_dir/src/rose_go2_bridge/scripts/lowstate" "$@" ;;
    go2-lidar) launch=go2_mid360 ;;
    collection) launch=mid360 ;;
    collection-wifi) launch=mid360; set -- wifi:=true "$@" ;;
    *) echo 'Usage: scripts/run.sh {lidar|both|all|camera|go2|bridge|go2-lidar|collection|collection-wifi} [launch args...]' >&2; exit 2 ;;
esac

source "$project_dir/scripts/guard_sensors.sh" "$mode"
source /opt/ros/humble/setup.bash
if [[ "$mode" == all ]]; then
    if [[ ! -x "$project_dir/build/ros-install/rose_go2_bridge/lib/rose_go2_bridge/lowstate" ]]; then
        echo 'Build the Go2 bridge first with ./scripts/build.sh bridge' >&2
        exit 1
    fi
    source "$project_dir/build/ros-install/local_setup.bash"
fi
if [[ "$mode" != camera && "$mode" != go2 ]]; then
    install="$project_dir/build/livox-install"
    if [[ ! -f "$install/local_setup.bash" || ! -x "$install/livox_ros_driver2/lib/livox_ros_driver2/livox_ros_driver2_node" ]]; then
        echo 'Build the LiDAR driver first with ./scripts/build.sh lidar' >&2
        exit 1
    fi
    source "$install/local_setup.bash"
fi
if [[ "$launch" == navigation_sensors || "$mode" == camera ]]; then
    install="$project_dir/build/insta360-install"
    if [[ -f "$install/local_setup.bash" && -x "$install/insta360_x5_ros2/lib/insta360_x5_ros2/insta360_x5_node" ]]; then
        source "$project_dir/sh_folder/insta360_setup.bash"
    elif [[ "$mode" == camera || "$mode" == both || "$mode" == all ]]; then
        echo 'Build the camera driver first with ./scripts/build.sh camera' >&2
        exit 1
    fi
fi
exec ros2 launch "$launch_dir/$launch.launch.py" "$@"
