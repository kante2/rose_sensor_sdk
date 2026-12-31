#!/usr/bin/env bash
# Jetson TP-Link → COM. Keep the built-in Wi-Fi and the MID-360 LAN intact.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
dev=wlx901f94615f39
profile=TP-Link-5G
peer=192.168.0.38
mode=${1:-both}
if (( $# > 1 )) || [[ $mode != both && $mode != lidar && $mode != --check ]]; then
    echo 'Usage: ./docker/run-wifi.sh [both|lidar|--check]' >&2
    exit 2
fi

fail() { echo "$*" >&2; exit 1; }
wifi_state() {
    local state
    state=$(nmcli -g GENERAL.STATE device show "$dev") || return 1
    echo "${state%% *}"
}

ssid_visible() {
    nmcli -g SSID device wifi list ifname "$dev" --rescan no | grep -Fx 'CORA401_5G' >/dev/null
}

scan_channel() {
    local attempt error
    echo 'TP-Link에서 CORA401_5G를 찾지 못해 149번 채널을 검색합니다.'
    sudo -v || fail '관리자 인증 실패. 149번 채널을 검색하지 못했습니다.'
    for attempt in {1..5}; do
        # NetworkManager may finish its own scan or start connecting during sudo.
        if [[ $(wifi_state) != 30 ]] || ssid_visible; then return 0; fi
        if error=$(sudo -n iw dev "$dev" scan freq 5745 ssid CORA401_5G 2>&1 >/dev/null); then
            sleep 2
            return 0
        fi
        [[ $error == *'(-16)'* ]] || fail "149번 채널 검색 실패. $error"
        echo "TP-Link 검색 장치 사용 중 ($attempt/5). 2초 후 연결 상태를 다시 확인합니다."
        sleep 2
    done
    if [[ $(wifi_state) == 30 ]] && ! ssid_visible; then
        fail '149번 채널 검색 실패. TP-Link 장치가 계속 사용 중입니다 (-16).'
    fi
}

state=$(wifi_state) || fail "TP-Link 장치 $dev 없음. lsusb와 8852au 드라이버를 확인하세요."
if [[ $state == 30 ]]; then
    if ! ssid_visible; then scan_channel; fi
    if [[ $(wifi_state) == 30 ]]; then
        echo "TP-Link에서 $profile 연결을 시도합니다."
        nmcli -w 35 connection up "$profile" ifname "$dev" ||
            fail "$profile 연결 실패. 공유기의 SSID와 149번 채널 설정을 확인하세요."
    fi
elif [[ $state -lt 30 ]]; then
    fail "TP-Link 사용 불가. nmcli device status 및 nmcli radio wifi를 확인하세요."
fi

# Wait for DHCP and the profile's policy routes before selecting the DDS address.
echo "TP-Link 주소와 COM($peer) 무선 경로를 확인합니다."
for attempt in {1..20}; do
    active=$(nmcli -g GENERAL.CONNECTION device show "$dev")
    address=$(ip -4 -o addr show dev "$dev" scope global | awk 'NR==1 {split($4,a,"/"); print a[1]}')
    route=$(ip -4 route get "$peer" ipproto udp dport 7661 2>&1) || true
    if [[ $active == "$profile" && -n $address && " $route " == *" dev $dev "* &&
          " $route " == *" src $address "* ]]; then
        echo "ROS 2 domain 1 | $dev ($address) → COM $peer"
        if [[ $address != 192.168.0.83 ]]; then
            echo "DHCP 주소 변경. COM의 ROSE_JETSON_HOST를 $address 로 설정하세요." >&2
        fi
        if [[ $mode == --check ]]; then exit 0; fi
        unset CYCLONEDDS_URI
        export JETSON_IP="$address" ROS_DOMAIN_ID=1 CAMERA_TRANSPORT=compressed ROSE_TF_MODE=pc
        export X5_DEVICE="${X5_DEVICE:-auto}"
        exec ./run.sh "$mode"
    fi
    sleep 1
done
fail "TP-Link 무선 경로 확인 실패. 프로필 $active, 주소 ${address:-없음}, COM 경로 $route"
