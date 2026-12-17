#!/usr/bin/env bash
# RViz selects the image_transport plugin from the topic suffix.
set -e
config="$(dirname -- "${BASH_SOURCE[0]}")/sensors.rviz"
if [[ "${CAMERA_TRANSPORT:-compressed}" == compressed ]]; then
    exec rviz2 -d "$config" "$@"
fi
# Use the already decoded local image in raw and both modes.
raw_config=$(mktemp --suffix=.rviz)
trap 'rm -f "$raw_config"' EXIT
sed 's|Value: /camera/image/compressed$|Value: /camera/image|' "$config" > "$raw_config"
rviz2 -d "$raw_config" "$@"
