#!/usr/bin/env bash
# Run on the Humble Jetson host alongside the sensor publishers.
set -e
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
source /opt/ros/humble/setup.bash
if [[ ! -f ../build/livox-install/local_setup.bash ]]; then
    echo 'Build the host Livox messages with ../sh_folder/build_mid360.sh first.' >&2
    exit 1
fi
source ../build/livox-install/local_setup.bash
# Read only the plain KEY=value defaults used by the host viewer.
# Explicit shell settings take precedence, as in Docker Compose.
if [[ -f ../docker/.env ]]; then
    while IFS='=' read -r key value || [[ -n "$key" ]]; do
        case "$key" in
            JETSON_IP) JETSON_IP=${JETSON_IP-${value%$'\r'}} ;;
            CAMERA_TRANSPORT) export CAMERA_TRANSPORT=${CAMERA_TRANSPORT-${value%$'\r'}} ;;
            ROS_DOMAIN_ID) ROS_DOMAIN_ID=${ROS_DOMAIN_ID-${value%$'\r'}} ;;
        esac
    done < ../docker/.env
fi
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-1}" RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ROS_LOCALHOST_ONLY=0
if [[ -n "${JETSON_IP:-}" ]]; then
    export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface address=\"$JETSON_IP\"/></Interfaces></General></Domain></CycloneDDS>"
fi
cmake -S . -B ../build/rose-view -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$PWD/../build/rviz-install"
cmake --build ../build/rose-view
cmake --install ../build/rose-view
source ../build/rviz-install/share/rose_sensor_view/local_setup.bash
exec "$PWD/../src/rose_sensor_bringup/rviz/open.sh"
