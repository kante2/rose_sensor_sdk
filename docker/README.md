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
`/camera/image/compressed`의 2880×1440 JPEG입니다.

빌드된 이미지에서 장치를 열지 않고 센서 패키지의 설치 경로와 실행 인자를 확인할 수 있습니다.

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

PC와 Jetson은 기본적으로 `ROS_DOMAIN_ID=1`과 `rmw_cyclonedds_cpp`를 사용합니다.
발행 터미널을 열어 둔 채 [노트북에서 원본 토픽과 RViz2를 확인](../README.md#노트북에서-토픽과-rviz2-확인)하세요.
모드를 바꾸려면 Jetson 발행 터미널에서 `Ctrl+C`로 종료한 뒤 원하는 명령을 실행합니다.

## 카메라 전송 방식

`./docker/run.sh both`는 LiDAR, IMU, X5를 함께 시작합니다. 카메라 형식은
`docker/.env`의 `CAMERA_TRANSPORT`에서 따로 설정합니다. 변경 후 컨테이너를 다시 시작하세요.

| CAMERA_TRANSPORT | Jetson 발행 | PC의 navigation.launch.py 인자 |
| --- | --- | --- |
| `compressed` (기본) | `/camera/image/compressed` (원본 JPEG) | `camera_transport:=compressed` (기본) |
| `raw` | `/camera/image` (1920×640 bgr8) | `camera_transport:=raw` |
| `both` (비교용) | 두 토픽 | `camera_transport:=both` |

[노트북 설정](../../rose_navigation/autonomy_stack_mecanum_wheel_platform/iros_workshop/README.md#x5-영상-수신)을
따라 노트북의 `rose_navigation`에서 `rose_camera_decoder`와 `rose_bringup`을 빌드하세요. 노트북에 센서 SDK를 복사할 필요는 없습니다. 압축 모드에서는 PC의 디코더가 기존 AI와 RViz용 `/camera/image`를
발행합니다. Jetson에서 이 비압축 토픽을 구독하면 Wi-Fi로 큰 영상이 돌아오므로 Jetson에서는
`/camera/image/compressed`를 확인하세요. 센서 두 대의 시각 비교 전에 양쪽 컴퓨터의 시계를 동기화하세요.

## Jetson 화면에서 컨테이너의 Jazzy RViz2 열기

`./docker/run.sh both`를 실행해 둔 채 Jetson 그래픽 데스크톱의 **새 터미널**에서 실행합니다.

```bash
cd ~/ROSE-System/rose_sensor_sdk
./docker/rviz.sh
```

이 명령은 실행 중인 `rose-sensors` 안에서 Jetson 사용자 권한으로 `rose-rviz`를 실행합니다.
호스트 네트워크로 로컬 X11 디스플레이에 연결하며 소프트웨어 렌더링을 사용합니다.
RViz2 플러그인이 아래 원본 토픽을 직접 구독합니다. 창을 닫아도 센서 발행은 계속됩니다.
RViz2가 포함되기 전에 만든 이미지는 먼저 `./docker/build.sh`로 갱신하고 센서 컨테이너를 다시 생성하세요.

| 원본 토픽 | 메시지 타입 | RViz2 표시 방식 |
| --- | --- | --- |
| `/lidar/scan` | `livox_ros_driver2/msg/CustomMsg` | `rose_sensor_view/Livox`로 3D 점군 표시 |
| `/imu/data` | `sensor_msgs/msg/Imu` | `rose_sensor_view/Imu`로 가속도와 각속도의 XYZ 값 표시 |
| `/camera/image/compressed` | `sensor_msgs/msg/CompressedImage` | Image, 전체 구면 JPEG |
| `/camera/image` (raw 또는 both 모드) | `sensor_msgs/msg/Image` | Image, 120° 파노라마 |

고정 좌표계는 `livox_frame`입니다. IMU 수치는 드라이버 원본 값이며 자세 추정은 하지 않습니다.
센서 하나만 실행한 경우 해당 센서의 표시 항목만 갱신됩니다.

## 마운트와 변경 반영

이미지를 다시 빌드해도 실행 중인 `rose-sensors`는 기존 이미지를 계속 사용합니다.
새 버전으로 전환할 때는 Jetson에서 `./docker/build.sh`와 `./docker/run.sh self-test`를 먼저 실행합니다.
그다음 기존 발행 터미널에서 `Ctrl+C`로 종료하고 `./docker/run.sh both` 등 사용하던 모드로 다시 시작하세요.
전환 중 센서 발행이 잠시 끊기며 해당 컨테이너의 셸과 RViz2 창이 닫힙니다.

| 항목 | 동작 |
| --- | --- |
| `docker/.env` | 다음 실행부터 적용됩니다. 현재 셸에 같은 이름으로 `export`한 값이 우선합니다. |
| 센서 설정 | [src/rose_sensor_bringup/config](../src/rose_sensor_bringup/config/)를 `/sensor/install/rose_sensor_bringup/share/rose_sensor_bringup/config`에 읽기 전용으로 연결합니다. JSON 또는 YAML 변경 후 컨테이너를 다시 실행합니다. |
| MID-360 | 호스트 네트워크를 사용해 유선 UDP를 수신하고 PC에 ROS 2 토픽을 발행합니다. |
| X5 | `camera`와 `both`에서만 `X5_DEVICE` 장치 하나를 컨테이너의 `/dev/video0`에 연결합니다. USB 재연결 후 장치 번호를 확인하세요. |
| 소스 및 빌드 결과 | 소스와 실행 파일은 이미지에 포함됩니다. C++ 코드, launch 파일, Dockerfile 변경 시 `./docker/build.sh`로 다시 빌드합니다. |

별도의 `-v`, `--privileged`, 전체 `/dev` 연결은 필요 없습니다. SDK 전체를
`/sensor`에 마운트하면 이미지에서 빌드한 `/sensor/install`이 가려집니다.
