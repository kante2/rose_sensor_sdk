#include <gtest/gtest.h>
#include "point_sampler.hpp"

TEST(PointSampler, KeepsThreeOfFiveOnEachInterleavedLine) {
  livox_ros::PointSampler sampler(60);
  int counts[4] = {};
  for (int i = 0; i < 20000; ++i) {
    const int line = i % 4;
    const int phase = (i / 4) % 5;
    const bool kept = sampler.keep(line, i == 19999);
    EXPECT_EQ(kept, phase == 0 || phase == 2 || phase == 4);
    if (kept) ++counts[line];
  }
  for (int count : counts) EXPECT_EQ(count, 3000);
}

TEST(PointSampler, KeepsScanEndpointsAndIndependentLines) {
  livox_ros::PointSampler sampler(60);
  EXPECT_TRUE(sampler.keep(0, false));
  EXPECT_FALSE(sampler.keep(0, false));
  EXPECT_TRUE(sampler.keep(255, false));
  EXPECT_TRUE(sampler.keep(0, false));
  EXPECT_TRUE(sampler.keep(255, true));
}

TEST(PointSampler, HalfDensityAndPassthrough) {
  livox_ros::PointSampler half(50), full(100);
  for (int i = 0; i < 100; ++i) {
    EXPECT_EQ(half.keep(0, false), i % 2 == 0);
    EXPECT_TRUE(full.keep(0, false));
  }
}
