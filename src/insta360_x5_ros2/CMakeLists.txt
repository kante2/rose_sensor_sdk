# Adapted for the standalone ROSE Humble camera publisher.
cmake_minimum_required(VERSION 3.16)
project(insta360_x5_ros2)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
endif()

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(diagnostic_updater REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(rosidl_default_generators REQUIRED)

find_package(PkgConfig REQUIRED)
pkg_check_modules(GST REQUIRED IMPORTED_TARGET
  gstreamer-1.0
  gstreamer-app-1.0
  gstreamer-video-1.0
)

# --- Service interfaces --------------------------------------------------
rosidl_generate_interfaces(${PROJECT_NAME}
  srv/SetCameraMode.srv
  srv/GetCameraMode.srv
)

# --- Library -------------------------------------------------------------
add_library(${PROJECT_NAME}_core STATIC
  src/camera_mode.cpp
  src/gst_camera.cpp
  src/insta360_x5_node.cpp
)
target_include_directories(${PROJECT_NAME}_core PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_link_libraries(${PROJECT_NAME}_core PUBLIC PkgConfig::GST)
ament_target_dependencies(${PROJECT_NAME}_core PUBLIC
  rclcpp
  sensor_msgs
  diagnostic_updater
  diagnostic_msgs
)

# Link generated interfaces
rosidl_get_typesupport_target(cpp_typesupport_target
  ${PROJECT_NAME} "rosidl_typesupport_cpp")
target_link_libraries(${PROJECT_NAME}_core PUBLIC ${cpp_typesupport_target})

# --- Executable ---------------------------------------------------------
add_executable(insta360_x5_node src/main.cpp)
target_link_libraries(insta360_x5_node PRIVATE ${PROJECT_NAME}_core)

# --- Install ------------------------------------------------------------
install(TARGETS insta360_x5_node DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_frame_health test/test_frame_health.cpp)
  target_link_libraries(test_frame_health ${PROJECT_NAME}_core)

  ament_add_gtest(test_camera_mode test/test_camera_mode.cpp)
  target_link_libraries(test_camera_mode ${PROJECT_NAME}_core)

  ament_add_gtest(test_output_dims test/test_output_dims.cpp)
  target_link_libraries(test_output_dims ${PROJECT_NAME}_core)
endif()

ament_export_dependencies(rosidl_default_runtime)
ament_package()
