// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <cmath>
#include <QMatrix4x4>
#include <QPoint>

namespace rose_sensor_view {
constexpr double pi = 3.141592653589793;

// CMU pose of the optical frame in LiDAR axes. Angles in degrees, offsets in metres.
inline QMatrix4x4 cameraFromLidar(double x, double y, double z, double roll, double pitch,
                                 double yaw) {
  QMatrix4x4 view;
  view.rotate(-roll, 1, 0, 0);
  view.rotate(-pitch, 0, 1, 0);
  view.rotate(-yaw, 0, 0, 1);
  view.translate(-x, -y, -z);
  return view;
}

// Full 2:1 equirectangular panorama. Optical axes are right, down, forward.
inline QPoint pixel(const QVector3D &p, int width) {
  const double scale = width / (2 * pi);
  const double u = width * 0.5 + scale * std::atan2(p.x(), p.z());
  const double v = width * 0.25 + scale * std::atan2(p.y(), std::hypot(p.x(), p.z()));
  return {static_cast<int>(std::lround(u)) % width,
          qBound(0, static_cast<int>(std::lround(v)), width / 2 - 1)};
}
}  // namespace rose_sensor_view
