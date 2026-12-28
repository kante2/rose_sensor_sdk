# Sourced before exec by both the Docker and host launchers on the Jetson.
# Keep a separate advisory lock for each device so lidar and camera can run
# independently. Also catch a driver started directly or by an older launcher.
lock_sensor() {
    local device=$1 executable=$2
    local dir=${XDG_RUNTIME_DIR:-/tmp}
    local fd
    exec {fd}>>"$dir/rose-$UID-$device.lock"
    if ! flock -n "$fd" || pgrep -f "^([^ ]*/)?${executable}([[:space:]]|$)" >/dev/null; then
        echo "$device driver already running on this host. Stop the existing publisher before restarting." >&2
        exit 1
    fi
}

case "$1" in
    both|all|lidar|go2-lidar|collection|collection-wifi) lock_sensor MID-360 livox_ros_driver2_node ;;
esac
case "$1" in
    both|all|camera) lock_sensor X5 insta360_x5_node ;;
esac
