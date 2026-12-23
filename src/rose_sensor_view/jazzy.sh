#!/usr/bin/env bash
set -e
: "${DISPLAY:?Set DISPLAY or launch ./docker/rviz.sh on the Jetson desktop}"
if [[ ! -w "${HOME:-}" ]]; then
    export HOME="/tmp/rose-rviz-$(id -u)"
    mkdir -p -m 700 "$HOME"
fi
source /opt/ros/jazzy/setup.bash
source /sensor/install/local_setup.bash
export QT_X11_NO_MITSHM=1 LIBGL_ALWAYS_SOFTWARE=1
export LP_NUM_THREADS=2
if [[ -n "${JETSON_IP:-}" ]]; then
    export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface address=\"$JETSON_IP\"/></Interfaces></General></Domain></CycloneDDS>"
fi
source /sensor/rviz-install/share/rose_sensor_view/local_setup.bash
exec "$(ros2 pkg prefix --share rose_sensor_bringup)/rviz/open.sh" --ros-args -r __node:=rviz_jazzy
