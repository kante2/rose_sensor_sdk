"""Start one MID-360 driver on the Jetson's selected DDS interface."""
import os
from pathlib import Path

import yaml
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, SetEnvironmentVariable, SetLaunchConfiguration
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, SetParameter, SetRemap


def check_exit(event, context):
    if event.returncode and not context.is_shutdown:
        raise RuntimeError(f'MID-360 node exited with status {event.returncode}')


def generate_launch_description():
    network = yaml.safe_load((Path(__file__).resolve().parents[1] / 'config/network.yaml').read_text())
    config = Path(__file__).resolve().parents[1] / 'config' / 'mid360.json'
    navigation = IfCondition(LaunchConfiguration('navigation'))
    return LaunchDescription([
        DeclareLaunchArgument('navigation', default_value='false'),
        DeclareLaunchArgument('wifi', default_value='false'),
        SetLaunchConfiguration('interface_ip', network['lidar_ip']),
        SetLaunchConfiguration('interface_ip', os.getenv('JETSON_IP', network['wifi_ip']),
                               condition=IfCondition(LaunchConfiguration('wifi'))),
        DeclareLaunchArgument('local_ip', default_value=LaunchConfiguration('interface_ip')),
        DeclareLaunchArgument('domain_id', default_value=str(network['collection_domain'])),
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
        GroupAction([
            SetParameter(name='xfer_format', value=1, condition=navigation),
            SetParameter(name='multi_topic', value=0, condition=navigation),
            SetParameter(name='qos_overrides./lidar/scan.publisher.depth', value=5, condition=navigation),
            SetParameter(name='point_percent', value=int(os.getenv('LIDAR_POINT_PERCENT', '60')),
                         condition=navigation),
            SetRemap(src='/livox/lidar', dst='/lidar/scan', condition=navigation),
            SetRemap(src='/livox/imu', dst='/imu/data', condition=navigation),
            Node(
                package='livox_ros_driver2',
                executable='livox_ros_driver2_node',
                name='livox_lidar_publisher',
                output='screen',
                on_exit=check_exit,
                parameters=[{
                    'frame_id': 'livox_frame',
                    'user_config_path': LaunchConfiguration('lidar_config'),
                }],
            ),
        ]),
    ])
