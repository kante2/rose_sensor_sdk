#!/usr/bin/env bash
set -e
source /opt/ros/jazzy/setup.bash
cd /sensor
packages=(src/{livox_ros_driver2,insta360_x5_ros2,unitree_go,rose_go2_bridge,rose_sensor_bringup,rose_sensor_view})

# Config files are bind-mounted over the installed defaults at runtime.
source_key() (
    set -eo pipefail
    export LC_ALL=C
    find "${packages[@]}" third_party/Livox-SDK2 -type f \
        ! -path '*/__pycache__/*' ! -name '*.pyc' ! -path 'src/rose_sensor_bringup/config/*' \
        -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1
)
key=$(source_key)
if [[ "${1:-}" == compile ]]; then
    [[ "$BUILD_JOBS" =~ ^[1-9][0-9]*$ ]] || { echo 'BUILD_JOBS must be positive' >&2; exit 2; }
    export CMAKE_BUILD_PARALLEL_LEVEL="$BUILD_JOBS" MAKEFLAGS="-j$BUILD_JOBS"
    rm -f install/.rose-source
    # HUMBLE_ROS selects rosidl_get_typesupport_target in the bundled Livox CMake.
    colcon build --executor sequential --base-paths "${packages[@]}" \
        --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
        -DCMAKE_CXX_STANDARD=17 -DHUMBLE_ROS=humble -DUNITREE_CONNEXT_IDL=OFF \
        "-DCMAKE_CXX_FLAGS=-include cstdint"
    source install/local_setup.bash
    ros2 launch rose_sensor_bringup navigation_sensors.launch.py --show-args >/dev/null
    [[ "$key" == "$(source_key)" ]] || { echo 'Source changed during compilation. Re-run ./docker/compile.sh.' >&2; exit 1; }
    echo "$key" > install/.rose-source
    exit 0
fi
if [[ ! -f install/.rose-source || "$key" != "$(cat install/.rose-source)" ]]; then
    echo 'SDK sources changed or not compiled. Run ./docker/compile.sh.' >&2
    exit 1
fi
source /sensor/install/local_setup.bash

case "${1:-}" in
    self-test)
        export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces></General></Domain></CycloneDDS>'
        python3 /sensor/tests/check_insta360_stream.py
        exec python3 /sensor/tests/check_go2_bridge.py
        ;;
    --show-args)
        exec ros2 launch rose_sensor_bringup navigation_sensors.launch.py --show-args
        ;;
    lidar|both|camera|go2|all) ;;
    *) echo 'Expected lidar, both, camera, go2, all, self-test or --show-args' >&2; exit 2 ;;
esac

: "${JETSON_IP:?Set JETSON_IP to the Jetson IPv4 address facing the navigation PC}"
export ROSE_NETWORK_CONFIG=/sensor/install/rose_sensor_bringup/share/rose_sensor_bringup/config/network.yaml
if [[ "$1" == all || "$1" == go2 ]]; then
    if [[ -z "${GO2_IP:-}" ]]; then
        GO2_IP=$(python3 -c 'import os, yaml; print(yaml.safe_load(open(os.environ["ROSE_NETWORK_CONFIG"]))["go2_ip"])')
    fi
fi
python3 - "$1" "${GO2_IP:-}" <<'PY'
from ipaddress import IPv4Address
import os
import socket
import sys

go2 = sys.argv[1] in ('go2', 'all')
try:
    domain = int(os.environ['ROS_DOMAIN_ID'])
    if not 0 <= domain <= 232:
        raise ValueError('expected 0..232')
    if go2 and domain == 0:
        raise ValueError('Go2 reserves domain 0 for wired traffic')
except ValueError as exc:
    sys.exit(f'Invalid ROS_DOMAIN_ID: {exc}')
addresses = {'JETSON_IP': os.environ['JETSON_IP']}
if go2:
    addresses['GO2_IP'] = sys.argv[2]
for name, value in addresses.items():
    try:
        address = IPv4Address(value)
        if address.is_unspecified or address.is_multicast:
            raise ValueError('expected a local unicast IP')
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((str(address), 0))
    except (ValueError, OSError) as exc:
        sys.exit(f"Invalid {name} {value}: {exc}. Check 'ip -br -4 addr' on the Jetson.")
PY

args=("domain_id:=$ROS_DOMAIN_ID")
case "$1" in
    go2)
        exec ros2 run rose_go2_bridge lowstate publish --navigation-domain "$ROS_DOMAIN_ID" \
            --local-ip "$JETSON_IP" --go2-ip "$GO2_IP" ;;
    all) args+=(start_go2:=true "go2_ip:=$GO2_IP") ;;
esac
if [[ "$1" != lidar ]]; then
    args+=("camera_transport:=${CAMERA_TRANSPORT:-compressed}")
    if [[ "$1" == camera ]]; then
        export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface address=\"$JETSON_IP\"/></Interfaces></General></Domain></CycloneDDS>"
        exec ros2 launch rose_sensor_bringup insta360_x5.launch.py "${args[@]}" device:=/dev/video0
    fi
    args+=(start_camera:=true camera_device:=/dev/video0)
fi
exec ros2 launch rose_sensor_bringup navigation_sensors.launch.py "local_ip:=$JETSON_IP" "${args[@]}"
