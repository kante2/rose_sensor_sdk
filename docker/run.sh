#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

usage() {
    echo "Usage: ./docker/run.sh {compile|self-test|lidar|camera|both|go2|all}"
    echo "Set JETSON_IP for hardware runs. X5_DEVICE=auto selects one X5 webcam."
}

if (( $# != 1 )); then
    usage >&2
    exit 2
fi
compose=(docker compose -f docker-compose.yml)
case "$1" in
    compile|self-test|lidar|go2) ;;
    camera) compose+=(-f camera.yml) ;;
    both|all) compose+=(-f camera.yml -f calibration.yml) ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
esac
if [[ "$1" != compile && "$1" != self-test ]]; then
    if [[ $(docker inspect --type container -f '{{.State.Running}}' rose-sensors 2>/dev/null) == true ]]; then
        echo 'rose-sensors already running. Keep the current publisher or stop it before changing modes.' >&2
        exit 1
    fi
    source ../scripts/guard_sensors.sh "$1"
fi
case "$1" in
    camera|both|all)
        # Compose reads docker/.env when the shell variable is unset.
        if [[ ! -v X5_DEVICE ]]; then
            X5_DEVICE=$(docker compose -f docker-compose.yml config --environment | sed -n 's/^X5_DEVICE=//p')
        fi
        if [[ ${X5_DEVICE:-auto} == auto ]]; then
            shopt -s nullglob
            cameras=(/dev/v4l/by-id/*Insta360_X5*-video-index0)
            shopt -u nullglob
            if (( ${#cameras[@]} > 1 )); then
                echo "Multiple X5 webcams. Set X5_DEVICE to one capture path." >&2
                exit 1
            fi
            X5_DEVICE=${cameras[0]:-}
        fi
        if [[ ! -c "$X5_DEVICE" ]]; then
            echo "X5 capture device unavailable: ${X5_DEVICE:-no X5 video-index0 found}." >&2
            echo 'Check lsusb and the USB data cable, select Webcam mode, then run v4l2-ctl --list-devices.' >&2
            echo 'Set X5_DEVICE=auto or specify the X5 capture path to override docker/.env.' >&2
            exit 1
        fi
        export X5_DEVICE
        ;;
esac
image=$("${compose[@]}" config --images sensors)
key=$(sha256sum Dockerfile | cut -d" " -f1)
if ! built=$(docker image inspect --format '{{index .Config.Labels "io.rose.sensor-sdk.key"}}' "$image") || [[ "$built" != "$key" ]]; then
    echo "$image is missing or outdated. Run ./docker/build.sh on this machine." >&2
    exit 1
fi
if [[ "$1" == compile ]]; then
    mkdir -p ../{build,install,log}/jetson
    exec "${compose[@]}" run --rm --pull never --user "$(id -u):$(id -g)" compile
fi
if [[ ! -f ../install/jetson/.rose-source ]]; then
    echo "Jazzy workspace missing. Run ./docker/compile.sh first." >&2
    exit 1
fi
if [[ "$1" == self-test ]]; then
    exec "${compose[@]}" run --rm --pull never self-test
fi
exec "${compose[@]}" run --rm --pull never --name rose-sensors sensors "$1"
