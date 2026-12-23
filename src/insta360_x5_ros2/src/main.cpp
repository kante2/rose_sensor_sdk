// Copyright 2026
// SPDX-License-Identifier: Apache-2.0
// ROSE: report device or parameter errors and return a nonzero status.
#include <memory>
#include <rclcpp/rclcpp.hpp>
#include "insta360_x5_ros2/insta360_x5_node.hpp"

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  try {
    auto node = std::make_shared<insta360_x5_ros2::Insta360X5Node>();
    node->init();
    rclcpp::spin(node);
  } catch (const std::exception & e) {
    // A sibling sensor can fail while the camera is still creating publishers.
    if (!rclcpp::ok()) {return 0;}
    RCLCPP_ERROR(rclcpp::get_logger("insta360_x5_node"), "%s", e.what());
    rclcpp::shutdown();
    return 1;
  }
  rclcpp::shutdown();
  return 0;
}
