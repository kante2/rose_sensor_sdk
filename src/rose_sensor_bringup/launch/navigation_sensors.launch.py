"""Publish MID-360 and optional Insta360 X5 inputs for Go2 or Scout navigation."""
import os
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import SetParameter, SetRemap


def generate_launch_description():
    driver = Path(__file__).resolve().with_name('mid360.launch.py')
    camera = driver.with_name('insta360_x5.launch.py')
    return LaunchDescription([
        DeclareLaunchArgument(
            'local_ip', default_value='192.168.0.54',
            description='Jetson IPv4 address facing the navigation PC',
        ),
        DeclareLaunchArgument(
            'domain_id', default_value='1',
            description='ROS_DOMAIN_ID used by rose_navigation',
        ),
        DeclareLaunchArgument('start_camera', default_value='false'),
        DeclareLaunchArgument('camera_transport', default_value=os.getenv('CAMERA_TRANSPORT', 'compressed'),
                              choices=['compressed', 'raw', 'both']),
        DeclareLaunchArgument('camera_device', default_value='auto'),
        GroupAction([
            SetParameter(name='xfer_format', value=1),  # Livox CustomMsg
            SetParameter(name='multi_topic', value=0),
            SetRemap(src='/livox/lidar', dst='/lidar/scan'),
            SetRemap(src='/livox/imu', dst='/imu/data'),
            # The child inherits DDS settings but not Livox parameters or remaps.
            IncludeLaunchDescription(PythonLaunchDescriptionSource(str(driver))),
            ExecuteProcess(
                condition=IfCondition(LaunchConfiguration('start_camera')),
                cmd=['ros2', 'launch', str(camera), ['device:=', LaunchConfiguration('camera_device')],
                     ['camera_transport:=', LaunchConfiguration('camera_transport')],
                     ['domain_id:=', LaunchConfiguration('domain_id')]],
                output='screen',
            ),
        ]),
    ])
