// Copyright 2026
// SPDX-License-Identifier: Apache-2.0
// ROSE adaptation: publish sensor data, serialize state transitions.
#pragma once

#include <atomic>
#include <chrono>
#include <memory>
#include <string>

#include <diagnostic_updater/diagnostic_updater.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <sensor_msgs/msg/compressed_image.hpp>

#include "insta360_x5_ros2/gst_camera.hpp"
#include "insta360_x5_ros2/srv/get_camera_mode.hpp"
#include "insta360_x5_ros2/srv/set_camera_mode.hpp"

namespace insta360_x5_ros2
{
class Insta360X5Node : public rclcpp::Node
{
public:
  explicit Insta360X5Node(const rclcpp::NodeOptions & options = rclcpp::NodeOptions());
  ~Insta360X5Node() override;
  void init();

private:
  using Clock = std::chrono::steady_clock;
  bool start_camera(const CameraMode & mode);
  void on_full_frame(const FrameView & fv);
  void check_camera();
  void diag_status(diagnostic_updater::DiagnosticStatusWrapper & stat);

  CameraModeRegistry registry_;
  CameraMode current_mode_;
  GstCameraConfig config_;
  std::string frame_id_;
  std::atomic<int64_t> ros_base_ns_{0};
  rclcpp::Publisher<sensor_msgs::msg::CompressedImage>::SharedPtr jpeg_pub_;
  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr full_pub_;
  rclcpp::Service<srv::SetCameraMode>::SharedPtr set_mode_srv_;
  rclcpp::Service<srv::GetCameraMode>::SharedPtr get_mode_srv_;
  std::unique_ptr<diagnostic_updater::Updater> diag_updater_;
  rclcpp::TimerBase::SharedPtr watchdog_;

  // Count one branch only when publishing both formats. All camera control and mode
  // state belong to the default mutually exclusive ROS callback group.
  std::atomic<uint64_t> frames_{0};
  Clock::time_point last_check_;
  Clock::time_point last_frame_;
  double measured_fps_{0};
  GstCamera camera_;
};
}  // namespace insta360_x5_ros2
