#include <gtest/gtest.h>
#include "publication_health.hpp"

using livox_ros::PublicationHealth;
using Status = diagnostic_msgs::msg::DiagnosticStatus;
using namespace std::chrono_literals;

TEST(PublicationHealth, IndependentStartupStallAndRecovery) {
  const PublicationHealth::Clock::time_point start{};
  PublicationHealth points(start), imu(start);
  diagnostic_updater::DiagnosticStatusWrapper status;
  points.report(status, start + 1s);
  EXPECT_EQ(status.level, Status::WARN);
  imu.published(start + 4s);
  imu.report(status, start + 5s);
  EXPECT_EQ(status.level, Status::OK);
  points.report(status, start + 5s);
  EXPECT_EQ(status.level, Status::ERROR);
  imu.report(status, start + 6s);
  EXPECT_EQ(status.level, Status::WARN);
  imu.report(status, start + 9s);
  EXPECT_EQ(status.level, Status::ERROR);
  imu.published(start + 10s);
  imu.report(status, start + 10s);
  EXPECT_EQ(status.level, Status::OK);
}
