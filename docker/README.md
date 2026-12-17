# Jetson에서 ROS 2 Jazzy 센서 실행

Jetson에 Docker Engine과 Compose v2 이상이 필요합니다. JetPack과 호스트의 ROS는
그대로 사용합니다. 다음 명령은 Jetson의 `rose_sensor_sdk` 디렉터리에서 실행합니다.

## 빌드 및 장치 없는 테스트

```bash
cd ~/ROSE-System/rose_sensor_sdk
./docker/build.sh
./docker/run.sh self-test
```

Jetson에서 빌드하면 ARM64용 `rose-sensors:jazzy` 이미지가 생성됩니다. 빌드 중 메모리가
부족하면 `BUILD_JOBS=1 ./docker/build.sh`를 사용하세요. `self-test`는 외부 네트워크와
센서 장치를 연결하지 않고 합성 영상 61프레임을 발행하고 구독합니다. 기본 출력은
`/camera/image`의 1920×640 `bgr8` 영상입니다.

## 실제 센서 연결

1. `ip -br -4 addr`로 PC와 통신할 **Jetson의 IPv4 주소**를 확인합니다.
   [mid360.json](../src/launch/config/mid360.json)에는 별도로 LiDAR 수신용 Jetson
   유선 IP(기본 `192.168.1.50`)와 MID-360 IP(기본 `192.168.1.164`)를 지정합니다.
2. X5를 사용할 때는 Webcam 모드로 연결하고 `v4l2-ctl --list-devices`로 캡처 장치를
   찾습니다. `v4l2-ctl -d /dev/videoN --list-formats-ext`로 MJPG 2880×1440, 30 fps를 확인합니다.
3. 기존에 같은 센서를 사용하는 발행기를 종료합니다. 아래 예시 주소와 장치를 실제 값으로
   바꿉니다. `lidar`만 실행할 때는 `X5_DEVICE`를 생략할 수 있습니다.

```bash
export JETSON_IP=192.168.0.54
export X5_DEVICE=/dev/video2
./docker/run.sh lidar # lidar + IMU
./docker/run.sh camera # camera
./docker/run.sh both # lidar, IMU, camera (ALL)
```

먼저 PC의 `ROSE-System`에서 `./rose_navigation/check_mid360.sh`로 수신을 확인합니다.
Jetson에서 `Ctrl+C`로 종료한 뒤 원하는 모드 하나를 실행합니다.

| Jetson 명령 | PC에서 구독할 토픽 |
| --- | --- |
| `./docker/run.sh lidar` | `/lidar/scan`, `/imu/data` |
| `./docker/run.sh camera` | `/camera/image` |
| `./docker/run.sh both` | `/lidar/scan`, `/imu/data`, `/camera/image` |

PC와 Jetson은 기본적으로 `ROS_DOMAIN_ID=1`과 `rmw_cyclonedds_cpp`를 사용합니다.
환경 변수를 저장하려면 [예시](.env.example)를 `docker/.env`로 복사한 뒤 수정합니다.
셸의 `export` 값이 파일보다 우선합니다. `docker/.env`는 Git에 포함되지 않습니다.

## 마운트와 변경 반영

| 항목 | 동작 |
| --- | --- |
| 센서 설정 | [src/launch/config](../src/launch/config/)를 `/sensor/src/launch/config`에 읽기 전용으로 연결합니다. JSON 또는 YAML 변경 후 컨테이너를 다시 실행합니다. |
| MID-360 | 호스트 네트워크를 사용해 유선 UDP를 수신하고 PC에 ROS 2 토픽을 발행합니다. |
| X5 | `camera`와 `both`에서만 `X5_DEVICE` 장치 하나를 컨테이너의 `/dev/video0`에 연결합니다. USB 재연결 후 장치 번호를 확인하세요. |
| 소스 및 빌드 결과 | 소스와 실행 파일은 이미지에 포함됩니다. C++ 코드, launch 파일, Dockerfile 변경 시 `./docker/build.sh`로 다시 빌드합니다. |

별도의 `-v`, `--privileged`, 전체 `/dev` 연결은 필요 없습니다. SDK 전체를
`/sensor`에 마운트하면 이미지에서 빌드한 `/sensor/install`이 가려집니다.
