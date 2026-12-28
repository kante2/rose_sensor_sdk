#!/usr/bin/env bash
# No hardware or Docker daemon required. Startup must stop before invoking Compose or ROS.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export XDG_RUNTIME_DIR="$tmp" PATH="$tmp:$PATH"
cat > "$tmp/docker" <<'MOCK'
#!/usr/bin/env bash
if [[ "$1" == inspect ]]; then
    echo "${RUNNING:-false}"
else
    echo "Unexpected Docker call: $*" >&2
    exit 90
fi
MOCK
chmod +x "$tmp/docker"

expect_blocked() {
    local output
    if output=$("$@" 2>&1) || [[ "$output" != *"already running"* ]]; then
        echo "Expected duplicate guard for $*: $output" >&2
        exit 1
    fi
}

RUNNING=true expect_blocked ./docker/run.sh both
(
    source scripts/guard_sensors.sh both
    for mode in lidar camera both all; do
        expect_blocked ./docker/run.sh "$mode"
        expect_blocked ./scripts/run.sh "$mode"
    done
)
# Releasing a session frees the locks. A camera-only session can coexist with lidar-only.
(
    source scripts/guard_sensors.sh lidar
    bash -ec 'source scripts/guard_sensors.sh camera'
)
echo "Sensor startup guards passed"
