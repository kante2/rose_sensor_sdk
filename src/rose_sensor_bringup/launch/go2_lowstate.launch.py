from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    # The standalone Go2 receiver is built outside colcon on the host.
    receiver = next((root / 'build/go2_lowstate' for root in Path(__file__).resolve().parents
                     if (root / 'sh_folder/run_go2.sh').is_file()), 'go2_lowstate')
    return LaunchDescription([
        DeclareLaunchArgument(
            'local_ip',
            default_value='192.168.123.99',
            description='Jetson IPv4 address on the Go2 Ethernet network',
        ),
        DeclareLaunchArgument('go2_receiver', default_value=str(receiver)),
        ExecuteProcess(
            cmd=[LaunchConfiguration('go2_receiver'), LaunchConfiguration('local_ip')],
            output='screen',
        ),
    ])
