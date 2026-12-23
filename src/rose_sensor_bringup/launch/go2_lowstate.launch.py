from pathlib import Path

import yaml
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration


def check_exit(event, context):
    if event.returncode and not context.is_shutdown:
        raise RuntimeError(f'Go2 receiver exited with status {event.returncode}')


def generate_launch_description():
    network = yaml.safe_load((Path(__file__).resolve().parents[1] / 'config/network.yaml').read_text())
    # Host scripts build here. The colcon installation puts the receiver on PATH.
    host_binary = Path(__file__).resolve().parents[3] / 'build/go2_lowstate'
    receiver = host_binary if host_binary.is_file() else 'go2_lowstate'
    return LaunchDescription([
        DeclareLaunchArgument(
            'local_ip',
            default_value=network['go2_ip'],
            description='Jetson IPv4 address on the Go2 Ethernet network',
        ),
        DeclareLaunchArgument('go2_receiver', default_value=str(receiver)),
        ExecuteProcess(
            cmd=[LaunchConfiguration('go2_receiver'), LaunchConfiguration('local_ip')],
            output='screen',
            on_exit=check_exit,
        ),
    ])
