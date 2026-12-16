"""Publish MID-360 LiDAR and IMU inputs for Go2 or Scout navigation."""
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import SetParameter, SetRemap


def generate_launch_description():
    driver = Path(__file__).resolve().with_name('mid360.launch.py')
    return LaunchDescription([
        DeclareLaunchArgument(
            'local_ip', default_value='192.168.0.54',
            description='Jetson IPv4 address facing the navigation PC',
        ),
        DeclareLaunchArgument(
            'domain_id', default_value='1',
            description='ROS_DOMAIN_ID used by rose_navigation',
        ),
        GroupAction([
            SetParameter(name='xfer_format', value=1),  # Livox CustomMsg
            SetParameter(name='multi_topic', value=0),
            SetRemap(src='/livox/lidar', dst='/lidar/scan'),
            SetRemap(src='/livox/imu', dst='/imu/data'),
            IncludeLaunchDescription(PythonLaunchDescriptionSource(str(driver))),
        ]),
    ])
