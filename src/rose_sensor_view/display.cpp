#include <chrono>
#include <cstdio>
#include <memory>

#include <livox_ros_driver2/msg/custom_msg.hpp>
#include <pluginlib/class_list_macros.hpp>
#include <rviz_common/ros_topic_display.hpp>
#include <rviz_default_plugins/displays/marker/marker_common.hpp>
#include <rviz_default_plugins/displays/pointcloud/point_cloud_common.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <sensor_msgs/point_cloud2_iterator.hpp>
#include <visualization_msgs/msg/marker.hpp>

namespace rose_sensor_view {

using Scan = livox_ros_driver2::msg::CustomMsg;
using Cloud = sensor_msgs::msg::PointCloud2;
using Imu = sensor_msgs::msg::Imu;
using Marker = visualization_msgs::msg::Marker;

Cloud make_cloud(const Scan &scan) {
  Cloud cloud;
  cloud.header = scan.header;
  cloud.height = 1;
  sensor_msgs::PointCloud2Modifier fields(cloud);
  fields.setPointCloud2FieldsByString(1, "xyz");
  fields.resize(scan.points.size());
  if (!scan.points.empty()) {
    sensor_msgs::PointCloud2Iterator<float> xyz(cloud, "x");
    for (const auto &point : scan.points) {
      xyz[0] = point.x;
      xyz[1] = point.y;
      xyz[2] = point.z;
      ++xyz;
    }
  }
  return cloud;
}

Marker make_label(const Imu &imu) {
  Marker label;
  label.header = imu.header;
  label.ns = "mid360";
  label.type = Marker::TEXT_VIEW_FACING;
  label.pose.orientation.w = 1;
  label.pose.position.z = 1.2;
  label.scale.z = 0.21;
  label.color.r = label.color.g = label.color.b = label.color.a = 1;
  label.lifetime.sec = 1;
  // Show raw driver values. The MID-360 does not provide a pose estimate here.
  const auto &a = imu.linear_acceleration;
  const auto &w = imu.angular_velocity;
  char text[192];
  std::snprintf(text, sizeof(text),
                "IMU accel XYZ   %+.3f  %+.3f  %+.3f\ngyro XYZ   %+.4f  %+.4f  %+.4f",
                a.x, a.y, a.z, w.x, w.y, w.z);
  label.text = text;
  return label;
}

// Use RViz's renderers in process. No extra DDS publishers or topic remaps.
class LivoxDisplay : public rviz_common::RosTopicDisplay<Scan> {
public:
  void onInitialize() override {
    RosTopicDisplay::onInitialize();
    points_.initialize(context_, scene_node_);
  }

  void update(float wall_dt, float ros_dt) override {
    points_.update(wall_dt, ros_dt);
  }

  void reset() override {
    RosTopicDisplay::reset();
    points_.reset();
  }

private:
  void onDisable() override {
    RosTopicDisplay::onDisable();
    points_.onDisable();
  }

  void processMessage(Scan::ConstSharedPtr msg) override {
    if (!msg->points.empty()) {
      points_.addMessage(std::make_shared<Cloud>(make_cloud(*msg)));
    }
  }

  rviz_default_plugins::PointCloudCommon points_{this};
};

class ImuDisplay : public rviz_common::RosTopicDisplay<Imu> {
public:
  void onInitialize() override {
    RosTopicDisplay::onInitialize();
    labels_.initialize(context_, scene_node_);
  }

  void update(float wall_dt, float ros_dt) override {
    labels_.update(wall_dt, ros_dt);
  }

  void reset() override {
    RosTopicDisplay::reset();
    labels_.clearMarkers();
  }

private:
  void processMessage(Imu::ConstSharedPtr msg) override {
    // Limit text refresh without throttling the original IMU stream.
    const auto now = std::chrono::steady_clock::now();
    if (now >= next_label_) {
      labels_.addMessage(std::make_shared<Marker>(make_label(*msg)));
      next_label_ = now + std::chrono::milliseconds(100);
    }
  }

  std::chrono::steady_clock::time_point next_label_{};
  rviz_default_plugins::displays::MarkerCommon labels_{this};
};

}  // namespace rose_sensor_view

PLUGINLIB_EXPORT_CLASS(rose_sensor_view::LivoxDisplay, rviz_common::Display)
PLUGINLIB_EXPORT_CLASS(rose_sensor_view::ImuDisplay, rviz_common::Display)
