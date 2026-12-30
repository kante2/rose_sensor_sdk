"""Publish MID-360, optional Insta360 X5 and Go2 inputs for Go2 or Scout navigation."""
import os
from pathlib import Path

import yaml
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, GroupAction,
                            IncludeLaunchDescription, OpaqueFunction, SetLaunchConfiguration)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource, load_python_launch_file_as_module
from launch.substitutions import EqualsSubstitution, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.substitutions import ExecutableInPackage


def check_bridge_exit(event, context):
    if not context.is_shutdown:
        raise RuntimeError(f'Go2 bridge exited with status {event.returncode}')


def check_tf_exit(event, context):
    if not context.is_shutdown:
        raise RuntimeError(f'Calibration TF exited with status {event.returncode}')


def resolve_camera(context, camera):
    # A launch exception after spawning children can leave TF nodes holding
    # the launcher's sensor locks. Resolve auto once, before any ExecuteProcess.
    if (LaunchConfiguration('camera_device').perform(context) == 'auto'
            and LaunchConfiguration('test_pattern', default='false').perform(context) != 'true'):
        device = load_python_launch_file_as_module(str(camera)).find_x5()
        return [SetLaunchConfiguration('camera_device', device)]


def generate_launch_description():
    network = yaml.safe_load((Path(__file__).resolve().parents[1] / 'config/network.yaml').read_text())
    driver = Path(__file__).resolve().with_name('mid360.launch.py')
    camera = driver.with_name('insta360_x5.launch.py')
    # The host launcher runs this source file. Docker mounts the same profile read-only.
    pose = driver.parents[4] / 'rose_navigation/autonomy_stack/calibration/profiles/go2_r10/pose.json'
    return LaunchDescription([
        DeclareLaunchArgument('tf_mode', default_value=os.getenv('ROSE_TF_MODE', 'sdk'),
                              choices=['sdk', 'pc', 'off'],
                              description='sdk: full calibration, pc: MID-360 and IMU only, off: no TF'),
        DeclareLaunchArgument('tf_pose', default_value=os.getenv('ROSE_TF_POSE', str(pose)),
                              description='Navigation pose.json in metres and radians'),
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
        OpaqueFunction(function=resolve_camera, args=[camera],
                       condition=IfCondition(LaunchConfiguration('start_camera'))),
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
        # livox_mid360_calibration.yaml gives IMU_T_laser. With identity rotation
        # the IMU origin in raw LiDAR coordinates is the negative translation.
        Node(
            package='tf2_ros', executable='static_transform_publisher', name='mid360_imu_tf',
            condition=UnlessCondition(EqualsSubstitution(LaunchConfiguration('tf_mode'), 'off')),
            arguments=['--frame-id', 'livox_frame', '--child-frame-id', 'imu_link',
                       '--x', '0.011', '--y', '0.02329', '--z', '-0.04412'],
            on_exit=check_tf_exit,
        ),
        GroupAction([
            ExecuteProcess(
                condition=UnlessCondition(EqualsSubstitution(LaunchConfiguration('tf_mode'), 'off')),
                cmd=['/usr/bin/python3', str(driver.with_name('calibration_tf.py')),
                     LaunchConfiguration('tf_mode'), LaunchConfiguration('tf_pose')],
                output='screen', on_exit=check_tf_exit,
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(camera)),
                launch_arguments={'device': LaunchConfiguration('camera_device')}.items(),
            ),
        ], condition=IfCondition(LaunchConfiguration('start_camera'))),
    ])
