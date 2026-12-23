# Build from the rose_sensor_sdk directory, on the target machine.
ARG ROS_IMAGE=ros:jazzy-ros-base-noble
FROM ${ROS_IMAGE}
USER root
SHELL ["/bin/bash", "-eo", "pipefail", "-c"]

RUN apt-get -o Acquire::Retries=3 update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential cmake git pkg-config python3-colcon-common-extensions \
        libapr1-dev libpcl-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev \
        gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
        gstreamer1.0-plugins-bad ros-jazzy-ament-cmake-auto ros-jazzy-rclcpp-components \
        ros-jazzy-pcl-conversions ros-jazzy-rosidl-default-generators \
        ros-jazzy-diagnostic-updater ros-jazzy-ros2launch ros-jazzy-rmw-cyclonedds-cpp \
        ros-jazzy-rclpy ros-jazzy-sensor-msgs \
    && rm -rf /var/lib/apt/lists/* \
    && gst-inspect-1.0 jpegparse >/dev/null

WORKDIR /sensor
COPY third_party/Livox-SDK2/ third_party/Livox-SDK2/
COPY src/livox_ros_driver2/ src/livox_ros_driver2/
COPY src/insta360_x5_ros2/ src/insta360_x5_ros2/

# The bundled Livox CMake selects rosidl_get_typesupport_target via HUMBLE_ROS.
# Both packages use Jazzy. GCC 13 needs <cstdint> for the bundled Livox SDK.
ARG BUILD_JOBS=2
RUN source /opt/ros/jazzy/setup.bash \
    && CMAKE_BUILD_PARALLEL_LEVEL="$BUILD_JOBS" MAKEFLAGS="-j$BUILD_JOBS" \
       colcon build --executor sequential \
         --base-paths src/livox_ros_driver2 src/insta360_x5_ros2 \
         --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
           -DCMAKE_CXX_STANDARD=17 -DHUMBLE_ROS=humble "-DCMAKE_CXX_FLAGS=-include cstdint" \
    && test -x install/livox_ros_driver2/lib/livox_ros_driver2/livox_ros_driver2_node \
    && test -x install/insta360_x5_ros2/lib/insta360_x5_ros2/insta360_x5_node \
    && rm -rf build log

# Keep the sensor build cached when the optional display changes.
RUN apt-get -o Acquire::Retries=3 update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ros-jazzy-rviz2 ros-jazzy-compressed-image-transport libgl1-mesa-dri \
    && rm -rf /var/lib/apt/lists/*
COPY src/rose_sensor_view/ src/rose_sensor_view/
RUN source /opt/ros/jazzy/setup.bash && source /sensor/install/local_setup.bash \
    && cmake -S /sensor/src/rose_sensor_view -B /tmp/rose-view -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/sensor/rviz-install \
    && cmake --build /tmp/rose-view \
    && cmake --install /tmp/rose-view \
    && rm -rf /tmp/rose-view
COPY --chmod=755 src/rose_sensor_view/jazzy.sh /usr/local/bin/rose-rviz

COPY src/rose_sensor_bringup/ src/rose_sensor_bringup/
RUN source /opt/ros/jazzy/setup.bash && source /sensor/install/local_setup.bash \
    && colcon build --base-paths src/rose_sensor_bringup \
    && rm -rf build log
COPY tests/ tests/
COPY --chmod=755 docker/entrypoint.sh /usr/local/bin/rose-sensors

ENV ROS_DOMAIN_ID=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp PYTHONDONTWRITEBYTECODE=1
RUN source /opt/ros/jazzy/setup.bash && source /sensor/install/local_setup.bash \
    && python3 -m unittest discover -s tests -p 'test_*_launch.py' -q \
    && /usr/local/bin/rose-sensors --show-args

ENTRYPOINT ["/usr/local/bin/rose-sensors"]
CMD ["--show-args"]
