// Copyright 2026
// SPDX-License-Identifier: Apache-2.0
// Adapted from asa-naki/insta360_x5_ros2 for ROSE: center crop, explicit
// dimensions and stride, single appsink, serialized recovery in the ROS executor.
#include "insta360_x5_ros2/gst_camera.hpp"

#include <gst/video/video.h>

#include <cmath>
#include <sstream>
#include <stdexcept>

#include <rclcpp/rclcpp.hpp>

namespace insta360_x5_ros2
{
namespace
{
constexpr const char * kLogger = "GstCamera";
}

OutputGeometry compute_output_dims(const CameraMode & mode, const GstCameraConfig & cfg)
{
  if (mode.projection != "equirectangular") {
    return {0, static_cast<int>(mode.width), static_cast<int>(mode.height)};
  }

  // A full equirectangular sphere has 360 x 180 degrees. Keep the horizon
  // centered and the angular scale identical along both axes.
  if (!(cfg.vertical_fov_deg > 0 && cfg.vertical_fov_deg <= 180) ||
    cfg.output_width <= 0 || cfg.output_height <= 0 ||
    cfg.output_width > static_cast<int>(mode.width) ||
    cfg.output_height > static_cast<int>(mode.height) ||
    std::lround(cfg.output_width * cfg.vertical_fov_deg / 360.0) != cfg.output_height)
  {
    throw std::invalid_argument(
      "Expected output_height = round(output_width * vertical_fov_deg / 360), "
      "0 < vertical_fov_deg <= 180 and dimensions within the native image");
  }
  const int crop = std::lround(mode.height * (180 - cfg.vertical_fov_deg) / 360.0);
  if (2 * crop >= static_cast<int>(mode.height)) {
    throw std::invalid_argument("Vertical field of view is too small for a centered crop");
  }
  return {crop, cfg.output_width, cfg.output_height};
}

GstCamera::GstCamera()
{
  gst_init(nullptr, nullptr);
}

GstCamera::~GstCamera()
{
  stop();
}

bool GstCamera::start(const CameraMode & mode, const GstCameraConfig & cfg)
{
  const auto output = compute_output_dims(mode, cfg);
  stop();
  std::ostringstream ss;
  if (cfg.test_pattern) {
    ss << "videotestsrc is-live=true pattern=smpte ! video/x-raw,format=I420 ! jpegenc";
  } else {
    ss << "v4l2src name=camera io-mode=mmap do-timestamp=true";
  }
  ss << " ! image/jpeg,width=" << mode.width << ",height=" << mode.height
     << ",framerate=" << mode.fps << "/1"
     << " ! queue leaky=downstream max-size-buffers=1"
     << " ! jpegparse ! jpegdec ! videocrop top=" << output.crop_each
     << " bottom=" << output.crop_each
     << " ! videoscale add-borders=false ! video/x-raw,width=" << output.width
     << ",height=" << output.height
     << " ! videoconvert ! video/x-raw,format=BGR"
     << " ! appsink name=full_sink max-buffers=1 drop=true sync=false";

  GError * err = nullptr;
  pipeline_ = gst_parse_launch(ss.str().c_str(), &err);
  if (!pipeline_ || err) {
    RCLCPP_ERROR(rclcpp::get_logger(kLogger), "gst_parse_launch failed: %s",
      err ? err->message : "unknown");
    g_clear_error(&err);
    stop();
    return false;
  }
  if (!cfg.test_pattern) {
    auto * src = gst_bin_get_by_name(GST_BIN(pipeline_), "camera");
    g_object_set(src, "device", cfg.device.c_str(), nullptr);
    gst_object_unref(src);
  }

  auto * sink = gst_bin_get_by_name(GST_BIN(pipeline_), "full_sink");
  GstAppSinkCallbacks callbacks{};
  callbacks.new_sample = &GstCamera::on_new_sample_full;
  gst_app_sink_set_callbacks(GST_APP_SINK(sink), &callbacks, this, nullptr);
  gst_object_unref(sink);

  GstState state = GST_STATE_NULL;
  if (gst_element_set_state(pipeline_, GST_STATE_PLAYING) == GST_STATE_CHANGE_FAILURE ||
    gst_element_get_state(pipeline_, &state, nullptr, 5 * GST_SECOND) == GST_STATE_CHANGE_FAILURE ||
    state != GST_STATE_PLAYING)
  {
    failed();  // Report the specific device/negotiation error from the bus.
    stop();
    return false;
  }
  return true;
}

void GstCamera::stop()
{
  if (!pipeline_) {return;}
  gst_element_set_state(pipeline_, GST_STATE_NULL);
  gst_object_unref(pipeline_);
  pipeline_ = nullptr;
}

bool GstCamera::failed() const
{
  if (!pipeline_) {return true;}
  GstBus * bus = gst_element_get_bus(pipeline_);
  GstMessage * msg = gst_bus_pop_filtered(bus,
    static_cast<GstMessageType>(GST_MESSAGE_ERROR | GST_MESSAGE_EOS));
  gst_object_unref(bus);
  if (!msg) {return false;}
  if (GST_MESSAGE_TYPE(msg) == GST_MESSAGE_ERROR) {
    GError * err = nullptr;
    gst_message_parse_error(msg, &err, nullptr);
    RCLCPP_ERROR(rclcpp::get_logger(kLogger), "GStreamer: %s", err->message);
    g_error_free(err);
  } else {
    RCLCPP_WARN(rclcpp::get_logger(kLogger), "GStreamer EOS");
  }
  gst_message_unref(msg);
  return true;
}

GstFlowReturn GstCamera::on_new_sample_full(GstAppSink * sink, gpointer user_data)
{
  auto * self = static_cast<GstCamera *>(user_data);
  GstSample * sample = gst_app_sink_pull_sample(sink);
  if (!sample) {return GST_FLOW_EOS;}

  GstVideoInfo info;
  GstVideoFrame frame{};
  GstFlowReturn result = GST_FLOW_ERROR;
  if (gst_video_info_from_caps(&info, gst_sample_get_caps(sample)) &&
    gst_video_frame_map(&frame, &info, gst_sample_get_buffer(sample), GST_MAP_READ))
  {
    const FrameView view{
      static_cast<const uint8_t *>(GST_VIDEO_FRAME_PLANE_DATA(&frame, 0)),
      GST_VIDEO_FRAME_PLANE_STRIDE(&frame, 0),
      GST_VIDEO_FRAME_WIDTH(&frame), GST_VIDEO_FRAME_HEIGHT(&frame)};
    if (view.stride >= view.width * 3 && self->full_cb_) {
      try {
        self->full_cb_(view);
        result = GST_FLOW_OK;
      } catch (const std::exception & e) {
        RCLCPP_ERROR(rclcpp::get_logger(kLogger), "Publish failed: %s", e.what());
      }
    }
    gst_video_frame_unmap(&frame);
  }
  gst_sample_unref(sample);
  return result;
}
}  // namespace insta360_x5_ros2
