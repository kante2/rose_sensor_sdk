// Copyright 2026
// SPDX-License-Identifier: Apache-2.0
// Adapted from asa-naki/insta360_x5_ros2: raw SensorDataQoS publisher,
// startup parameters, and single-threaded mode changes and watchdog.
#include "insta360_x5_ros2/insta360_x5_node.hpp"

#include <cstring>
#include <stdexcept>
#include <utility>

namespace insta360_x5_ros2
{
using namespace std::chrono_literals;

Insta360X5Node::Insta360X5Node(const rclcpp::NodeOptions & options)
: rclcpp::Node("insta360_x5_node", options)
{
  config_.device = declare_parameter<std::string>("device", "");
  config_.test_pattern = declare_parameter<bool>("test_pattern", false);
  config_.output_width = declare_parameter<int>("output_width", 1920);
  config_.output_height = declare_parameter<int>("output_height", 640);
  config_.vertical_fov_deg = declare_parameter<double>("vertical_fov_deg", 120.0);
  frame_id_ = declare_parameter<std::string>("frame_id", "insta360_link");
  if (!config_.test_pattern && config_.device.empty()) {
    throw std::invalid_argument("Specify a UVC device or use the ROSE launch file for detection");
  }
  current_mode_ = registry_.get("equirectangular").value();
}

Insta360X5Node::~Insta360X5Node()
{
  camera_.stop();
}

void Insta360X5Node::init()
{
  if (config_.test_pattern) {
    RCLCPP_WARN(get_logger(), "TEST PATTERN: synthetic images only, camera disabled");
  }
  rclcpp::SensorDataQoS qos;
  if (declare_parameter<bool>("reliable", false)) {
    qos.reliable();  // Also serve the existing RViz Reliable image display.
  }
  full_pub_ = create_publisher<sensor_msgs::msg::Image>("image", qos);
  camera_.set_full_callback([this](const FrameView & fv) {on_full_frame(fv);});

  get_mode_srv_ = create_service<srv::GetCameraMode>(
    "get_mode", [this](srv::GetCameraMode::Request::SharedPtr,
      srv::GetCameraMode::Response::SharedPtr res) {
      res->current_mode = current_mode_.name;
      res->available_modes = registry_.available_modes();
    });
  set_mode_srv_ = create_service<srv::SetCameraMode>(
    "set_mode", [this](srv::SetCameraMode::Request::SharedPtr req,
      srv::SetCameraMode::Response::SharedPtr res) {
      const auto mode = registry_.get(req->mode);
      if (!mode) {
        res->message = "Unknown mode: " + req->mode;
      } else if (!start_camera(*mode)) {
        res->message = "Failed to start " + req->mode + ", restoring previous mode";
        start_camera(current_mode_);
      } else {
        res->success = true;
        res->message = "OK";
      }
      res->current_mode = current_mode_.name;
    });

  if (!start_camera(current_mode_)) {
    throw std::runtime_error("Cannot start X5 at " + config_.device +
      ". Check Webcam mode, access permissions and MJPEG 2880x1440 at 30 fps");
  }
  diag_updater_ = std::make_unique<diagnostic_updater::Updater>(this);
  diag_updater_->setHardwareID(config_.test_pattern ? "test_pattern" : config_.device);
  diag_updater_->add("insta360_x5", this, &Insta360X5Node::diag_status);
  watchdog_ = create_wall_timer(1s, [this]() {check_camera();});
}

bool Insta360X5Node::start_camera(const CameraMode & mode)
{
  if (!camera_.start(mode, config_)) {return false;}
  current_mode_ = mode;
  frames_ = 0;
  last_frame_ = last_check_ = Clock::now();
  const auto output = compute_output_dims(mode, config_);
  RCLCPP_INFO(get_logger(), "%s %ux%u@%u -> %s %dx%d bgr8",
    mode.name.c_str(), mode.width, mode.height, mode.fps, full_pub_->get_topic_name(),
    output.width, output.height);
  return true;
}

void Insta360X5Node::on_full_frame(const FrameView & fv)
{
  if (!rclcpp::ok()) {return;}
  auto img = std::make_unique<sensor_msgs::msg::Image>();
  img->header.stamp = now();
  img->header.frame_id = frame_id_;
  img->width = fv.width;
  img->height = fv.height;
  img->encoding = "bgr8";
  img->is_bigendian = 0;
  img->step = fv.width * 3;
  img->data.resize(static_cast<size_t>(img->step) * fv.height);
  for (int row = 0; row < fv.height; ++row) {
    std::memcpy(img->data.data() + row * img->step, fv.data + row * fv.stride, img->step);
  }
  full_pub_->publish(std::move(img));
  ++frames_;
}

void Insta360X5Node::check_camera()
{
  const auto t = Clock::now();
  const auto count = frames_.exchange(0);
  measured_fps_ = count / std::chrono::duration<double>(t - last_check_).count();
  last_check_ = t;
  if (count) {last_frame_ = t;}
  if (camera_.failed() || t - last_frame_ >= 5s) {
    RCLCPP_WARN(get_logger(), "X5 stream interrupted, restarting");
    start_camera(current_mode_);
  }
}

void Insta360X5Node::diag_status(diagnostic_updater::DiagnosticStatusWrapper & stat)
{
  const auto output = compute_output_dims(current_mode_, config_);
  stat.add("current_mode", current_mode_.name);
  stat.add("width", output.width);
  stat.add("height", output.height);
  stat.add("measured_fps", measured_fps_);
  stat.add("target_fps", current_mode_.fps);
  if (Clock::now() - last_frame_ >= 5s) {
    stat.summary(diagnostic_msgs::msg::DiagnosticStatus::ERROR, "No frames");
  } else if (measured_fps_ < 0.7 * current_mode_.fps) {
    stat.summary(diagnostic_msgs::msg::DiagnosticStatus::WARN, "Low frame rate");
  } else {
    stat.summary(diagnostic_msgs::msg::DiagnosticStatus::OK, "OK");
  }
}
}  // namespace insta360_x5_ros2
