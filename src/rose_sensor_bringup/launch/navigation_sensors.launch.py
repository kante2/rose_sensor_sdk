"""Publish MID-360, optional Insta360 X5 and Go2 inputs for Go2 or Scout navigation."""
import os
from pathlib import Path

import yaml
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.substitutions import ExecutableInPackage


def check_bridge_exit(event, context):
    if not context.is_shutdown:
        raise RuntimeError(f'Go2 bridge exited with status {event.returncode}')


def generate_launch_description():
    network = yaml.safe_load((Path(__file__).resolve().parents[1] / 'config/network.yaml').read_text())
    driver = Path(__file__).resolve().with_name('mid360.launch.py')
    camera = driver.with_name('insta360_x5.launch.py')
    return LaunchDescription([
        DeclareLaunchArgument(
            'local_ip', default_value=os.getenv('JETSON_IP', network['wifi_ip']),
            description='Jetson IPv4 address facing the navigation PC',
        ),
        DeclareLaunchArgument(
            'domain_id', default_value=os.getenv('ROS_DOMAIN_ID', str(network['navigation_domain'])),
            description='ROS_DOMAIN_ID used by rose_navigation',
        ),
        DeclareLaunchArgument('start_go2', default_value='false'),
        DeclareLaunchArgument('go2_ip', default_value=network['go2_ip'],
                              description='Jetson IPv4 address facing the wired Go2'),
        DeclareLaunchArgument('start_camera', default_value='false'),
        DeclareLaunchArgument('camera_transport', default_value=os.getenv('CAMERA_TRANSPORT', 'compressed'),
                              choices=['compressed', 'raw', 'both']),
        DeclareLaunchArgument('camera_device', default_value='auto'),
        ExecuteProcess(
            condition=IfCondition(LaunchConfiguration('start_go2')),
            cmd=[ExecutableInPackage(package='rose_go2_bridge', executable='lowstate'),
                 'publish', '--navigation-domain', LaunchConfiguration('domain_id'),
                 '--local-ip', LaunchConfiguration('local_ip'),
                 '--go2-ip', LaunchConfiguration('go2_ip')],
            output='screen',
            on_exit=check_bridge_exit,
        ),
        # MID-360 sets the DDS environment and scopes its own remaps.
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(driver)),
            launch_arguments={'navigation': 'true'}.items(),
        ),
        GroupAction([
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(camera)),
                launch_arguments={'device': LaunchConfiguration('camera_device')}.items(),
            ),
        ], condition=IfCondition(LaunchConfiguration('start_camera'))),
    ])
