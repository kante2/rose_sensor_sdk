// The generated component launcher does not catch node constructor failures.
#include <exception>
#include <memory>

#include "driver_node.h"

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  try {
    auto node = std::make_shared<livox_ros::DriverNode>(rclcpp::NodeOptions{});
    rclcpp::spin(node);
  } catch (const std::exception &error) {
    RCLCPP_ERROR(rclcpp::get_logger("livox_ros_driver2"), "%s", error.what());
    rclcpp::shutdown();
    return 1;
  }
  rclcpp::shutdown();
  return 0;
}
