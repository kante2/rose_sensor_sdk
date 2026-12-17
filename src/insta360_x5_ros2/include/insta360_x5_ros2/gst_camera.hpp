// Copyright 2026
// SPDX-License-Identifier: Apache-2.0
// ROSE adaptation: bounded JPEG and BGR streams, no separate bus/restart thread.
#pragma once

#include <gst/app/gstappsink.h>
#include <gst/gst.h>

#include <cstddef>
#include <functional>
#include <string>

#include "insta360_x5_ros2/camera_mode.hpp"

namespace insta360_x5_ros2
{
struct GstCameraConfig
{
  std::string device;
  std::string transport{"compressed"};
  bool test_pattern{false};
  int output_width{1920};
  int output_height{640};
  double vertical_fov_deg{120.0};
};

struct OutputGeometry
{
  int crop_each;
  int width;
  int height;
};

OutputGeometry compute_output_dims(const CameraMode & mode, const GstCameraConfig & cfg);

struct FrameView
{
  const uint8_t * data;
  size_t jpeg_size;  // Zero for decoded BGR frames.
  GstClockTime running_time;
  GstClockTime sample_time;
  int stride;
  int width;
  int height;
};

class GstCamera
{
public:
  using FrameCallback = std::function<void(const FrameView &)>;

  GstCamera();
  ~GstCamera();
  GstCamera(const GstCamera &) = delete;
  GstCamera & operator=(const GstCamera &) = delete;

  void set_full_callback(FrameCallback cb) {full_cb_ = std::move(cb);}
  bool start(const CameraMode & mode, const GstCameraConfig & cfg);
  void stop();
  bool failed() const;

private:
  static GstFlowReturn on_new_sample(GstAppSink * sink, gpointer user_data);

  GstElement * pipeline_{nullptr};
  FrameCallback full_cb_;
};
}  // namespace insta360_x5_ros2
