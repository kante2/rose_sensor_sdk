# Build from the rose_sensor_sdk directory, on the target machine.
ARG ROS_IMAGE=ros:jazzy-ros-base-noble
FROM ${ROS_IMAGE}
USER root
SHELL ["/bin/bash", "-eo", "pipefail", "-c"]

RUN apt-get -o Acquire::Retries=3 update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --no-upgrade \
        build-essential cmake git pkg-config python3-colcon-common-extensions \
        ros-jazzy-rviz2 ros-jazzy-compressed-image-transport libgl1-mesa-dri qtbase5-dev \
        libapr1-dev libpcl-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev \
        gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
        gstreamer1.0-plugins-bad ros-jazzy-ament-cmake-auto ros-jazzy-rclcpp-components \
        ros-jazzy-pcl-conversions ros-jazzy-rosidl-default-generators \
        ros-jazzy-diagnostic-updater ros-jazzy-ros2launch ros-jazzy-rmw-cyclonedds-cpp \
        ros-jazzy-rclpy ros-jazzy-sensor-msgs ros-jazzy-geometry-msgs \
        ros-jazzy-rosbag2-py ros-jazzy-rosbag2-storage-default-plugins \
    && rm -rf /var/lib/apt/lists/* \
    && gst-inspect-1.0 jpegparse >/dev/null

WORKDIR /sensor
ENV ROS_DOMAIN_ID=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp PYTHONDONTWRITEBYTECODE=1
ARG ROSE_SDK_FINGERPRINT
LABEL io.rose.sensor-sdk.key="${ROSE_SDK_FINGERPRINT}"
ENTRYPOINT []
CMD ["bash"]
