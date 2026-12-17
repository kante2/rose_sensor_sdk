#!/usr/bin/env bash
set -e
source /opt/ros/jazzy/setup.bash
source /sensor/install/local_setup.bash

case "${1:-}" in
    self-test)
        export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces></General></Domain></CycloneDDS>'
        exec python3 /sensor/tests/check_insta360_stream.py
        ;;
    --show-args)
        exec ros2 launch rose_sensor_bringup navigation_sensors.launch.py --show-args
        ;;
    lidar|both|camera) ;;
    *) echo 'Expected lidar, both, camera, self-test or --show-args' >&2; exit 2 ;;
esac

: "${JETSON_IP:?Set JETSON_IP to the Jetson IPv4 address facing the navigation PC}"
python3 - "$JETSON_IP" <<'PY'
from ipaddress import IPv4Address
import socket
import sys

try:
    address = IPv4Address(sys.argv[1])
    if address.is_unspecified or address.is_multicast:
        raise ValueError("expected a local unicast IP")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((str(address), 0))
except (ValueError, OSError) as exc:
    sys.exit(f"Invalid JETSON_IP {sys.argv[1]!r} ({exc}). Check 'ip -br -4 addr' on the Jetson.")
PY

args=("domain_id:=$ROS_DOMAIN_ID")
if [[ "$1" != lidar ]]; then
    args+=("camera_transport:=${CAMERA_TRANSPORT:-compressed}")
fi
if [[ "$1" == camera ]]; then
    export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface address=\"$JETSON_IP\"/></Interfaces></General></Domain></CycloneDDS>"
    exec ros2 launch rose_sensor_bringup insta360_x5.launch.py "${args[@]}" device:=/dev/video0
fi
if [[ "$1" == both ]]; then
    args+=(start_camera:=true camera_device:=/dev/video0)
fi
exec ros2 launch rose_sensor_bringup navigation_sensors.launch.py "local_ip:=$JETSON_IP" "${args[@]}"
