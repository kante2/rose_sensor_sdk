// Copyright 2026
// SPDX-License-Identifier: Apache-2.0
// Adapted from asa-naki/insta360_x5_ros2: MJPEG and raw publishers,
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
  config_.transport = declare_parameter<std::string>("camera_transport", "compressed");
  if (config_.transport != "compressed" && config_.transport != "raw" &&
    config_.transport != "both")
  {
    throw std::invalid_argument("camera_transport must be compressed, raw or both");
  }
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
  qos.keep_last(1);
  if (declare_parameter<bool>("reliable", false)) {
    qos.reliable();  // Also serve the existing RViz Reliable image display.
  }
  if (config_.transport != "raw") {
    jpeg_pub_ = create_publisher<sensor_msgs::msg::CompressedImage>("image/compressed", qos);
  }
  if (config_.transport != "compressed") {
    full_pub_ = create_publisher<sensor_msgs::msg::Image>("image", qos);
  }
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
  camera_.stop();
  ros_base_ns_ = 0;
  if (!camera_.start(mode, config_)) {return false;}
  current_mode_ = mode;
  last_start_ = Clock::now();
  const auto output = compute_output_dims(mode, config_);
  if (jpeg_pub_) {
    RCLCPP_INFO(get_logger(), "%s %ux%u@%u -> %s JPEG passthrough",
      mode.name.c_str(), mode.width, mode.height, mode.fps, jpeg_pub_->get_topic_name());
  }
  if (full_pub_) {
    RCLCPP_INFO(get_logger(), "%s -> %s %dx%d bgr8", mode.name.c_str(),
      full_pub_->get_topic_name(), output.width, output.height);
  }
  return true;
}

void Insta360X5Node::on_full_frame(const FrameView & fv)
{
  if (!rclcpp::ok()) {return;}
  // Map the stream PTS to ROS time once per pipeline. Both branches of a
  // frame share a timestamp even when raw conversion lags behind the JPEG.
  auto stamp = now();
  if (GST_CLOCK_TIME_IS_VALID(fv.sample_time) && GST_CLOCK_TIME_IS_VALID(fv.running_time) &&
    !get_clock()->ros_time_is_active() && stamp.nanoseconds() > static_cast<int64_t>(fv.running_time))
  {
    int64_t zero = 0;
    ros_base_ns_.compare_exchange_strong(zero, stamp.nanoseconds() - fv.running_time);
    stamp = rclcpp::Time(ros_base_ns_.load() + static_cast<int64_t>(fv.sample_time),
      stamp.get_clock_type());
  }
  if (fv.jpeg_size) {
    auto jpeg = std::make_unique<sensor_msgs::msg::CompressedImage>();
    jpeg->header.stamp = stamp;
    jpeg->header.frame_id = frame_id_;
    jpeg->format = "jpeg";
    jpeg->data.assign(fv.data, fv.data + fv.jpeg_size);
    jpeg_pub_->publish(std::move(jpeg));
    jpeg_health_.published();
    return;
  }
  auto img = std::make_unique<sensor_msgs::msg::Image>();
  img->header.stamp = stamp;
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
  raw_health_.published();
}

void Insta360X5Node::check_camera()
{
  const auto t = Clock::now();
  if (jpeg_pub_) {jpeg_health_.sample(t);}
  if (full_pub_) {raw_health_.sample(t);}
  const bool stalled = (jpeg_pub_ && jpeg_health_.stalled(t)) ||
    (full_pub_ && raw_health_.stalled(t));
  if (camera_.failed() || (stalled && t - last_start_ >= 5s)) {
    RCLCPP_WARN(get_logger(), "X5 stream interrupted, restarting");
    start_camera(current_mode_);
  }
}

void Insta360X5Node::diag_status(diagnostic_updater::DiagnosticStatusWrapper & stat)
{
  const auto output = compute_output_dims(current_mode_, config_);
  stat.add("current_mode", current_mode_.name);
  stat.add("transport", config_.transport);
  stat.add("width", jpeg_pub_ ? static_cast<int>(current_mode_.width) : output.width);
  stat.add("height", jpeg_pub_ ? static_cast<int>(current_mode_.height) : output.height);
  const auto now = Clock::now();
  if (jpeg_pub_) {stat.add("jpeg_fps", jpeg_health_.fps());}
  if (full_pub_) {stat.add("raw_fps", raw_health_.fps());}
  const double fps = jpeg_pub_ ? jpeg_health_.fps() : raw_health_.fps();
  stat.add("measured_fps", fps);
  stat.add("target_fps", current_mode_.fps);
  if (jpeg_pub_ && jpeg_health_.stalled(now)) {
    stat.summary(diagnostic_msgs::msg::DiagnosticStatus::ERROR, "No JPEG frames");
  } else if (full_pub_ && raw_health_.stalled(now)) {
    stat.summary(diagnostic_msgs::msg::DiagnosticStatus::ERROR, "No raw frames");
  } else if (fps < 0.7 * current_mode_.fps ||
    (full_pub_ && raw_health_.fps() < 0.7 * current_mode_.fps))
  {
    stat.summary(diagnostic_msgs::msg::DiagnosticStatus::WARN, "Low frame rate");
  } else {
    stat.summary(diagnostic_msgs::msg::DiagnosticStatus::OK, "OK");
  }
}
}  // namespace insta360_x5_ros2
