# Jetson에서 ROS 2 Jazzy 센서 실행

Jetson에 Docker Engine과 Compose v2 이상이 필요합니다. JetPack과 호스트의 ROS는
그대로 사용합니다. 다음 명령은 Jetson의 `rose_sensor_sdk` 디렉터리에서 실행합니다.

## 빌드 및 장치 없는 테스트

```bash
cd ~/ROSE-System/rose_sensor_sdk
./docker/build.sh
./docker/compile.sh
./docker/run.sh self-test
```

Jetson에서 `build.sh`를 실행하면 ARM64용 Jazzy 의존성 이미지가 생성됩니다. `compile.sh`는 마운트된 SDK를 별도 컨테이너에서 컴파일합니다. 메모리가
부족하면 `BUILD_JOBS=1 ./docker/compile.sh`를 사용하세요. `self-test`는 외부 네트워크와
센서 장치를 연결하지 않고 합성 영상 61프레임을 발행하고 구독합니다. 그다음 두 도메인 사이의 모의 Go2 LowState 전달과 rosbag 읽기를 검사합니다. 기본 영상 출력은
`/camera/image/compressed`의 2880×1440 JPEG입니다.

컴파일 후 장치를 열지 않고 센서 패키지의 설치 경로와 실행 인자를 확인할 수 있습니다.

```bash
docker compose -f docker/docker-compose.yml run --rm sensors --show-args
```

출력의 `lidar_config` 기본 경로가 `/sensor/install/rose_sensor_bringup/share/rose_sensor_bringup/config/mid360.json`인지 확인하세요.

## 실제 센서 연결

1. `ip -br -4 addr`로 PC와 통신할 **Jetson의 IPv4 주소**를 확인합니다.
   [mid360.json](../src/rose_sensor_bringup/config/mid360.json)에는 별도로 LiDAR 수신용 Jetson
   유선 IP(기본 `192.168.1.50`)와 MID-360 IP(기본 `192.168.1.164`)를 지정합니다.
2. X5를 사용할 때는 Webcam 모드로 연결하고 `v4l2-ctl --list-devices`로 캡처 장치를
   찾습니다. `v4l2-ctl -d /dev/videoN --list-formats-ext`로 MJPG 2880×1440, 30 fps를 확인합니다.
3. [Jetson 설정 저장](../README.md#2-네트워크와-카메라-설정-저장)에 따라 `docker/.env`에
   `JETSON_IP`, `ROS_DOMAIN_ID`, `X5_DEVICE`, `CAMERA_TRANSPORT`를 입력합니다.
   `X5_DEVICE=auto`는 `/dev/v4l/by-id/`에서 X5의 `video-index0` 장치 하나를 찾습니다.
   여러 대를 연결했거나 ID 링크가 없으면 확인한 캡처 경로를 직접 지정하세요.
   `unset X5_DEVICE`를 실행하면 Compose가 `docker/.env`의 값을 다시 읽습니다.
   `lidar`만 실행할 때는 `X5_DEVICE`를 생략할 수 있습니다.

같은 센서를 사용하는 기존 발행기를 종료한 뒤 아래 모드 중 하나만 실행합니다.
예를 들어 세 가지 토픽을 모두 발행하려면 다음 명령을 사용합니다.

```bash
./docker/run.sh both
```

| Jetson 명령 | 노트북에서 구독할 토픽 (기본 압축 모드) |
| --- | --- |
| `./docker/run.sh lidar` | `/lidar/scan`, `/imu/data` |
| `./docker/run.sh camera` | `/camera/image/compressed` |
| `./docker/run.sh both` | `/lidar/scan`, `/imu/data`, `/camera/image/compressed` |
| `./docker/run.sh go2` | `/go2/lowstate` |
| `./docker/run.sh all` | `both`의 세 토픽과 `/go2/lowstate` |

PC와 Jetson은 기본적으로 `ROS_DOMAIN_ID=1`과 `rmw_cyclonedds_cpp`를 사용합니다.
발행 터미널을 열어 둔 채 [노트북에서 원본 토픽과 RViz2를 확인](../README.md#노트북에서-토픽과-rviz2-확인)하세요.
모드를 바꾸려면 Jetson 발행 터미널에서 `Ctrl+C`로 종료한 뒤 원하는 명령을 실행합니다.

## Go2 상태 수신

`go2`와 `all`은 `rose_go2_bridge`로 유선 도메인 0의 `/lowstate`를 내비게이션 도메인(기본 1)의 `/go2/lowstate`로 전달합니다. 보행 제어나 속도 명령은 시작하지 않습니다.
`JETSON_IP`는 노트북과 통신하는 주소이고, `GO2_IP`는 **Jetson에 할당한 Go2 쪽 유선 주소**입니다. 비우면 `network.yaml`의 `go2_ip`(기본 `192.168.123.99`)를 사용합니다. Go2 본체 주소와 구분하세요.
Go2 없이 MID-360과 X5만 사용할 때는 `both`를 선택합니다. 같은 센서의 호스트 발행기와 동시에 실행하지 마세요.

`all` 또는 `go2` 실행 중 Jetson의 다른 터미널에서 수신을 확인합니다.

```bash
docker exec rose-sensors bash -c 'source /opt/ros/jazzy/setup.bash && source /sensor/install/local_setup.bash && ros2 topic echo /go2/lowstate unitree_go/msg/LowState --qos-reliability best_effort --field tick --once'
```

## MID-360 전송량

내비게이션의 `/lidar/scan` 발행기와 COM의 SLAM 구독기는 모두 `RELIABLE`, `KEEP_LAST`, 깊이 5를 사용합니다. 10 Hz에서 5개는 약 0.5초 분량이며 전송 지연의 상한을 보장하지 않습니다. IMU와 수집 모드의 QoS는 기존 설정을 유지합니다.

내비게이션 모드의 `/lidar/scan`은 기본적으로 `LIDAR_POINT_PERCENT=60`을 사용합니다. 발행 전 각 레이저 라인에서 다섯 점 중 세 점을 남기고 스캔 첫 점과 마지막 점을 유지합니다. 발행 주기, 시각, 태그, 라인 번호와 IMU는 그대로입니다. `point_num`은 실제 전송 점 수입니다. 수집 모드에는 적용하지 않습니다.

`LIDAR_POINT_PERCENT`에는 1~100 사이의 정수를 지정합니다. 2만 점을 기준으로 60은 약 1만 2천 점, 50은 약 1만 점, 100은 원본에 해당합니다. 기존 `LIDAR_POINT_STRIDE` 대신 이 설정을 사용하세요.

드라이버 소스 변경 후에는 Jetson에서 기존 발행을 종료하고 `./docker/compile.sh`를 한 번 실행합니다. 이후 `docker/.env`에서 값을 바꿀 때는 발행기만 재시작합니다. SLAM이 불안정하면 `LIDAR_POINT_PERCENT=100 ./docker/run.sh both`로 원본 밀도를 복구하세요. 같은 장치에서 Docker와 호스트 실행 스크립트는 중복 실행을 검사합니다.

## 카메라 전송 방식

`./docker/run.sh both`는 LiDAR, IMU, X5를 함께 시작합니다. 카메라 형식은
`docker/.env`의 `CAMERA_TRANSPORT`에서 따로 설정합니다. 변경 후 컨테이너를 다시 시작하세요.

| CAMERA_TRANSPORT | Jetson 발행 |
| --- | --- |
| `compressed` (기본) | `/camera/image/compressed` (원본 JPEG) |
| `raw` | `/camera/image` (1920×640 bgr8) |
| `both` (비교용) | 두 토픽 |

[노트북에서 비압축 영상을 받으려면](../README.md#노트북에서-영상-받기) 별도 디코더를 사용하거나 Jetson에서 `raw` 모드를 선택하세요.
센서 두 대의 시각 비교 전에 양쪽 컴퓨터의 시계를 동기화하세요.

## Jetson 화면에서 컨테이너의 Jazzy RViz2 열기

`./docker/run.sh both`를 실행해 둔 채 Jetson 그래픽 데스크톱의 **새 터미널**에서 실행합니다.

```bash
cd ~/ROSE-System/rose_sensor_sdk
./docker/rviz.sh
```

이 명령은 실행 중인 `rose-sensors` 안에서 Jetson 사용자 권한으로 `rose-rviz`를 실행합니다.
호스트 네트워크로 로컬 X11 디스플레이에 연결하며 소프트웨어 렌더링을 사용합니다.
RViz2 플러그인이 아래 원본 토픽을 직접 구독합니다. 창을 닫아도 센서 발행은 계속됩니다.
기존 이미지에서 전환할 때는 위의 최초 빌드와 컴파일을 모두 진행하세요.

| 원본 토픽 | 메시지 타입 | RViz2 표시 방식 |
| --- | --- | --- |
| `/lidar/scan` | `livox_ros_driver2/msg/CustomMsg` | `rose_sensor_view/Livox`로 3D 점군 표시 |
| `/imu/data` | `sensor_msgs/msg/Imu` | `rose_sensor_view/Imu`로 가속도와 각속도의 XYZ 값 표시 |
| `/camera/image/compressed` | `sensor_msgs/msg/CompressedImage` | Image, 전체 구면 JPEG |
| `/camera/image` (raw 또는 both 모드) | `sensor_msgs/msg/Image` | Image, 120° 파노라마 |

고정 좌표계는 `livox_frame`입니다. IMU 수치는 드라이버 원본 값이며 자세 추정은 하지 않습니다.
센서 하나만 실행한 경우 해당 센서의 표시 항목만 갱신됩니다.

## 마운트와 변경 반영

SDK 루트에서 실행합니다. 기존 발행기와 RViz를 종료한 뒤 변경 내용을 적용하세요.
예전 소스 내장 이미지에서 전환할 때는 `./docker/build.sh`와 `./docker/compile.sh`를 순서대로 실행합니다.

| 변경 내용 | 다시 실행하기 전에 필요한 작업 |
| --- | --- |
| Dockerfile 또는 시스템 의존성 | `./docker/build.sh` 후 `./docker/compile.sh` |
| 드라이버, Go2 브리지, 메시지, launch, RViz 소스 | `./docker/compile.sh` |
| `docker/.env` 또는 `src/rose_sensor_bringup/config/` | 재컴파일 없이 다시 실행 |

`./docker/run.sh`는 이미지 버전과 컴파일한 소스를 따로 검사합니다.
`git pull` 후 소스가 달라지면 컴파일 명령을 안내합니다. 실행 중인 노드는 자동으로 교체되지 않습니다.

| 호스트 (SDK 기준) | 컨테이너 | 접근 |
| --- | --- | --- |
| `src/`, `third_party/`, `tests/` | `/sensor/src`, `/sensor/third_party`, `/sensor/tests` | 읽기 전용 |
| `docker/entrypoint.sh` | `/sensor/entrypoint.sh` | 읽기 전용 |
| `build/jetson/`, `log/jetson/` | `/sensor/build`, `/sensor/log` | 컴파일할 때만 읽기·쓰기 |
| `install/jetson/` | `/sensor/install` | 컴파일 중 읽기·쓰기, 실행 중 읽기 전용 |
| `src/rose_sensor_bringup/config/` | `/sensor/install/rose_sensor_bringup/share/rose_sensor_bringup/config` | 실행 중 읽기 전용 |

컴파일은 호스트 사용자 권한으로 실행됩니다. 결과는 컨테이너가 종료된 뒤에도 남습니다.
Humble 빌드와 분리되어 있으며, 노트북과 Jetson은 각자 자기 장치에서 컴파일합니다.
`docker/.env`와 동일한 이름의 셸 환경 변수가 있으면 셸 값이 우선합니다.
`camera`, `both`, `all`은 지정한 X5 캡처 장치만 `/dev/video0`에 연결합니다.
