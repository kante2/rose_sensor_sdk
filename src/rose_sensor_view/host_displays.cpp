// SPDX-License-Identifier: Apache-2.0
#include <chrono>
#include <memory>
#include <mutex>

#include <QBuffer>
#include <QImageReader>
#include <QLabel>
#include <QMainWindow>
#include <QPixmap>

#include <pluginlib/class_list_macros.hpp>
#include <rviz_common/panel_dock_widget.hpp>
#include <rviz_common/ros_topic_display.hpp>
#include <rviz_common/window_manager_interface.hpp>
#include <sensor_msgs/msg/compressed_image.hpp>
#ifdef ROSE_VIEW_GO2
#include <unitree_go/msg/low_state.hpp>
#endif

namespace rose_sensor_view {
using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;

// DDS callbacks only retain the latest sample. Update Qt in RViz's GUI thread.
template<class Message>
class SensorPanel : public rviz_common::RosTopicDisplay<Message> {
 public:
  void onInitialize() override {
    rviz_common::RosTopicDisplay<Message>::onInitialize();
    label_ = new QLabel("Waiting for data");
    label_->setAlignment(Qt::AlignCenter);
    label_->setMinimumSize(360, 120);
    label_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Ignored);
    label_->setStyleSheet("background: #101923; color: #e4eff8; font-size: 15px;");
    this->setAssociatedWidget(label_);
    auto *dock = this->getAssociatedWidgetPanel();
    if (dock) {
      if (auto *window = qobject_cast<QMainWindow *>(dock->parentWidget())) {
        window->addDockWidget(Qt::RightDockWidgetArea, dock);
      }
      dock->setFloating(false);
    }
  }

  void reset() override {
    rviz_common::RosTopicDisplay<Message>::reset();
    std::lock_guard<std::mutex> lock(mutex_);
    latest_.reset();
    if (label_) label_->setText("Waiting for data");
  }

  void update(float, float) override {
    const auto now = Clock::now();
    if (now < next_update_) return;
    next_update_ = now + 100ms;
    typename Message::ConstSharedPtr msg;
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if (now - received_ > 2s) {
        latest_.reset();
        label_->setText("Waiting for data");
        return;
      }
      msg.swap(latest_);
    }
    if (msg) renderSample(*msg);
  }

 protected:
  QLabel *label_ = nullptr;
  virtual void renderSample(const Message &msg) = 0;

 private:
  void processMessage(typename Message::ConstSharedPtr msg) override {
    std::lock_guard<std::mutex> lock(mutex_);
    latest_ = std::move(msg);
    received_ = Clock::now();
  }

  std::mutex mutex_;
  typename Message::ConstSharedPtr latest_;
  Clock::time_point received_{};
  Clock::time_point next_update_{};
};

using Jpeg = sensor_msgs::msg::CompressedImage;
class X5Display : public SensorPanel<Jpeg> {
  void renderSample(const Jpeg &msg) override {
    auto bytes = QByteArray::fromRawData(reinterpret_cast<const char *>(msg.data.data()),
                                        static_cast<int>(msg.data.size()));
    QBuffer buffer(&bytes);
    buffer.open(QIODevice::ReadOnly);
    QImageReader reader(&buffer, "jpeg");
    reader.setScaledSize(reader.size().scaled(label_->size(), Qt::KeepAspectRatio));
    const auto image = reader.read();
    if (image.isNull()) {
      label_->setText(reader.errorString());
      return;
    }
    label_->setPixmap(QPixmap::fromImage(image));
  }
};

#ifdef ROSE_VIEW_GO2
using LowState = unitree_go::msg::LowState;
class Go2Display : public SensorPanel<LowState> {
  void renderSample(const LowState &msg) override {
    const auto &r = msg.imu_state.rpy;
    const auto &f = msg.foot_force;
    label_->setText(QString("Tick   %1\n\nRoll / Pitch / Yaw   (rad)\n%2     %3     %4"
                            "\n\nFoot force   FR / FL / RR / RL\n%5     %6     %7     %8")
        .arg(msg.tick).arg(r[0], 0, 'f', 3).arg(r[1], 0, 'f', 3).arg(r[2], 0, 'f', 3)
        .arg(f[0]).arg(f[1]).arg(f[2]).arg(f[3]));
  }
};
#endif
}  // namespace rose_sensor_view

PLUGINLIB_EXPORT_CLASS(rose_sensor_view::X5Display, rviz_common::Display)
#ifdef ROSE_VIEW_GO2
PLUGINLIB_EXPORT_CLASS(rose_sensor_view::Go2Display, rviz_common::Display)
#endif
