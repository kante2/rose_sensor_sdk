#!/usr/bin/env bash
# Source this file for ROS commands, or run it to watch incoming messages.
rose_sensor_setup() {
    local -  # Restore the calling shell's options after the ROS setup scripts.
    set +u
    local project_dir deps setup network
    project_dir="$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
    network=$(/usr/bin/python3 - "$project_dir/src/rose_sensor_bringup/config/network.yaml" \
        "${JETSON_IP:-}" "${ROS_DOMAIN_ID:-}" <<'PY'
from ipaddress import IPv4Address
from pathlib import Path
import sys
import yaml

config = yaml.safe_load(Path(sys.argv[1]).read_text())
ip = IPv4Address(sys.argv[2] or config["wifi_ip"])
domain = int(sys.argv[3] or config["navigation_domain"])
if not 0 <= domain <= 232:
    sys.exit("ROS_DOMAIN_ID must be between 0 and 232")
print(ip, domain)
PY
    ) || return 1

    source /opt/ros/humble/setup.bash || return 1
    for setup in livox insta360 ros; do
        if [[ ! -f "$project_dir/build/$setup-install/local_setup.bash" ]]; then
            printf 'Missing build/%s-install. Run ./scripts/build.sh all for all sensors.\n' "$setup" >&2
            continue
        fi
        if [[ "$setup" == insta360 ]]; then
            source "$project_dir/sh_folder/insta360_setup.bash" || return 1
        else
            source "$project_dir/build/$setup-install/local_setup.bash" || return 1
        fi
    done

    export JETSON_IP="${network% *}" ROS_DOMAIN_ID="${network##* }"
    export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ROS_LOCALHOST_ONLY=0
    export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface address=\"$JETSON_IP\"/></Interfaces></General></Domain></CycloneDDS>"
    if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
        exec /usr/bin/python3 "$project_dir/scripts/monitor.py" "$@"
    fi
    printf 'ROSE Sensor SDK | ROS 2 Humble | domain %s | DDS %s\n' "$ROS_DOMAIN_ID" "$JETSON_IP"
}

if rose_sensor_setup "$@"; then
    unset -f rose_sensor_setup
else
    unset -f rose_sensor_setup
    return 1 2>/dev/null || exit 1
fi
