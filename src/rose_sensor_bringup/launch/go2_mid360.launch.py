from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import SetParameter


def generate_launch_description():
    launch_dir = Path(__file__).resolve().parent
    local_ip = LaunchConfiguration('local_ip')
    return LaunchDescription([
        DeclareLaunchArgument('local_ip', default_value='192.168.123.99'),
        DeclareLaunchArgument('start_go2', default_value='true'),
        GroupAction([
            SetParameter(name='xfer_format', value=0),  # PointCloud2
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(launch_dir / 'mid360.launch.py')),
                launch_arguments={'local_ip': local_ip, 'domain_id': '0'}.items(),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(launch_dir / 'go2_lowstate.launch.py')),
                launch_arguments={'local_ip': local_ip}.items(),
                condition=IfCondition(LaunchConfiguration('start_go2')),
            ),
        ]),
    ])
