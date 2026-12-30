#!/usr/bin/env bash
# Jetson / ROS 2 Humble: view existing publishers, without starting sensor drivers.
set -e
cd -- "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    echo 'Usage: ./rviz.sh [--no-go2|--imu-frames] [rviz2 options]'
    echo 'Set CAMERA_TRANSPORT=raw for an uncompressed-only camera.'
    exit 0
fi
: "${DISPLAY:?Run ./rviz.sh in a Jetson desktop terminal.}"
source ./source.sh
if [[ ${1:-} == --imu-frames ]]; then
    shift
    /usr/bin/python3 scripts/imu_frames.py &
    labels=$!
    trap 'kill -TERM "$labels" 2>/dev/null || true; wait "$labels" || true' EXIT
    rviz2 -d "$PWD/src/rose_sensor_bringup/rviz/imu_frames.rviz" "$@"
    exit 0
fi
if [[ ! -f build/livox-install/local_setup.bash ]]; then
    echo 'Build the Livox messages with ./scripts/build.sh lidar first.' >&2
    exit 1
fi
show_go2=true
if [[ ${1:-} == --no-go2 ]]; then
    show_go2=false
    shift
fi

# Keep a separate host build so the Docker display has no Unitree dependency.
prefix="$PWD/build/rviz-install"
build_dir="$PWD/build/rose-sensor-view"
mkdir -p "$build_dir"
touch build/COLCON_IGNORE
cmake -S src/rose_sensor_view -B "$build_dir" -DROSE_HOST_DISPLAYS=ON \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$prefix" > "$build_dir/configure.log"
cmake --build "$build_dir" --parallel "${BUILD_JOBS:-2}"
cmake --install "$build_dir" > "$build_dir/install.log"
source "$prefix/share/rose_sensor_view/local_setup.bash"

index="$prefix/share/ament_index/resource_index/rviz_common__pluginlib__plugin/rose_sensor_view"
if [[ "$show_go2" == true ]] && ! grep -q '/go2.xml' "$index"; then
    echo 'Go2 panel unavailable. Run ./scripts/build.sh bridge to enable it.' >&2
    show_go2=false
fi

config="$build_dir/rose-sensors.rviz"
/usr/bin/python3 - "$config" "$show_go2" "${CAMERA_TRANSPORT:-compressed}" <<'PY'
from pathlib import Path
import sys

import yaml

config = yaml.safe_load(Path("src/rose_sensor_bringup/rviz/sensors.rviz").read_text())
displays = config["Visualization Manager"]["Displays"]
camera = next(item for item in displays if item["Name"] == "Insta360 X5")
if sys.argv[3] == "raw":
    camera["Topic"]["Value"] = "/camera/image"
else:
    camera["Class"] = "rose_sensor_view/X5"
if sys.argv[2] == "true":
    displays.append({
        "Class": "rose_sensor_view/Go2", "Name": "Go2 LowState", "Enabled": True, "Value": True,
        "Topic": {"Value": "/go2/lowstate", "Reliability Policy": "Best Effort", "Depth": 2},
    })
Path(sys.argv[1]).write_text(yaml.safe_dump(config, sort_keys=False))
PY
exec rviz2 -d "$config" "$@" --ros-args -r __node:=rose_sensor_rviz
