"""Check the resolved ROS 2 launch commands without opening any hardware."""
from pathlib import Path
import unittest
from unittest.mock import patch

from launch import LaunchDescription, LaunchService
from launch.actions import ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.utilities import perform_substitutions


LAUNCH_DIR = Path(__file__).resolve().parents[1] / 'src' / 'rose_sensor_bringup' / 'launch'


class Mid360LaunchTest(unittest.TestCase):
    def commands(self, filename, **arguments):
        commands = {}

        def capture(process, context):
            cmd = [perform_substitutions(context, arg) for arg in process.cmd]
            name = Path(cmd[0]).name
            self.assertNotIn(name, commands)
            commands[name] = (cmd[1:], dict(context.environment))

        service = LaunchService()
        service.include_launch_description(LaunchDescription([
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(LAUNCH_DIR / filename)),
                launch_arguments=arguments.items(),
            ),
        ]))
        with patch.object(ExecuteProcess, 'execute', capture):
            self.assertEqual(service.run(), 0)
        return commands

    def test_navigation(self):
        commands = self.commands('navigation_sensors.launch.py')
        self.assertEqual(set(commands), {'livox_ros_driver2_node'})
        args, env = commands['livox_ros_driver2_node']
        self.assertEqual(env['ROS_DOMAIN_ID'], '1')
        self.assertEqual(env['ROS_LOCALHOST_ONLY'], '0')
        self.assertEqual(env['RMW_IMPLEMENTATION'], 'rmw_cyclonedds_cpp')
        self.assertIn('address="192.168.0.54"', env['CYCLONEDDS_URI'])
        self.assertIn('xfer_format:=1', args)
        self.assertIn('multi_topic:=0', args)
        self.assertIn('/livox/lidar:=/lidar/scan', args)
        self.assertIn('/livox/imu:=/imu/data', args)

    def test_navigation_overrides(self):
        commands = self.commands('navigation_sensors.launch.py',
                                 local_ip='192.168.0.42', domain_id='7')
        _, env = commands['livox_ros_driver2_node']
        self.assertEqual(env['ROS_DOMAIN_ID'], '7')
        self.assertIn('address="192.168.0.42"', env['CYCLONEDDS_URI'])

    def test_navigation_with_x5(self):
        commands = self.commands('navigation_sensors.launch.py', start_camera='true',
                                 camera_device='/dev/video8', camera_transport='both',
                                 local_ip='192.168.0.42', domain_id='7')
        args, env = commands['ros2']
        self.assertEqual(args[:2], ['launch', str(LAUNCH_DIR / 'insta360_x5.launch.py')])
        self.assertEqual(args[2:], ['device:=/dev/video8', 'camera_transport:=both', 'domain_id:=7'])
        self.assertEqual(env['ROS_DOMAIN_ID'], '7')
        self.assertIn('address="192.168.0.42"', env['CYCLONEDDS_URI'])
        self.assertEqual(env['RMW_IMPLEMENTATION'], commands['livox_ros_driver2_node'][1]['RMW_IMPLEMENTATION'])

    def test_navigation_x5_auto_detection(self):
        commands = self.commands('navigation_sensors.launch.py', start_camera='true')
        args, _ = commands['ros2']
        self.assertEqual(args[:2], ['launch', str(LAUNCH_DIR / 'insta360_x5.launch.py')])
        self.assertEqual(args[2:], ['device:=auto', 'camera_transport:=compressed', 'domain_id:=1'])

    def test_collection(self):
        commands = self.commands('go2_mid360.launch.py')
        self.assertEqual(set(commands), {'livox_ros_driver2_node', 'go2_lowstate'})
        args, env = commands['livox_ros_driver2_node']
        self.assertEqual(env['ROS_DOMAIN_ID'], '0')
        self.assertIn('xfer_format:=0', args)
        self.assertFalse(any(arg.startswith('/livox/') for arg in args))
        self.assertEqual(commands['go2_lowstate'][0], ['192.168.123.99'])
        self.assertEqual(commands['go2_lowstate'][1]['ROS_DOMAIN_ID'], '0')
        lidar = self.commands('go2_mid360.launch.py', start_go2='false')
        self.assertEqual(set(lidar), {'livox_ros_driver2_node'})
