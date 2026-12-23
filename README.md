# ROSE Sensor SDK

Jetson에서 **Livox MID-360의 점군·IMU와 Insta360 X5의 영상**을 ROS 2 토픽으로 발행합니다.
노트북에서 `rose-nav`를 사용한다면 양쪽 모두 ROS 2 Jazzy로 실행하는 [Docker 방식](#jetson에서-docker로-시작하기)을 권장합니다.
장치별로 [Humble 호스트에서 직접 실행](#ros-2-humble에서-직접-실행하기)하거나 [Go2 상태를 수신](#unitree-go2-상태-수신)할 수도 있습니다.

**Go2와 MID-360을 같은 스위치에 연결하고 X5를 USB로 사용할 때** Jetson의 Humble 호스트에서 [세 장치 동시 실행](#세-장치-동시-실행)을 참고하세요.

**Docker 설정을 마쳤다면** Jetson의 `rose_sensor_sdk`에서 `./docker/run.sh both`를 실행하고
[노트북에서 토픽과 RViz2 확인](#노트북에서-토픽과-rviz2-확인)으로 이동하세요. Jetson에서 RViz2를 열 필요는 없습니다.

| 발행 위치 | 기본 토픽 | 메시지 타입 | 내용 |
| --- | --- | --- | --- |
| Jetson | `/lidar/scan` | `livox_ros_driver2/msg/CustomMsg` | MID-360 점군 |
| Jetson | `/imu/data` | `sensor_msgs/msg/Imu` | 가속도와 각속도 |
| Jetson | `/camera/image/compressed` | `sensor_msgs/msg/CompressedImage` | X5 원본 JPEG, 2880×1440 |
| 노트북 | `/camera/image` | `sensor_msgs/msg/Image` | AI와 RViz용 파노라마, 1920×640 BGR8 |

기본 설정에서 **Jetson은 압축 영상만 발행**합니다. 노트북에서 [X5 디코더](#노트북에서-영상-받기)를 시작하기 전에는
`/camera/image`가 없어도 정상입니다. LiDAR와 IMU는 영상 디코더 없이 수신할 수 있습니다.

## 패키지 구성

| 패키지 | 실행 위치 | 역할 |
| --- | --- | --- |
| [rose_sensor_bringup](src/rose_sensor_bringup/) | Jetson | [센서 launch](src/rose_sensor_bringup/launch/), [장치 설정](src/rose_sensor_bringup/config/), [센서용 RViz 설정](src/rose_sensor_bringup/rviz/sensors.rviz) |
| [rose_go2_receiver](src/rose_go2_receiver/) | Jetson | Unitree SDK2로 동일 도메인에서 LowState 전달 |
| [rose_go2_bridge](src/rose_go2_bridge/) | Jetson / PC | Go2 유선 DDS에서 Wi-Fi 도메인으로 전달, PC에서 조회와 기록 |
| [rose_sensor_view](src/rose_sensor_view/) | Jetson | 원본 Livox 점군과 IMU를 표시하는 RViz 플러그인 |
| `rose_navigation`의 [rose_camera_decoder](../rose_navigation/rose_robot_ws/src/rose_camera_decoder/) | 노트북 | X5 JPEG를 구독해 비압축 영상을 발행 |

Jetson 이미지는 센서 드라이버와 `rose_sensor_bringup`, RViz 플러그인을 빌드합니다.
노트북에는 `rose_navigation`만 있으면 됩니다. [rose_bringup](../rose_navigation/rose_robot_ws/src/base_autonomy/bringup/)은
Go2·Scout 프로필과 주행 스택을 관리하고 압축 모드에서만 디코더를 실행합니다.

기존 설치를 업데이트할 때는 [Jetson 이미지 갱신](docker/README.md#마운트와-변경-반영)과
[노트북 디코더 연결](../rose_navigation/rose_robot_ws/README.md#x5-영상-수신)을 각각 진행하세요.

## Jetson에서 Docker로 시작하기

아래 명령은 `ROSE-System`을 홈 디렉터리에 복제한 경우입니다. SDK만 복제했다면 `rose_sensor_sdk`가 있는 경로로 바꾸세요.
Docker와 호스트에서 같은 센서의 발행기를 동시에 실행하지 마세요.

### 1. 최초 빌드와 장치 없는 테스트

Jetson에 Docker Engine과 Compose v2 이상이 필요합니다. `v4l2-ctl`은 Ubuntu의 `v4l-utils` 패키지에 있습니다.

```bash
cd ~/ROSE-System/rose_sensor_sdk
docker compose version
./docker/build.sh
./docker/run.sh self-test
```

`self-test`는 외부 네트워크와 장치 없이 합성 JPEG 61프레임을 검사합니다.
마지막에 `/camera/image/compressed: 61 frames`가 나오면 성공입니다. 빌드 중 메모리가 부족하면
`BUILD_JOBS=1 ./docker/build.sh`로 다시 시도하세요.

### 2. 네트워크와 카메라 설정 저장

Jetson과 노트북을 같은 네트워크에 연결하고 MID-360은 Jetson 유선 포트에 연결합니다.
X5는 USB 데이터 케이블로 연결한 뒤 **Webcam 모드**를 선택합니다. LiDAR만 사용할 때는 X5 확인을 생략하세요.

```bash
ip -br -4 addr
v4l2-ctl --list-devices
ls -l /dev/v4l/by-id/
```

| 설정 | 예시 | 확인할 위치 |
| --- | --- | --- |
| 노트북과 통신할 Jetson IP | `192.168.0.54` | `docker/.env`의 `JETSON_IP` |
| LiDAR 데이터를 받을 Jetson 유선 IP | `192.168.1.50` | [mid360.json](src/rose_sensor_bringup/config/mid360.json)의 `MID360.host_net_info` |
| MID-360 자체 IP | `192.168.1.164` | 같은 파일의 `lidar_configs[0].ip` |

기존 설정을 보존하면서 [예제 파일](docker/.env.example)을 복사하고 실제 주소와 장치 경로를 입력합니다.

```bash
cp -n docker/.env.example docker/.env
nano docker/.env
```

```dotenv
JETSON_IP=192.168.0.54
ROS_DOMAIN_ID=1
X5_DEVICE=/dev/video0
CAMERA_TRANSPORT=compressed
```

`X5_DEVICE`는 Jetson에서 **MJPG 2880×1440, 30 fps**를 지원하는 영상 입력입니다.
`v4l2-ctl -d /dev/video0 --list-formats-ext`로 확인하세요. 가능하면 해당 장치를 가리키는
`/dev/v4l/by-id/…-video-index0`의 실제 전체 경로를 사용하세요. USB 재연결로 번호가 바뀌어도 같은 카메라를 찾을 수 있습니다.

`docker/.env`는 Git에 포함되지 않으며 셸에서 직접 `export`한 값이 우선합니다. 설정을 바꾸면 컨테이너를 종료하고 다시 실행하세요.
환경 변수나 센서 설정만 변경한 경우 이미지 재빌드는 필요 없습니다.

### 3. 센서 발행과 종료

Jetson 터미널에서 아래 명령 **하나**를 실행하고 터미널을 열어 둡니다.

| 명령 | 실행할 센서 | 필요한 설정 |
| --- | --- | --- |
| `./docker/run.sh both` | LiDAR + IMU + X5 | `JETSON_IP`, `X5_DEVICE` |
| `./docker/run.sh lidar` | LiDAR + IMU | `JETSON_IP` |
| `./docker/run.sh camera` | X5 | `JETSON_IP`, `X5_DEVICE` |

종료하려면 발행 터미널에서 `Ctrl+C`를 한 번 누릅니다. 종료가 지연되면 다른 터미널에서
`docker stop -t 10 rose-sensors`를 실행합니다. 컨테이너 내부의 셸과 RViz2도 함께 종료됩니다.

### 4. Jetson에서 RViz2와 토픽 확인

Jetson 그래픽 데스크톱의 **새 터미널**에서 실행하면 현재 센서 컨테이너 안의 Jazzy RViz2가 열립니다.

```bash
cd ~/ROSE-System/rose_sensor_sdk
./docker/rviz.sh
```

`livox_frame`을 고정 좌표계로 사용합니다. RViz2 플러그인이 `/lidar/scan`과 `/imu/data`를 직접 구독해
점군과 IMU의 XYZ 값을 표시합니다. 영상은 기본적으로 전체 구면 JPEG를 표시합니다. 창을 닫아도 발행은 계속됩니다.

터미널에서 수신 상태를 보려면 다음 명령으로 센서 컨테이너에 들어갑니다.

```bash
docker exec -it rose-sensors bash
```

컨테이너 안에서 ROS 2와 Livox 메시지 패키지를 불러옵니다. `hz`와 `bw`는 각각 `Ctrl+C`로 끝내고 다음 명령을 실행하세요.

```bash
source /opt/ros/jazzy/setup.bash
source /sensor/install/local_setup.bash
ros2 topic list -t
ros2 topic hz /camera/image/compressed
ros2 topic bw /camera/image/compressed
ros2 topic hz /lidar/scan
ros2 topic hz /imu/data
```

참고로 X5와 MID-360을 함께 사용한 10초간의 Jetson 로컬 테스트에서 영상 26.8 Hz, 점군 10 Hz,
IMU 200 Hz를 기록했습니다. JPEG 데이터량은 약 46 Mbps였으며 촬영 장면에 따라 달라집니다.
Wi-Fi를 거친 수신 주기는 노트북에서 확인하세요.

## 노트북에서 토픽과 RViz2 확인

아래 예시는 Jetson에서 `./docker/run.sh both`를 실행한 상태를 기준으로 합니다.
**LiDAR와 IMU만 사용한다면** `./docker/run.sh lidar`를 실행하고 2단계의 JPEG 확인을 건너뛰세요.
3단계에서는 `camera_transport:=off`를 지정합니다.

노트북에서 처음 실행한다면 [PC 워크스페이스 빌드](../rose_navigation/rose_robot_ws/README.md#pc에서-빌드)를 먼저 마치세요.
두 컴퓨터는 같은 ROS 도메인을 사용합니다. Jetson의 `docker/.env`는 노트북에 자동으로 적용되지 않습니다.

### 1. 노트북에서 컨테이너 열기

노트북의 그래픽 데스크톱에서 실행합니다. 통합 저장소를 사용하면 `~/rose_navigation`을 `~/ROSE-System/rose_navigation`으로 바꾸세요. `ROS_DOMAIN_ID`는 Jetson에 저장한 값과 맞춥니다.

```bash
cd ~/rose_navigation/rose_robot_ws/docker
export ROS_DOMAIN_ID=1
docker compose up -d rose-nav
docker compose exec rose-nav bash
```

### 2. 원본 토픽 수신 확인

`rose-nav` 안에서 실행합니다. 점군의 포인트 수와 IMU의 각속도가 한 번씩 출력되는지 확인합니다.
마지막 명령은 JPEG 수신 주기를 표시하며 `Ctrl+C`로 끝냅니다. 이 단계에서는 디코더가 필요 없습니다.

```bash
cd /workspace
source install/setup.bash
ros2 topic list -t
ros2 topic echo /lidar/scan livox_ros_driver2/msg/CustomMsg --field point_num --once
ros2 topic echo /imu/data sensor_msgs/msg/Imu --field angular_velocity --once
ros2 topic hz /camera/image/compressed
```

### 3. 주행 명령 없이 지도와 영상 보기

같은 컨테이너에서 실행합니다. Scout는 `robot:=scout`으로 바꾸세요.
이 모드는 SLAM과 지형 분석을 실행하고 주행 명령을 발행하지 않습니다.

```bash
ros2 launch rose_bringup navigation.launch.py \
  robot:=go2 sensors_only:=true drive:=false rviz:=true camera_transport:=compressed
```

| 확인할 항목 | Jetson의 센서 RViz2 | 노트북의 주행 RViz2 |
| --- | --- | --- |
| 고정 좌표계 | `livox_frame` | `map` |
| 점군 | **MID-360**에서 원본 `/lidar/scan` 표시 | **RegScan**에서 SLAM이 생성한 `/registered_scan` 표시 |
| 영상 | **Insta360 X5**에서 `/camera/image/compressed` 표시 | **Image**에서 디코더가 복원한 `/camera/image` 표시 |

## 노트북에서 영상 받기

**영상만 확인할 때** 다음 두 방법 중 하나를 선택합니다. 위의 `navigation.launch.py`가 압축 모드로 실행 중이면
이미 디코더가 동작하므로 추가로 실행하지 마세요.

**노트북에서 `rose-nav`를 빌드했다면** 컨테이너 안에서 다음 명령을 실행합니다.

```bash
cd /workspace
source install/setup.bash
ros2 run rose_camera_decoder x5_decoder
```

**Docker 없이 영상만 확인할 때**는 노트북의 `rose_navigation`에서 [디코더만 빌드](../rose_navigation/rose_robot_ws/README.md#디코더만-빌드하기)하세요.
Jetson과 같은 `ROS_DOMAIN_ID`를 사용합니다.

디코더는 `/camera/image` 구독자가 있을 때만 JPEG를 요청합니다. 노트북의 다른 터미널에서
같은 ROS 환경을 불러온 뒤 `ros2 topic hz /camera/image`를 실행하거나 RViz2에서
**Image** 표시를 추가하고 토픽을 `/camera/image`, 신뢰도를 `Best Effort`로 선택하세요.
디코더는 원본의 `header.stamp`와 `frame_id`를 그대로 전달합니다.

### 카메라 전송 모드

`./docker/run.sh both`는 **실행할 센서**를 선택합니다. **전송할 영상 형식**은 Jetson의 `docker/.env`에서
`CAMERA_TRANSPORT`로 별도 지정합니다. 노트북의 launch 인자도 아래 표에 맞춰 설정하세요.

| Jetson `CAMERA_TRANSPORT` | Jetson 발행 토픽 | 노트북 `navigation.launch.py` 인자 |
| --- | --- | --- |
| `compressed` (기본) | `/camera/image/compressed` | `camera_transport:=compressed` (기본) |
| `raw` | `/camera/image` | `camera_transport:=raw` |
| `both` (비교용) | 두 영상 토픽 | `camera_transport:=both` |

`raw`와 `both`에서는 Jetson이 이미 비압축 영상을 발행하므로 노트북 디코더를 따로 실행하지 마세요.
압축 모드에서는 Jetson에서 노트북의 `/camera/image`를 구독하면 비압축 영상이 Wi-Fi로 되돌아옵니다.
Jetson에서는 `/camera/image/compressed`를 확인하세요.

## 문제 해결

| 증상 | 확인 및 조치 |
| --- | --- |
| `X5_DEVICE is missing` | `camera`와 `both`는 X5 경로가 필요합니다. [장치 확인](#2-네트워크와-카메라-설정-저장) 후 `docker/.env`를 수정하세요. |
| Wi-Fi 변경 후 `ddsi_udp_conn_write` 반복 | `ip -br -4 addr`로 새 IP를 확인하고 `JETSON_IP`를 갱신합니다. 이전 셸 값을 `unset JETSON_IP`로 해제하고 컨테이너를 다시 시작하세요. |
| `CustomMsg is invalid` | 센서 컨테이너에서는 `source /sensor/install/local_setup.bash`, Humble 호스트에서는 SDK 루트에서 `source build/livox-install/local_setup.bash`를 실행하세요. |
| 노트북에서 `rose_camera_decoder`를 찾지 못함 | `rose-nav` 안에서 `ls /workspace/src/rose_camera_decoder/package.xml`로 소스 파일을 확인하고 [디코더 업데이트 절차](../rose_navigation/rose_robot_ws/README.md#x5-영상-수신)에 따라 두 패키지를 빌드하세요. |
| JPEG는 수신되지만 `/camera/image`가 없음 | 노트북에서 `ros2 node list`로 `/x5_decoder`를 확인합니다. 압축 모드에서는 [디코더 단독 실행](#노트북에서-영상-받기) 또는 주행 launch 중 하나를 사용하세요. |
| `rviz2: command not found` | 최신 이미지로 센서 컨테이너를 다시 생성한 뒤 Jetson 데스크톱에서 `./docker/rviz.sh`를 실행하세요. |
| 토픽 목록에 기본 토픽만 표시됨 | 양쪽의 ROS 도메인과 네트워크를 확인합니다. `docker/.env` 값은 일반 호스트 셸에 자동으로 적용되지 않습니다. |
| `docker.sock` 접근 거부 | `id -nG`로 현재 셸의 그룹을 확인하세요. 이미 Docker 그룹에 등록했다면 다시 로그인하거나 `newgrp docker`를 실행하세요. |

[Docker 마운트와 빌드 안내](docker/README.md) · [노트북의 X5 설정과 디코더 테스트](../rose_navigation/rose_robot_ws/README.md#x5-영상-수신)

## ROS 2 Humble에서 직접 실행하기

이하 명령은 Jetson 호스트의 `rose_sensor_sdk` 디렉터리에서 실행합니다. Docker로 센서를 발행한다면 이 빌드는 생략하세요.
Go2·Scout 내비게이션은 [MID-360 드라이버](#livox-mid-360-드라이버-빌드)를 사용합니다. Unitree SDK2는 Go2 상태 수신에만 필요합니다.

### 호스트 공통 명령

각 장치의 의존성을 설치한 뒤 필요한 드라이버만 빌드합니다. 기존 `sh_folder/` 명령도 사용할 수 있습니다.

| 용도 | 빌드 | 실행 |
| --- | --- | --- |
| 내비게이션용 LiDAR와 IMU | `./scripts/build.sh lidar` | `./scripts/run.sh lidar` |
| X5 단독 | `./scripts/build.sh camera` | `./scripts/run.sh camera` |
| 내비게이션용 LiDAR와 X5 | 위 두 드라이버 | `./scripts/run.sh both` |
| Go2 + MID-360 + X5 | `./scripts/build.sh all` | `./scripts/run.sh all` |
| Go2 상태 | `./scripts/build.sh go2` | `./scripts/run.sh go2` |
| Go2 Wi-Fi 브리지 | `./scripts/build.sh bridge` | `./scripts/run.sh bridge publish` |
| Go2 상태와 수집용 LiDAR | Go2와 LiDAR | `./scripts/run.sh go2-lidar` |
| 수집용 LiDAR 유선 / Wi-Fi | LiDAR | `./scripts/run.sh collection` / `./scripts/run.sh collection-wifi` |

`./scripts/build.sh all`은 LiDAR, X5, Go2 수신기와 브리지를 모두 빌드합니다. 수집 모드는 기존 도메인 0과 PointCloud2를 유지합니다.
호스트 내비게이션의 DDS 주소와 도메인은 launch 인자(`local_ip`, `domain_id`), 환경변수(`JETSON_IP`, `ROS_DOMAIN_ID`),
[network.yaml](src/rose_sensor_bringup/config/network.yaml) 순으로 적용합니다.
Go2 유선 인터페이스와 Wi-Fi 브리지 도메인도 이 파일에 있습니다. Livox UDP 주소는 [mid360.json](src/rose_sensor_bringup/config/mid360.json)에 따로 지정합니다.

`both`에서는 두 센서가 모두 필요합니다. 한 노드가 오류로 종료되면 나머지 노드도 종료하고 실패를 반환합니다.
카메라 없이 실행하려면 `lidar`를 선택하세요. 노드가 살아 있는 동안의 데이터 수신 여부는 토픽으로 확인하세요.
두 드라이버를 빌드한 뒤 `python3 tests/check_sensor_failure.py`로 장비 없이 설정 오류와 통합 종료를 확인할 수 있습니다.

### 세 장치 동시 실행

Jetson 내장 랜 포트에 스위치를 연결하고 Go2와 MID-360을 같은 스위치에 꽂습니다.
이 Jetson의 `Wired connection 1` 프로필에는 `enP8p1s0`의 두 주소가 저장되어 있습니다.
`ip -br -4 addr show enP8p1s0`으로 확인하세요. X5는 USB Webcam 모드로 연결합니다.

| 연결 | Jetson 주소 | 장치 주소 |
| --- | --- | --- |
| Go2 유선 DDS | `192.168.123.99/24` | `192.168.123.161` |
| MID-360 UDP | `192.168.1.50/24` | `192.168.1.164` |
| 노트북 방향 Wi-Fi | `192.168.0.54/24` | 노트북의 Wi-Fi 주소 |

호스트에서 기존 센서 발행기를 종료하고 실행합니다. 처음 설치하거나 드라이버·브리지를 수정했을 때는 먼저 `./scripts/build.sh all`로 빌드합니다.

```bash
cd ~/ROSE-System/rose_sensor_sdk
./scripts/run.sh all
```

`all`은 Go2 유선 도메인 0에서 `/lowstate`를 구독하고 주행 도메인에 `/go2/lowstate`로 전달합니다.
같은 도메인에서 `/lidar/scan`, `/imu/data`, `/camera/image/compressed`도 발행합니다.
기본 도메인은 1이며 도메인 0은 Go2 유선 입력 전용입니다. 유선 DDS는 `AllowMulticast=spdp`로 장치를 탐색합니다.
`go2_ip`는 Jetson의 Go2 쪽 주소이고 `local_ip`는 노트북 쪽 주소입니다.
예를 들어 Jetson 내부에서만 점검할 때는 `./scripts/run.sh all local_ip:=127.0.0.1 domain_id:=104`를 사용합니다.

`Ctrl+C` 한 번으로 세 프로세스를 종료합니다. 이 명령은 주행 제어기를 시작하지 않습니다.
별도 `bridge publish`는 기존 도메인 23을 사용합니다. Docker의 `both`는 LiDAR와 X5 전용입니다.

### 새 터미널에서 수신 확인

Jetson의 SDK 루트에서 아래 명령 중 하나를 실행합니다. 센서 발행기는 별도 터미널에서 실행 중이어야 합니다.

```bash
./source.sh           # 실시간 모니터. Ctrl+C로 모니터만 종료
./source.sh --once    # 5초간 확인 후 종료
```

`PUB`는 발견된 발행자 수, `RATE`는 최근 3초 내 수신 주기, `LAST`는 마지막 메시지 이후 경과 시간입니다.
`RECEIVING`은 실제 메시지 수신, `WAITING`은 첫 메시지 대기, `NO PUB`은 발행자 미발견, `STALE`은 2초 이상 수신 중단을 뜻합니다.
`--once`는 모든 표시 토픽이 수신 중이면 0, 하나라도 빠지면 1을 반환합니다. X5 전송 방식에 따라 `--camera-transport raw` 또는 `--camera-transport both`를 지정할 수 있습니다.

현재 Bash 터미널에서 직접 ROS 명령을 사용하려면 아래처럼 환경을 불러옵니다.

```bash
source ./source.sh
ros2 topic list --no-daemon
ros2 topic hz /go2/lowstate
```

`JETSON_IP`와 `ROS_DOMAIN_ID`를 지정하면 [network.yaml](src/rose_sensor_bringup/config/network.yaml)의 기본값보다 우선합니다. 발행기와 같은 값을 사용하세요.

### Jetson 호스트에서 RViz로 보기

센서가 발행 중일 때 Jetson 그래픽 데스크톱의 새 터미널에서 실행합니다.

```bash
cd ~/ROSE-System/rose_sensor_sdk
./rviz.sh
```

`./scripts/rviz.sh`도 같은 명령입니다. 스크립트가 `source.sh` 환경을 불러오고 RViz 플러그인을 빌드한 뒤
`rose-sensors.rviz` 설정으로 새 창을 엽니다. 기존에 열어 둔 RViz 창과 센서 발행기는 그대로 유지됩니다.

- 중앙에는 `livox_frame` 기준으로 MID-360 점군과 IMU 가속도·각속도가 표시됩니다.
- 오른쪽에는 X5 파노라마와 Go2의 tick, 자세(RPY), 발 압력이 표시됩니다. 패널은 최대 10Hz로 갱신하며 센서 발행 주기는 변경하지 않습니다.
- Go2를 사용하지 않을 때는 `./rviz.sh --no-go2`, X5가 raw만 발행할 때는 `CAMERA_TRANSPORT=raw ./rviz.sh`를 실행합니다.
- 화면이 비어 있으면 `./source.sh --once`로 각 토픽의 수신 여부를 확인하세요. Go2 패널을 빌드하려면 `./scripts/build.sh bridge`로 메시지 패키지를 먼저 설치합니다.

### X5 영상 위에 MID-360 점군 겹쳐 보기

Jetson에서 `./scripts/run.sh both` 또는 `all`이 실행 중일 때 데스크톱 새 터미널에서 엽니다.
RViz와 PC SLAM 없이도 X5 원본 파노라마와 한 번의 LiDAR 스캔을 같은 창에서 볼 수 있습니다.

```bash
cd ~/ROSE-System/rose_sensor_sdk
./overlay.sh
```

입력은 `/camera/image/compressed`의 2880×1440 JPEG와 `/lidar/scan`의 Livox CustomMsg입니다.
빨강은 약 0.5 m 이내, 청록은 약 7.5 m 이상입니다. 최대 30 m까지 표시합니다.

1. 장치를 고정하고 문틀이나 기둥이 보일 때 **Freeze**를 누릅니다. **LiDAR**로 점을 숨기거나 다시 띄웁니다.
2. LiDAR 원점에서 카메라 중심까지 측정한 거리를 X(앞), Y(왼쪽), Z(위)에 m 단위로 넣습니다.
   기본값 (0, 0, 0.25)는 Go2 설정에서 가져온 추정값입니다.
3. **1/2**로 Roll, **3/4**로 Pitch, **5/6**으로 Yaw를 0.1°씩 줄이거나 늘립니다.
   초기 Roll과 Yaw의 −90°는 광학 좌표계 변환을 포함합니다. 여러 방향과 거리에서 경계를 확인하세요.
4. **Save pose**는 `data/x5_mid360_preview.json`에 CMU 형식의 위치(m)와 각도(rad)를 저장합니다.
   다음 실행 때 자동으로 불러옵니다. **Reset** 후 다시 저장하면 초기값을 복원합니다.
   주행 TF, AI 투영 설정 및 센서 드라이버에는 자동 적용하지 않습니다.

화면의 시간차는 영상 헤더 시각에서 스캔 중간 시각을 뺀 값입니다. 가장 가까운 영상이 80 ms보다
멀면 `Unsynced clocks`를 표시하고 최신 영상과 점군을 사용합니다. 움직임 보정과 내부 영상 지연
보정은 하지 않으므로 정지 상태에서 먼저 맞추세요. PC에서 추가 검증하려면
[캘리브레이션 안내](../rose_navigation/rose_robot_ws/calibration/README.md)를 참고하세요.

### 센서 진단

발행기와 같은 도메인에서 `ros2 topic echo /diagnostics`로 확인합니다.

- MID-360은 점군(`point_cloud`)과 IMU(`imu`)를 따로 확인합니다. 첫 발행까지 WARN, 마지막 발행 후 2초부터 WARN, 시작 또는 마지막 발행 후 5초부터 ERROR입니다. 발행이 재개되면 다음 진단에서 상태가 갱신됩니다.
- X5는 활성화한 출력의 `jpeg_fps`와 `raw_fps`를 보고합니다. 한쪽이라도 목표의 70% 미만이면 WARN, 5초 동안 프레임이 없으면 ERROR를 보고하고 카메라 재시작을 시도합니다.
- 진단은 Jetson의 발행 상태를 보여 줍니다. 노트북의 수신 여부는 해당 토픽에서도 확인하세요.

### Insta360 X5 단독 영상 발행

X5를 USB 데이터 케이블로 연결하고 카메라에서 **Webcam 모드**를 선택합니다.
이 드라이버는 UVC와 GStreamer를 사용하므로 Insta360 Camera SDK가 필요 없습니다.
아래 명령은 `rose_sensor_sdk`에서 실행합니다. LiDAR, IMU, Navigation은 시작하지 않습니다.

#### 빌드와 실행

Ubuntu 22.04와 ROS 2 Humble에서 처음 빌드할 때 필요한 패키지를 설치합니다.

```bash
sudo apt install libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad v4l-utils \
  ros-humble-diagnostic-updater ros-humble-rosidl-default-generators \
  ros-humble-ament-cmake-gtest
./sh_folder/build_insta360.sh
./sh_folder/publish_insta360_data.sh
```

빌드 결과는 `build/insta360-install`에 생성됩니다. 실행 스크립트는 X5의 캡처 장치를
찾아 가능하면 `/dev/v4l/by-id` 경로로 엽니다. 자동 감지에 실패하거나 X5가 여러 대이면
아래와 같이 장치를 확인하고 지정합니다. 예시의 `/dev/video2`를 실제 장치로 바꾸세요.
MJPG 2880×1440, 30 fps 지원 여부와 현재 사용자의 장치 접근 권한도 확인하세요.

```bash
v4l2-ctl --list-devices
v4l2-ctl --device=/dev/video2 --list-formats-ext
./sh_folder/publish_insta360_data.sh device:=/dev/video2
```

자동 감지 오류가 발생하면 다음 순서로 확인합니다.

1. `No Insta360 device detected on USB`가 나오면 `lsusb`에서 연결을 확인합니다.
   X5의 전원을 켠 상태에서 데이터 전송이 되는 케이블로 PC에 직접 연결합니다.
   연결 전후 USB 목록이 같으면 케이블과 USB 포트를 바꿔 봅니다.
2. `Insta360 USB device detected, but no X5 video capture interface`가 나오면
   카메라에서 Webcam 모드를 선택하고 `v4l2-ctl --list-devices`로 확인합니다.
   내장 웹캠의 장치 번호를 지정하면 X5 영상이 나오지 않습니다.
3. X5 캡처 장치가 나타나면 발행 스크립트를 다시 실행합니다.

#### 출력과 설정

| 항목 | 기본값 |
| --- | --- |
| 토픽과 타입 | `/camera/image/compressed` · `sensor_msgs/msg/CompressedImage` |
| 영상 | 원본 MJPEG의 JPEG 한 장씩 · 2880×1440 · 목표 30 Hz |
| QoS | Best Effort · Volatile · Keep Last 1 |
| 프레임 ID | `insta360_link` |
| ROS 도메인 | `1` (예시 변경값 `domain_id:=7`) |

`camera_transport:=compressed`가 기본입니다. GStreamer가 JPEG를 파싱한 뒤 디코딩이나
재인코딩 없이 발행합니다. 영상 시각은 GStreamer PTS를 ROS 시계에 맞춘 값입니다.
파서가 현재보다 앞선 시각을 만들면 분기 전에 디코딩 타임스탬프 또는 파서의 현재 시각으로 보정합니다.
유효한 스트림 시각이 없거나 시뮬레이션 시계를 사용하면 콜백의 ROS 시각을 사용합니다.
이 값은 카메라 하드웨어의 절대 노출 시각과 다를 수 있습니다.

[PC 내비게이션](../rose_navigation/rose_robot_ws/README.md#x5-영상-수신)이
JPEG를 받아 중앙 2880×960 영역을 1920×640 BGR8로 줄이고 `/camera/image`로 발행합니다.
기존처럼 Jetson에서 직접 비압축 영상을 발행하려면 `camera_transport:=raw`, 두 형식을 함께
비교하려면 `camera_transport:=both`를 사용합니다. [설정 파일](src/rose_sensor_bringup/config/insta360_x5.yaml)의
출력 크기와 수직 화각은 Jetson의 raw 출력에만 적용됩니다. `reliable:=true`로 QoS를 변경할 수 있습니다.
Humble 호스트의 `./rviz.sh`는 Qt로 JPEG를 직접 표시합니다. RViz 기본 Image 디스플레이로 압축 영상을 볼 때는 `ros-humble-compressed-image-transport`가 필요합니다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=1
ros2 topic info /camera/image/compressed -v
ros2 topic hz /camera/image/compressed
ros2 topic bw /camera/image/compressed
```

#### 카메라 없이 확인

다음 테스트는 로컬 전용 도메인 104에서 가상 MJPEG 영상을 발행하고 61프레임을
구독해 크기와 인코딩을 확인한 뒤 종료합니다. 수동으로 테스트 영상을 보려면
`ROS_LOCALHOST_ONLY=1 ./sh_folder/publish_insta360_data.sh test_pattern:=true domain_id:=104`를
실행하고 구독 터미널도 같은 환경으로 맞춥니다. 기본 실행은 카메라가 없으면 종료합니다.

```bash
source /opt/ros/humble/setup.bash
ctest --test-dir build/insta360-build/insta360_x5_ros2 --output-on-failure
python3 -m unittest discover -s tests -p 'test_insta360*.py'
python3 tests/check_insta360_stream.py
python3 tests/check_insta360_stream.py --mode raw
python3 tests/check_insta360_stream.py --mode both
```

[드라이버 소스](src/insta360_x5_ros2)는
[asa-naki/insta360_x5_ros2 커밋 d9b27ef](https://github.com/asa-naki/insta360_x5_ros2/tree/d9b27ef285356d061ef6a324d6e876bdd57ce5a5)를
바탕으로 수정했습니다. 모드 정의와 서비스는 유지하고 영상은 원본 JPEG 또는 비압축 형식으로 발행합니다. 카메라 시작과 복구는 ROS 실행 스레드에서 처리해 상태 콜백의 중복 잠금을
제거했습니다. 원본 [Apache 2.0 라이선스](src/insta360_x5_ros2/LICENSE)를 포함합니다.

### Livox MID-360 드라이버 빌드

MID-360 드라이버와 SDK 소스는 각각 `src/livox_ros_driver2/`와
`third_party/Livox-SDK2/`에 포함되어 있습니다. 드라이버는 빌드할 때 저장소의 SDK를
함께 컴파일합니다. 두 소스는 `hajaemingood/lidar-camera-odometry`의
`LiDAR` 브랜치 커밋 `864d13a`에서 가져왔습니다.

Jetson의 `~/ROSE-System/rose_sensor_sdk`에서 의존성을 설치하고 드라이버를 빌드합니다.

```bash
sudo apt install libpcl-dev ros-humble-pcl-conversions ros-humble-rmw-cyclonedds-cpp ros-humble-diagnostic-updater
./sh_folder/build_mid360.sh
```

기본 설정에서 Jetson의 유선 수신 IP는 `192.168.1.50`, 센서 IP는 `192.168.1.164`입니다.
Jetson에서 `ip -br -4 addr`로 유선 IP를 확인하고 [MID-360 설정](src/rose_sensor_bringup/config/mid360.json)의
`MID360.host_net_info`와 `lidar_configs[0].ip`를 실제 장비 주소에 맞춥니다.
Go2와 MID-360을 한 포트에 연결하는 경우 두 장비가 같은 유선
스위치에 연결되어 있어야 합니다.

### Navigation 센서 발행

Go2와 Scout 모두 [MID-360 드라이버 빌드](#livox-mid-360-드라이버-빌드) 후 Jetson의
SDK 루트에서 다음 명령을 실행합니다. `local_ip`의 예시는 PC와 통신할 Jetson 주소로 바꿉니다.
같은 센서의 다른 Livox 드라이버는 먼저 종료하세요.

```bash
./sh_folder/publish_navigation_data.sh local_ip:=192.168.0.54 domain_id:=1
```

X5와 MID-360을 같은 Jetson에 연결했다면 두 드라이버를 빌드한 뒤 아래 명령 하나로
실행할 수 있습니다. 카메라 단독 발행기를 이미 켰다면 먼저 종료하세요.
두 노드가 같은 DDS 인터페이스와 도메인을 사용합니다.

```bash
./sh_folder/publish_navigation_data.sh start_camera:=true local_ip:=192.168.0.54 domain_id:=1
```

기본값은 MID-360만 실행합니다. X5 자동 선택을 바꾸려면 `camera_device:=/dev/videoN`을
추가하세요. Wi-Fi에서는 기본 압축 모드를 권장합니다. 비압축 1920×640 BGR 영상은 30 Hz에서 약 885 Mbit/s가 필요합니다.

| 실행 스크립트 | ROS 도메인 | LiDAR | IMU |
| --- | --- | --- | --- |
| `publish_navigation_data.sh` | `1` | `/lidar/scan` · `livox_ros_driver2/msg/CustomMsg` | `/imu/data` · `sensor_msgs/msg/Imu` |
| `publish_mid360_data.sh` | `0` | `/livox/lidar` · `sensor_msgs/msg/PointCloud2` | `/livox/imu` · `sensor_msgs/msg/Imu` |

기본 `lidar`와 `both` 모드는 Go2 상태 수신기나 구동기를 실행하지 않습니다.
`local_ip`는 PC와 통신하는 **Jetson의 네트워크 주소**입니다. 센서 수신용 유선 주소와
LiDAR 주소는 [mid360.json](src/rose_sensor_bringup/config/mid360.json)에서 관리합니다.
별도 설정 파일은 `lidar_config:=/절대경로/mid360.json`으로 지정할 수 있습니다.

PC에서 [실기체 워크스페이스](../rose_navigation/rose_robot_ws/README.md#pc에서-빌드)를 빌드했다면 호스트에서 아래 명령으로 두 입력, 위치, 점군과 지형을 한꺼번에 확인합니다. [점검 절차](../rose_navigation/README.md#livox-mid-360-실물-점검)에는 주소 설정과 오류 확인 방법이 있습니다.

```bash
cd ~/rose_navigation
./check_mid360.sh
```

개별 토픽은 PC의 `rose-nav` Docker 컨테이너에서 확인합니다.
`domain_id`를 변경했다면 PC의 `ROS_DOMAIN_ID`도 같은 값으로 맞춥니다.

```bash
export ROS_DOMAIN_ID=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ros2 topic echo /lidar/scan livox_ros_driver2/msg/CustomMsg --field point_num --once
ros2 topic echo /imu/data sensor_msgs/msg/Imu --field angular_velocity --once
```

Humble과 Jazzy를 함께 사용할 때 노드 이름이 `_NODE_NAME_UNKNOWN_`으로 표시되거나
Cyclone DDS에 `serdata.cpp` 경고가 나타날 수 있습니다. 이 경우 위 두 명령으로
PC가 실제로 받는 센서 값을 확인하세요.

PC의 `rose-nav` 컨테이너에서 아래 명령으로 속도 명령 없이 SLAM을 계속 실행할 수 있습니다.
Scout에서는 `robot:=scout`을 사용합니다.

```bash
ros2 launch rose_bringup navigation.launch.py robot:=go2 sensors_only:=true drive:=false rviz:=false
```

#### 장비 없이 실행 설정 확인

LiDAR와 X5 드라이버를 모두 빌드한 후 SDK 루트에서 아래 테스트를 실행하면 센서 프로세스를 시작하지 않고
두 모드의 토픽, 메시지 형식 설정, 도메인, Go2 수신기 실행 여부를 확인합니다.

```bash
source /opt/ros/humble/setup.bash
source build/livox-install/local_setup.bash
source build/insta360-install/local_setup.bash
python3 -m unittest discover -s tests -v
```

## Unitree Go2 상태 수신

Jetson에서 Unitree SDK2로 DDS 도메인 `0`의 `rt/lowstate`를 구독합니다. 이 토픽은 ROS 2에서 `/lowstate`로 표시됩니다. 수신기는 전체 LowState 메시지를 Jetson의 `/go2/lowstate` 토픽으로 계속 발행합니다. 모터 명령은 발행하지 않습니다.

### 소스 위치

| 경로 | 용도 |
| --- | --- |
| `third_party/unitree_sdk2/` | C++ 수신기에 사용하는 Unitree SDK2 |
| `src/unitree_go/` | ROS 2에서 `unitree_go/msg/LowState`를 쓰기 위한 메시지 패키지 |
| `src/rose_go2_receiver/src/go2_lowstate.cpp` | Go2 상태 수신기 |

두 의존성 소스는 저장소에 포함되어 있습니다. SDK2는 공식 `unitree_sdk2` 커밋 `b7fec60`, 메시지 패키지는 공식 `unitree_ros2` 커밋 `668d1ec`에서 가져왔습니다.

### C++ 수신기 빌드

SDK 루트에서 실행합니다. SDK2 설치 결과와 수신기 실행 파일은 모두 `build/`에 생성됩니다.

```bash
./scripts/build.sh go2
```

### Jetson에서 실행

Go2의 전원을 켜고 Jetson과 이더넷으로 연결합니다. 이 Jetson에서는 Go2 대역의 Jetson 로컬 IPv4 주소인 `192.168.123.99`를 지정합니다.

```bash
source /opt/ros/humble/setup.bash
ros2 launch ./src/rose_sensor_bringup/launch/go2_lowstate.launch.py local_ip:=192.168.123.99
```

직접 실행하려면 `./build/go2_lowstate 192.168.123.99`를 사용합니다. 수신기는 `Ctrl+C`로 종료할 때까지 실행됩니다.

### ROS 2 메시지 패키지 빌드

`ros2 topic echo` 등에서 `unitree_go` 메시지 타입을 사용할 때 실행합니다. ROS 2 Humble과 `ros-humble-rosidl-generator-dds-idl`이 필요합니다.

```bash
source /opt/ros/humble/setup.bash
colcon --log-base build/ros-log build --base-paths src/unitree_go \
  --build-base build/ros-build --install-base build/ros-install \
  --packages-select unitree_go
source build/ros-install/local_setup.bash
ros2 interface show unitree_go/msg/LowState
```

### Go2 Wi-Fi 브리지와 기록

유선 도메인 0의 `/lowstate`를 Wi-Fi 도메인 23의 `/go2/lowstate`로 전달할 때 사용합니다.
Jetson과 PC에서 각각 ROS 환경과 의존성을 준비하고 SDK 루트에서 빌드합니다.

```bash
sudo apt install ros-humble-rosidl-generator-dds-idl ros-humble-rmw-cyclonedds-cpp ros-humble-rosbag2
./scripts/build.sh bridge
```

```bash
# Jetson
./scripts/run.sh bridge publish

# PC에서 조회 또는 10초 기록
./scripts/run.sh bridge view --screen
./scripts/run.sh bridge record 10 --storage sqlite3 --output ./data
```

기본 기록 형식 MCAP에는 `ros-humble-rosbag2-storage-mcap`이 필요합니다. 첫 메시지부터 기록 시간을 계산하며 10초 동안 첫 메시지가 없으면 종료합니다.
기존 `src/db_collector/scripts/jetson_lowstate.py`로 기록할 때는 기본 저장 위치 `src/db_collector/data`가 유지됩니다.

브리지 명령은 [network.yaml](src/rose_sensor_bringup/config/network.yaml)에서 주소와 도메인을 읽습니다. 두 장치에서 `wifi_ip` 또는 `JETSON_IP`를 같은 Jetson 주소로 지정하세요.
설치된 패키지는 `source build/ros-install/local_setup.bash` 후 `ros2 run rose_go2_bridge lowstate`로 실행합니다.
설치본에서는 빌드할 때 복사한 설정을 사용하며 `ROSE_NETWORK_CONFIG`로 별도 파일을 지정할 수 있습니다.

장비 없이 두 루프백 도메인에서 합성 상태 전달과 SQLite 기록을 검사합니다.

```bash
source /opt/ros/humble/setup.bash
source build/ros-install/local_setup.bash
python3 tests/check_go2_bridge.py
```

## Go2와 Livox MID-360 함께 수신

```bash
source /opt/ros/humble/setup.bash
source build/livox-install/local_setup.bash
ros2 launch ./src/rose_sensor_bringup/launch/go2_mid360.launch.py
```

런치는 Go2 상태를 `/go2/lowstate`에 계속 발행하고, MID-360 드라이버는
`/livox/lidar`와 `/livox/imu`를 계속 발행합니다. 다른 터미널에서
아래와 같이 확인할 수 있습니다.

```bash
source /opt/ros/humble/setup.bash
source build/ros-install/local_setup.bash
export ROS_DOMAIN_ID=0 ROS_LOCALHOST_ONLY=0 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface address="192.168.123.99"/></Interfaces></General></Domain></CycloneDDS>'

ros2 topic list --no-daemon --spin-time 3 -t
ros2 topic echo /go2/lowstate --qos-reliability best_effort --field foot_force --once
ros2 topic echo /livox/lidar --qos-reliability best_effort --field width --once
```

## 셸 스크립트로 실행

SDK 루트에서 필요한 스크립트 하나를 실행합니다.

```bash
./sh_folder/run_lidar.sh       # MID-360만 실행
./sh_folder/run_go2.sh         # Go2 상태 스트리밍
./sh_folder/run_go2_lidar.sh   # Go2와 MID-360 스트리밍
```

스트리밍을 종료하려면 `Ctrl+C`를 누릅니다.
`local_ip:=192.168.123.99` 등 런치 인자를 스크립트 뒤에 추가할 수 있습니다.

LiDAR만 연결할 때 `run_lidar.sh`는 Jetson의 LiDAR 주소 `192.168.1.50`를 DDS에도 사용합니다. Go2 전용 및 동시 런치는 DDS에 Go2 대역 주소 `192.168.123.99`를 사용합니다.

## MID-360 데이터를 Wi-Fi로 발행

MID-360 센서(`192.168.1.164`)는 Jetson의 유선 주소(`192.168.1.50`)로 데이터를 보냅니다. Jetson은 Wi-Fi 주소(`192.168.0.54`)에서 ROS 2 도메인 `0`으로 `/livox/lidar`와 `/livox/imu`를 계속 발행합니다. Go2는 꺼 둔 상태에서도 실행할 수 있습니다.

SDK 루트에서 다음 명령을 실행합니다.

```bash
bash sh_folder/publish_mid360_data.sh
```

같은 설정을 직접 지정하려면 `./sh_folder/run_lidar.sh local_ip:=192.168.0.54`를 사용합니다. `local_ip`는 ROS 2 DDS의 발행 주소이고, 센서 데이터를 받는 유선 주소는 [MID-360 설정](src/rose_sensor_bringup/config/mid360.json)에 있습니다.

Jetson의 다른 터미널에서 Wi-Fi 인터페이스를 선택해 확인합니다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=0 ROS_LOCALHOST_ONLY=0 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface address="192.168.0.54"/></Interfaces></General></Domain></CycloneDDS>'

ros2 topic list --no-daemon --spin-time 3 -t
ros2 topic echo /livox/lidar sensor_msgs/msg/PointCloud2 --qos-reliability best_effort --field width --once
ros2 topic echo /livox/imu sensor_msgs/msg/Imu --qos-reliability best_effort --field angular_velocity --once
```

같은 Wi-Fi에 연결된 다른 PC에서 구독할 때도 도메인 `0`을 사용하고, 위 DDS 설정의 주소에는 그 PC의 Wi-Fi IPv4를 넣습니다. 두 토픽의 실제 데이터 수신은 Jetson에서 확인했습니다.
