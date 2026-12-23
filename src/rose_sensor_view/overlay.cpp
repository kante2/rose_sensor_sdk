// SPDX-License-Identifier: Apache-2.0
#include "panorama.hpp"

#include <array>
#include <chrono>
#include <deque>
#include <vector>

#include <QApplication>
#include <QBuffer>
#include <QDir>
#include <QDoubleSpinBox>
#include <QImageReader>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QMessageBox>
#include <QPushButton>
#include <QSaveFile>
#include <QShortcut>
#include <QTimer>
#include <QVBoxLayout>
#include <livox_ros_driver2/msg/custom_msg.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/compressed_image.hpp>

using namespace std::chrono_literals;
using namespace rose_sensor_view;
using Clock = std::chrono::steady_clock;
using Photo = sensor_msgs::msg::CompressedImage;
using Scan = livox_ros_driver2::msg::CustomMsg;

namespace {
constexpr int widthPx = 1440;
constexpr int heightPx = widthPx / 2;
constexpr auto poseFile = "data/x5_mid360_preview.json";
const std::array<const char *, 6> keys{"camX","camY","camZ","camRoll","camPitch","camYaw"};
const std::array<double, 6> initial{0, 0, 0.25, -90, 0, -90};

QImage decode(const Photo &msg) {
  auto bytes = QByteArray::fromRawData(reinterpret_cast<const char *>(msg.data.data()),
                                      static_cast<int>(msg.data.size()));
  QBuffer stream(&bytes);
  stream.open(QIODevice::ReadOnly);
  QImageReader reader(&stream, "jpeg");
  if (reader.size() != QSize(2880, 1440)) return {};
  reader.setScaledSize({widthPx, heightPx});
  return reader.read().convertToFormat(QImage::Format_RGB32);
}

int drawScan(QImage &frame, const Scan &scan, const QMatrix4x4 &view) {
  // Resolve occlusion per pixel so a distant wall cannot overwrite a foreground edge.
  std::vector<float> depth(widthPx * heightPx, 1e6f);
  int count = 0;
  for (const auto &pt : scan.points) {
    const QVector3D lidar(pt.x, pt.y, pt.z);
    if (!(lidar.lengthSquared() > 0.09f)) continue;
    const auto p = view.map(lidar);
    const float range = p.length();
    if (!(range > 0.1f && range <= 30.f)) continue;
    const auto uv = pixel(p, widthPx);
    // Warm near the camera, cyan in the distance.
    const auto color = QColor::fromHsv(qBound(0, int((range - 0.5f) * 28.f), 195), 255, 255).rgb();
    for (int y = uv.y(); y <= qMin(uv.y()+1, heightPx-1); ++y) {
      auto *row = reinterpret_cast<QRgb *>(frame.scanLine(y));
      for (int dx = 0; dx < 2; ++dx) {
        const int x = (uv.x()+dx) % widthPx;
        auto &best = depth[y*widthPx+x];
        if (range < best) {
          best = range;
          row[x] = color;
        }
      }
    }
    ++count;
  }
  return count;
}
}  // namespace

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  QApplication app(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("rose_x5_mid360_overlay");
  QWidget window;
  window.setWindowTitle("ROSE   /   X5 + MID-360     •     Manual alignment");
  window.setStyleSheet(
      "QWidget{background:#101822;color:#e6edf3;font-size:15px;}"
      "QPushButton,QDoubleSpinBox{padding:6px;background:#233343;border-radius:4px;}"
      "QPushButton:checked{background:#11645d;}"
      "QPushButton:hover{background:#31536a;}");
  auto *layout = new QVBoxLayout(&window);
  auto *status = new QLabel("Waiting for X5 and MID-360");
  auto *canvas = new QLabel;
  canvas->setMinimumSize(640,320);
  canvas->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Ignored);
  canvas->setAlignment(Qt::AlignCenter);
  auto *controls = new QHBoxLayout;
  auto *actions = new QHBoxLayout;
  layout->addWidget(status);
  layout->addWidget(canvas,1);
  layout->addLayout(controls);
  layout->addLayout(actions);
  std::array<QDoubleSpinBox *,6> fields;
  bool dirty = true;
  QJsonObject pose;
  QFile settings(poseFile);
  if (settings.open(QIODevice::ReadOnly)) pose = QJsonDocument::fromJson(settings.readAll()).object();
  const char *labels[] = {"X  front","Y  left","Z  up","Roll","Pitch","Yaw"};
  for (int i = 0; i < 6; ++i) {
    auto *box = fields[i] = new QDoubleSpinBox;
    const bool angle = i >= 3;
    box->setRange(angle ? -360 : -3, angle ? 360 : 3);
    box->setDecimals(angle ? 2 : 3);
    box->setSingleStep(angle ? 0.1 : 0.005);
    box->setSuffix(angle ? "°" : " m");
    box->setKeyboardTracking(false);
    box->setValue(pose.contains(keys[i]) ? pose[keys[i]].toDouble() * (angle ? 180/pi : 1)
                                         : initial[i]);
    controls->addWidget(new QLabel(labels[i]));
    controls->addWidget(box);
    QObject::connect(box, qOverload<double>(&QDoubleSpinBox::valueChanged), [&dirty]{ dirty=true; });
  }
  auto *freeze = new QPushButton("Freeze");
  auto *points = new QPushButton("LiDAR");
  auto *reset = new QPushButton("Reset");
  auto *save = new QPushButton("Save pose");
  for (auto *button : {freeze, points}) button->setCheckable(true);
  points->setChecked(true);
  actions->addWidget(freeze);
  actions->addWidget(points);
  actions->addWidget(new QLabel("1/2 Roll   3/4 Pitch   5/6 Yaw     •     Red 0.5 m   /   Cyan 7.5 m+"));
  actions->addStretch();
  auto *note = new QLabel(pose.isEmpty() ? "Initial guess" : "Loaded local pose");
  actions->addWidget(note);
  actions->addWidget(reset);
  actions->addWidget(save);
  QObject::connect(points, &QPushButton::clicked, [&]{ dirty=true; });
  QObject::connect(freeze, &QPushButton::clicked, [&]{ dirty=true; });
  QObject::connect(reset, &QPushButton::clicked, [&]{
    for (int i=0;i<6;++i) fields[i]->setValue(initial[i]);
    note->setText("Initial guess");
  });
  QObject::connect(save, &QPushButton::clicked, [&]{
    QJsonObject values;
    for (int i=0;i<6;++i) values[keys[i]]=fields[i]->value() * (i >= 3 ? pi/180 : 1);
    QDir().mkpath("data");
    QSaveFile file(poseFile);
    const auto bytes = QJsonDocument(values).toJson();
    if (file.open(QIODevice::WriteOnly) && file.write(bytes)==bytes.size() && file.commit()) {
      note->setText("Saved locally  •  m, rad");
    } else QMessageBox::warning(&window,"Save failed",file.errorString());
  });
  for (int i=0;i<6;++i) {
    auto *key = new QShortcut(QKeySequence(Qt::Key_1+i), &window);
    QObject::connect(key, &QShortcut::activated, [&,i]{
      fields[3+i/2]->stepBy(i%2 ? 1 : -1);
    });
    QObject::connect(fields[i], qOverload<double>(&QDoubleSpinBox::valueChanged),
                     [note]{ note->setText("Unsaved"); });
  }
  window.resize(1480,872);
  window.show();

  std::deque<Photo::ConstSharedPtr> images;
  Scan::ConstSharedPtr scan, displayedScan;
  Photo::ConstSharedPtr displayedImage;
  Clock::time_point photoAt{}, scanAt{};
  const auto qos = rclcpp::SensorDataQoS().keep_last(3);
  auto imageSub = node->create_subscription<Photo>("/camera/image/compressed", qos,
      [&](Photo::ConstSharedPtr msg) {
        images.push_back(msg);
        if (images.size()>15) images.pop_front();
        photoAt=Clock::now();
      });
  auto scanSub = node->create_subscription<Scan>("/lidar/scan", qos,
      [&](Scan::ConstSharedPtr msg) {
        scan=msg;
        scanAt=Clock::now();
      });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  QTimer timer;
  QImage background;
  QString timing;
  QSize lastSize;
  bool firstPair = true;
  QObject::connect(&timer, &QTimer::timeout, [&]{
    if (!rclcpp::ok()) { app.quit(); return; }
    executor.spin_some(10ms);
    if (!freeze->isChecked()) {
      const auto now=Clock::now();
      if (images.empty() || now-photoAt > 1s) {
        status->setText("Waiting for X5    /camera/image/compressed");
        canvas->clear();
        displayedImage.reset();
        dirty=true;
        return;
      }
      auto current = now-scanAt < 500ms ? scan : nullptr;
      if (current && current->points.empty()) current.reset();
      if (current != displayedScan || !current || !displayedImage) {
        auto image = images.back();
        timing = "Waiting for MID-360    /lidar/scan";
        if (current) {
          const auto center = rclcpp::Time(current->header.stamp).nanoseconds()
                            + current->points.back().offset_time/2;
          auto delta = [&](const auto &m) {return rclcpp::Time(m->header.stamp).nanoseconds()-center;};
          for (const auto &candidate : images)
            if (std::abs(delta(candidate)) < std::abs(delta(image))) image=candidate;
          if (std::abs(delta(image)) <= 80000000) {
            timing=QString("Image − scan center   %1 ms").arg(delta(image)/1e6,0,'f',1);
          } else {
            image=images.back();
            timing="Unsynced clocks  •  latest frames  •  keep still";
          }
        }
        if (image != displayedImage || current != displayedScan) {
          displayedImage=image;
          displayedScan=current;
          background=decode(*image);
          dirty=true;
        }
      }
    }
    if (!dirty && canvas->size()==lastSize) return;
    lastSize=canvas->size();
    dirty=false;
    if (background.isNull()) {
      canvas->clear();
      status->setText("Expected a 2880 × 1440 X5 JPEG panorama");
      return;
    }
    QImage frame=background;
    int count=0;
    if (displayedScan && points->isChecked()) {
      auto view = cameraFromLidar(fields[0]->value(),fields[1]->value(),fields[2]->value(),
                                 fields[3]->value(),fields[4]->value(),fields[5]->value());
      count=drawScan(frame,*displayedScan,view);
      if (count && firstPair) {
        RCLCPP_INFO(node->get_logger(),"Overlay active: %d projected points, %s",count,qPrintable(timing));
        firstPair=false;
      }
    }
    status->setText(QString("ROSE     /     %1      X5 360°     +     MID-360     %2 points       |       %3")
        .arg(freeze->isChecked() ? "FROZEN" : "LIVE").arg(count).arg(timing));
    canvas->setPixmap(QPixmap::fromImage(frame.scaled(lastSize, Qt::KeepAspectRatio)));
  });
  timer.start(65);
  const int result=app.exec();
  if (rclcpp::ok()) rclcpp::shutdown();
  return result;
}
