// SPDX-License-Identifier: Apache-2.0
#include <cassert>
#include "../src/rose_sensor_view/panorama.hpp"

int main() {
  using namespace rose_sensor_view;
  const auto view = cameraFromLidar(0, 0, .25, -90, 0, -90);
  const auto project = [&](float x, float y, float z) {
    return pixel(view.map(QVector3D(x,y,z)), 1440);
  };
  assert(project(1, 0, .25) == QPoint(720, 360));
  assert(project(0, 1, .25) == QPoint(360, 360));
  assert(project(0, -1, .25) == QPoint(1080, 360));
  assert(project(-1, 0, .25).x() == 0);
  assert(project(1, 0, 1.25) == QPoint(720, 180));
  assert(project(1, 0, -.75) == QPoint(720, 540));
  assert(project(0, 0, -1).y() == 719);
}
