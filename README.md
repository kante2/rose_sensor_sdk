# ROSE Sensor SDK

Jetson에서 MID-360과 Insta360 X5를 발행합니다. PC의 내비게이션과 ROS 2 버전을
맞추려면 [Jazzy Docker 실행 안내](docker/README.md)를 따라 `./docker/build.sh`와
`./docker/run.sh`를 사용하세요. Docker가 센서 설정과 선택한 X5 장치를 연결합니다.

아래는 호스트의 ROS 2 Humble에서 실행하는 방법입니다. 동일한 센서를 Docker와
호스트에서 동시에 실행하지 마세요. Go2와 Scout의 [내비게이션 연결](#navigation-센서-발행)에는
MID-360 드라이버만 필요합니다. Unitree SDK2는 Go2 상태를 수신할 때 사용합니다.

## Insta360 X5 단독 영상 발행

X5를 USB 데이터 케이블로 연결하고 카메라에서 **Webcam 모드**를 선택합니다.
이 드라이버는 UVC와 GStreamer를 사용하므로 Insta360 Camera SDK가 필요 없습니다.
아래 명령은 `rose_sensor_sdk`에서 실행합니다. LiDAR, IMU, Navigation은 시작하지 않습니다.

### 빌드와 실행

Ubuntu 22.04와 ROS 2 Humble에서 처음 빌드할 때 필요한 패키지를 설치합니다.

```bash
sudo apt install libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good v4l-utils \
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

### 출력과 설정

| 항목 | 기본값 |
| --- | --- |
| 토픽과 타입 | `/camera/image` · `sensor_msgs/msg/Image` |
| 영상 | `bgr8` · 1920×640 · 행당 5760바이트 · 목표 30 Hz |
| QoS | Sensor Data · Best Effort · Volatile · Keep Last 5 |
| 프레임 ID | `insta360_link` |
| ROS 도메인 | `1` (예시 변경값 `domain_id:=7`) |

기본 해상도는 기존 인식 코드의 파노라마 폭 1920px과 수직 화각 120°를 기준으로
정했습니다. 구독 코드는 메시지의 실제 폭과 높이를 읽습니다. 입력이 360°×180°의
정방형도법 영상이라고 가정하고 위아래 240px씩 잘라 2880×960을 만든 뒤 1920×640으로
줄입니다. [설정 파일](src/launch/config/insta360_x5.yaml)의 폭, 높이, 수직 화각을
함께 변경할 수 있습니다. 예를 들어 전체 구면을 유지하려면 `1920`, `960`, `180.0`을
사용합니다. 다른 설정 파일은 `camera_config:=/절대경로/insta360_x5.yaml`로 지정합니다.
타임스탬프는 영상 처리 후 ROS 메시지를 만드는 시각입니다.

카메라에서 바로 발행한 영상을 [ROSE_Nav](../rose_navigation/ai_module/src/ROSE_Nav/)가
Best Effort로 구독합니다. PC에서 영상을 다시 디코딩할 필요가 없습니다.
RViz의 Image 표시가 Reliable이면 실행 스크립트에 `reliable:=true`를 추가하거나
RViz에서 Best Effort를 선택합니다. 다른 터미널에서 입력을 확인합니다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=1
ros2 topic info /camera/image -v
ros2 topic echo /camera/image --qos-reliability best_effort --once --no-arr
ros2 topic hz /camera/image
```

### 카메라 없이 확인

다음 테스트는 로컬 전용 도메인 104에서 가상 MJPEG 영상을 발행하고 61프레임을
구독해 크기와 인코딩을 확인한 뒤 종료합니다. 수동으로 테스트 영상을 보려면
`ROS_LOCALHOST_ONLY=1 ./sh_folder/publish_insta360_data.sh test_pattern:=true domain_id:=104`를
실행하고 구독 터미널도 같은 환경으로 맞춥니다. 기본 실행은 카메라가 없으면 종료합니다.

```bash
source /opt/ros/humble/setup.bash
ctest --test-dir build/insta360-build/insta360_x5_ros2 --output-on-failure
python3 -m unittest discover -s tests -p 'test_insta360*.py'
python3 tests/check_insta360_stream.py
```

[드라이버 소스](src/insta360_x5_ros2)는
[asa-naki/insta360_x5_ros2 커밋 d9b27ef](https://github.com/asa-naki/insta360_x5_ros2/tree/d9b27ef285356d061ef6a324d6e876bdd57ce5a5)를
바탕으로 수정했습니다. 모드 정의와 서비스는 유지하고 영상 출력은 단일 비압축 토픽으로
구성했습니다. 카메라 시작과 복구는 ROS 실행 스레드에서 처리해 상태 콜백의 중복 잠금을
제거했습니다. 원본 [Apache 2.0 라이선스](src/insta360_x5_ros2/LICENSE)를 포함합니다.

## Unitree Go2 상태 수신

Jetson에서 Unitree SDK2로 DDS 도메인 `0`의 `rt/lowstate`를 구독합니다. 이 토픽은 ROS 2에서 `/lowstate`로 표시됩니다. 수신기는 전체 LowState 메시지를 Jetson의 `/go2/lowstate` 토픽으로 계속 발행합니다. 모터 명령은 발행하지 않습니다.

## 소스 위치

| 경로 | 용도 |
| --- | --- |
| `src/unitree_sdk2/` | C++ 수신기에 사용하는 Unitree SDK2 |
| `src/unitree_go/` | ROS 2에서 `unitree_go/msg/LowState`를 쓰기 위한 메시지 패키지 |
| `src/go2_lowstate.cpp` | Go2 상태 수신기 |

두 의존성 소스는 저장소에 포함되어 있습니다. SDK2는 공식 `unitree_sdk2` 커밋 `b7fec60`, 메시지 패키지는 공식 `unitree_ros2` 커밋 `668d1ec`에서 가져왔습니다.

## C++ 수신기 빌드

저장소 루트에서 실행합니다. SDK2 설치 결과와 수신기 실행 파일은 모두 `build/`에 생성됩니다.

```bash
cmake -S src/unitree_sdk2 -B build/sdk2-build \
  -DBUILD_EXAMPLES=OFF -DCMAKE_INSTALL_PREFIX="$PWD/build/sdk2-install"
cmake --install build/sdk2-build
cmake -S . -B build -Dunitree_sdk2_DIR="$PWD/build/sdk2-install/lib/cmake/unitree_sdk2"
cmake --build build
```

## Jetson에서 실행

Go2의 전원을 켜고 Jetson과 이더넷으로 연결합니다. 이 Jetson에서는 Go2 대역의 Jetson 로컬 IPv4 주소인 `192.168.123.99`를 지정합니다.

```bash
source /opt/ros/humble/setup.bash
ros2 launch ./src/launch/go2_lowstate.launch.py local_ip:=192.168.123.99
```

직접 실행하려면 `./build/go2_lowstate 192.168.123.99`를 사용합니다. 수신기는 `Ctrl+C`로 종료할 때까지 실행됩니다.

## ROS 2 메시지 패키지 빌드

`ros2 topic echo` 등에서 `unitree_go` 메시지 타입을 사용할 때 실행합니다. ROS 2 Humble과 `ros-humble-rosidl-generator-dds-idl`이 필요합니다.

```bash
source /opt/ros/humble/setup.bash
colcon --log-base build/ros-log build --base-paths src/unitree_go \
  --build-base build/ros-build --install-base build/ros-install \
  --packages-select unitree_go
source build/ros-install/local_setup.bash
ros2 interface show unitree_go/msg/LowState
```

## Livox MID-360 드라이버 빌드

MID-360 드라이버와 SDK 소스는 각각 `src/livox_ros_driver2/`와
`src/Livox-SDK2/`에 포함되어 있습니다. 드라이버는 빌드할 때 옆 폴더의 SDK를
함께 컴파일합니다. 두 소스는 `hajaemingood/lidar-camera-odometry`의
`LiDAR` 브랜치 커밋 `864d13a`에서 가져왔습니다.

Jetson의 `~/ROSE-System/rose_sensor_sdk`에서 의존성을 설치하고 드라이버를 빌드합니다.

```bash
sudo apt install libpcl-dev ros-humble-pcl-conversions ros-humble-rmw-cyclonedds-cpp
./sh_folder/build_mid360.sh
```

기본 설정에서 Jetson의 유선 수신 IP는 `192.168.1.50`, 센서 IP는 `192.168.1.164`입니다.
Jetson에서 `ip -br -4 addr`로 유선 IP를 확인하고 [MID-360 설정](src/launch/config/mid360.json)의
`MID360.host_net_info`와 `lidar_configs[0].ip`를 실제 장비 주소에 맞춥니다.
Go2와 MID-360을 한 포트에 연결하는 경우 두 장비가 같은 유선
스위치에 연결되어 있어야 합니다.

## Navigation 센서 발행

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
추가하세요. X5의 비압축 영상만으로 30 Hz에서 약 885 Mbit/s가 필요합니다.
Jetson과 PC 사이에 대역폭이 부족하면 X5를 PC에 직접 연결해 단독 발행기를 실행할 수 있습니다.

| 실행 스크립트 | ROS 도메인 | LiDAR | IMU |
| --- | --- | --- | --- |
| `publish_navigation_data.sh` | `1` | `/lidar/scan` · `livox_ros_driver2/msg/CustomMsg` | `/imu/data` · `sensor_msgs/msg/Imu` |
| `publish_mid360_data.sh` | `0` | `/livox/lidar` · `sensor_msgs/msg/PointCloud2` | `/livox/imu` · `sensor_msgs/msg/Imu` |

Navigation 모드는 Go2 상태 수신기나 구동기를 실행하지 않습니다.
`local_ip`는 PC와 통신하는 **Jetson의 네트워크 주소**입니다. 센서 수신용 유선 주소와
LiDAR 주소는 [mid360.json](src/launch/config/mid360.json)에서 관리합니다.
별도 설정 파일은 `lidar_config:=/절대경로/mid360.json`으로 지정할 수 있습니다.

PC에서 [실기체 워크스페이스](../rose_navigation/autonomy_stack_mecanum_wheel_platform/iros_workshop/README.md#pc에서-빌드)를 빌드했다면 호스트에서 아래 명령으로 두 입력, 위치, 점군과 지형을 한꺼번에 확인합니다. [점검 절차](../rose_navigation/README.md#livox-mid-360-실물-점검)에는 주소 설정과 오류 확인 방법이 있습니다.

```bash
cd ~/ROSE-System
./rose_navigation/check_mid360.sh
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

### 장비 없이 실행 설정 확인

드라이버 빌드 후 SDK 루트에서 아래 테스트를 실행하면 센서 프로세스를 시작하지 않고
두 모드의 토픽, 메시지 형식 설정, 도메인, Go2 수신기 실행 여부를 확인합니다.

```bash
source /opt/ros/humble/setup.bash
source build/livox-install/local_setup.bash
python3 -m unittest discover -s tests -v
```

## Go2와 Livox MID-360 함께 수신

```bash
source /opt/ros/humble/setup.bash
source build/livox-install/local_setup.bash
ros2 launch ./src/launch/go2_mid360.launch.py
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

저장소 루트에서 필요한 스크립트 하나를 실행합니다.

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

저장소 루트에서 다음 명령을 실행합니다.

```bash
bash sh_folder/publish_mid360_data.sh
```

같은 설정을 직접 지정하려면 `./sh_folder/run_lidar.sh local_ip:=192.168.0.54`를 사용합니다. `local_ip`는 ROS 2 DDS의 발행 주소이고, 센서 데이터를 받는 유선 주소는 [MID-360 설정](src/launch/config/mid360.json)에 있습니다.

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
