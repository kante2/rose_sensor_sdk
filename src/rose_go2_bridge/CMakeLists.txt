cmake_minimum_required(VERSION 3.8)
project(rose_go2_bridge)
find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)

ament_python_install_package(${PROJECT_NAME})
install(PROGRAMS scripts/lowstate DESTINATION lib/${PROJECT_NAME})
# A bridge-only installation does not need the camera or Livox packages.
install(FILES ../rose_sensor_bringup/config/network.yaml DESTINATION share/${PROJECT_NAME}/config)
ament_package()
