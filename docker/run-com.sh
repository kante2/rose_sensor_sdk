#!/usr/bin/env bash
# Scout on the COM laptop, MID-360 over Ethernet and Insta360 X5 over USB.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if (( $# )); then
    echo "Usage: ./docker/run-com.sh" >&2
    exit 2
fi

export JETSON_IP=192.168.1.51 ROS_DOMAIN_ID=1 ROSE_TF_MODE=pc
export CAMERA_TRANSPORT=compressed LIDAR_POINT_PERCENT=60
export ROSE_TF_POSE="$PWD/../../rose_navigation/autonomy_stack/calibration/profiles/scout_x5_mid360/pose.json"
if ! ip -4 route get 192.168.1.164 | grep -Eq 'dev enp3s0 .*src 192\.168\.1\.51( |$)'; then
    echo "Check MID-360 Ethernet. On this COM use: nmcli connection up Jetson-LAN ifname enp3s0" >&2
    exit 1
fi

shopt -s nullglob
cameras=(/dev/v4l/by-id/*Insta360_X5*-video-index0)
if (( ${#cameras[@]} != 1 )) || [[ ! -c ${cameras[0]} ]]; then
    echo "Connect one Insta360 X5 in USB Webcam mode. Check v4l2-ctl --list-devices." >&2
    exit 1
fi
X5_DEVICE=$(readlink -f "${cameras[0]}")
export X5_DEVICE

# The Livox driver reads its UDP destination separately from the DDS interface.
ROSE_SENSOR_CONFIG_DIR=$(mktemp -d /tmp/rose-com-sensors.XXXXXXXX)
export ROSE_SENSOR_CONFIG_DIR
cleanup_com_config() {
    rm -- "$ROSE_SENSOR_CONFIG_DIR"/{mid360.json,network.yaml,insta360_x5.yaml}
    rmdir -- "$ROSE_SENSOR_CONFIG_DIR"
}
trap cleanup_com_config EXIT
cp ../src/rose_sensor_bringup/config/{mid360.json,network.yaml,insta360_x5.yaml} "$ROSE_SENSOR_CONFIG_DIR/"
# The container drops all capabilities and must be able to traverse this mount.
chmod 755 "$ROSE_SENSOR_CONFIG_DIR"
chmod 644 "$ROSE_SENSOR_CONFIG_DIR"/*
python3 - "$ROSE_SENSOR_CONFIG_DIR/mid360.json" "$JETSON_IP" <<'PY'
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
config = json.loads(path.read_text())
host = config['MID360']['host_net_info']
for key in ('cmd_data_ip', 'push_msg_ip', 'point_data_ip', 'imu_data_ip'):
    host[key] = sys.argv[2]
path.write_text(json.dumps(config, indent=2) + '\n')
PY
echo "COM $JETSON_IP | X5 $X5_DEVICE | ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
./run.sh both
