// SPDX-License-Identifier: Apache-2.0
#include <gtest/gtest.h>
#include "insta360_x5_ros2/frame_health.hpp"

using namespace std::chrono_literals;
using insta360_x5_ros2::FrameHealth;

TEST(FrameHealth, independent_outputs_and_recovery)
{
  const FrameHealth::Clock::time_point start{};
  FrameHealth jpeg(start), raw(start);
  for (int second = 1; second <= 6; ++second) {
    jpeg.published();
    if (second == 1) {raw.published();}
    jpeg.sample(start + second * 1s);
    raw.sample(start + second * 1s);
  }
  EXPECT_DOUBLE_EQ(jpeg.fps(), 1.0);
  EXPECT_DOUBLE_EQ(raw.fps(), 0.0);
  EXPECT_FALSE(jpeg.stalled(start + 6s));
  EXPECT_TRUE(raw.stalled(start + 6s));
  raw.sample(start + 7s);
  EXPECT_TRUE(raw.stalled(start + 7s));
  raw.published();
  raw.sample(start + 7500ms);
  EXPECT_FALSE(raw.stalled(start + 7500ms));
  EXPECT_DOUBLE_EQ(raw.fps(), 2.0);
}
