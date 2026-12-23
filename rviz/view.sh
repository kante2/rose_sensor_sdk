#!/usr/bin/env bash
# Run on the Humble Jetson host alongside the sensor publishers.
set -e
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# Read only the plain KEY=value defaults used by the host viewer.
# Explicit shell settings take precedence, as in Docker Compose.
if [[ -f ../docker/.env ]]; then
    while IFS='=' read -r key value || [[ -n "$key" ]]; do
        case "$key" in
            JETSON_IP) export JETSON_IP=${JETSON_IP-${value%$'\r'}} ;;
            CAMERA_TRANSPORT) export CAMERA_TRANSPORT=${CAMERA_TRANSPORT-${value%$'\r'}} ;;
            ROS_DOMAIN_ID) export ROS_DOMAIN_ID=${ROS_DOMAIN_ID-${value%$'\r'}} ;;
        esac
    done < ../docker/.env
fi
exec ../rviz.sh "$@"
