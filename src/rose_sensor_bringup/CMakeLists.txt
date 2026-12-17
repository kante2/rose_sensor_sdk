cmake_minimum_required(VERSION 3.8)
project(rose_sensor_bringup)
find_package(ament_cmake REQUIRED)

install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME}
  PATTERN "__pycache__" EXCLUDE)
install(FILES rviz/sensors.rviz DESTINATION share/${PROJECT_NAME}/rviz)
install(PROGRAMS rviz/open.sh DESTINATION share/${PROJECT_NAME}/rviz)
ament_package()
