// Copyright 2026
// SPDX-License-Identifier: Apache-2.0
// ROSE geometry tests for the equirectangular crop.
#include <gtest/gtest.h>
#include "insta360_x5_ros2/gst_camera.hpp"

namespace insta360_x5_ros2
{
TEST(OutputGeometry, NavigationPanorama)
{
  const auto mode = CameraModeRegistry().get("equirectangular").value();
  GstCameraConfig cfg;
  auto out = compute_output_dims(mode, cfg);
  EXPECT_EQ(out.width, 1920);
  EXPECT_EQ(out.height, 640);
  EXPECT_EQ(out.crop_each, 240);

  cfg.vertical_fov_deg = 180;
  cfg.output_height = 960;
  EXPECT_EQ(compute_output_dims(mode, cfg).crop_each, 0);
}

TEST(OutputGeometry, RejectsDistortion)
{
  const auto mode = CameraModeRegistry().get("equirectangular").value();
  GstCameraConfig cfg;
  cfg.output_height = 960;
  EXPECT_THROW(compute_output_dims(mode, cfg), std::invalid_argument);
  cfg.vertical_fov_deg = -1;
  EXPECT_THROW(compute_output_dims(mode, cfg), std::invalid_argument);
}
}  // namespace insta360_x5_ros2
