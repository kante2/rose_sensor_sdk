"""Start one MID-360 driver on the Jetson's selected DDS interface."""
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config = Path(__file__).resolve().parents[1] / 'config' / 'mid360.json'
    return LaunchDescription([
        DeclareLaunchArgument('local_ip', default_value='192.168.1.50'),
        DeclareLaunchArgument('domain_id', default_value='0'),
        DeclareLaunchArgument(
            'lidar_config', default_value=str(config),
            description='Path to the Livox JSON with sensor and wired receiver addresses',
        ),
        SetEnvironmentVariable('ROS_DOMAIN_ID', LaunchConfiguration('domain_id')),
        SetEnvironmentVariable('ROS_LOCALHOST_ONLY', '0'),
        SetEnvironmentVariable('RMW_IMPLEMENTATION', 'rmw_cyclonedds_cpp'),
        SetEnvironmentVariable('CYCLONEDDS_URI', [
            '<CycloneDDS><Domain><General><Interfaces><NetworkInterface address="',
            LaunchConfiguration('local_ip'),
            '"/></Interfaces></General></Domain></CycloneDDS>',
        ]),
        Node(
            package='livox_ros_driver2',
            executable='livox_ros_driver2_node',
            name='livox_lidar_publisher',
            output='screen',
            parameters=[{
                'frame_id': 'livox_frame',
                'user_config_path': LaunchConfiguration('lidar_config'),
            }],
        ),
    ])
