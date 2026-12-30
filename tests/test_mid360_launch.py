"""Check the resolved ROS 2 launch commands without opening any hardware."""
import os
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import yaml
from launch import LaunchDescription, LaunchService
from launch.actions import ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.utilities import perform_substitutions


LAUNCH_DIR = Path(__file__).resolve().parents[1] / 'src' / 'rose_sensor_bringup' / 'launch'


class Mid360LaunchTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for key in ('JETSON_IP', 'ROS_DOMAIN_ID', 'CAMERA_TRANSPORT', 'LIDAR_POINT_PERCENT', 'ROSE_TF_MODE', 'ROSE_TF_POSE'):
            os.environ.pop(key, None)

    def commands(self, filename, *, expected_status=0, **arguments):
        commands = {}
        self.camera_params = {}

        def capture(process, context):
            cmd = [perform_substitutions(context, arg) for arg in process.cmd]
            name = Path(cmd[0]).name
            if name == 'insta360_x5_node':
                for i, arg in enumerate(cmd):
                    if arg == '--params-file':
                        for node in yaml.safe_load(Path(cmd[i + 1]).read_text()).values():
                            self.camera_params.update(node['ros__parameters'])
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
            self.assertEqual(service.run(), expected_status)
        return commands

    def test_navigation(self):
        commands = self.commands('navigation_sensors.launch.py')
        self.assertEqual(set(commands), {'livox_ros_driver2_node', 'static_transform_publisher'})
        args, env = commands['livox_ros_driver2_node']
        self.assertEqual(env['ROS_DOMAIN_ID'], '1')
        self.assertEqual(env['ROS_LOCALHOST_ONLY'], '0')
        self.assertEqual(env['RMW_IMPLEMENTATION'], 'rmw_cyclonedds_cpp')
        self.assertIn('address="192.168.0.54"', env['CYCLONEDDS_URI'])
        self.assertIn('xfer_format:=1', args)
        self.assertIn('multi_topic:=0', args)
        self.assertIn('qos_overrides./lidar/scan.publisher.depth:=5', args)
        self.assertIn('point_percent:=60', args)
        self.assertIn('/livox/lidar:=/lidar/scan', args)
        self.assertIn('/livox/imu:=/imu/data', args)

    def test_density_override(self):
        for percent in ('50', '100'):
            with self.subTest(percent=percent):
                os.environ['LIDAR_POINT_PERCENT'] = percent
                args, _ = self.commands('navigation_sensors.launch.py')['livox_ros_driver2_node']
                self.assertIn(f'point_percent:={percent}', args)

    def test_navigation_overrides(self):
        commands = self.commands('navigation_sensors.launch.py',
                                 local_ip='192.168.0.42', domain_id='7')
        _, env = commands['livox_ros_driver2_node']
        self.assertEqual(env['ROS_DOMAIN_ID'], '7')
        self.assertIn('address="192.168.0.42"', env['CYCLONEDDS_URI'])

    def test_missing_x5_starts_no_processes(self):
        # Simulate empty V4L2 and USB trees even when a camera is plugged in.
        glob = Path.glob

        def no_devices(path, pattern):
            if str(path) in ('/sys/class/video4linux', '/sys/bus/usb/devices'):
                return iter(())
            return glob(path, pattern)

        with patch.object(Path, 'glob', no_devices):
            for go2 in ('false', 'true'):
                with self.subTest(start_go2=go2):
                    commands = self.commands('navigation_sensors.launch.py', expected_status=1,
                                             start_camera='true', start_go2=go2)
                    self.assertEqual(commands, {})

    def test_auto_x5_passes_resolved_device_to_camera(self):
        detect = Mock(return_value='/dev/video8')
        with patch('launch.launch_description_sources.load_python_launch_file_as_module',
                   return_value=SimpleNamespace(find_x5=detect)):
            self.commands('navigation_sensors.launch.py', start_camera='true')
        detect.assert_called_once_with()
        self.assertEqual(self.camera_params['device'], '/dev/video8')

    def test_navigation_with_x5(self):
        commands = self.commands('navigation_sensors.launch.py', start_camera='true',
                                 camera_device='/dev/video8', camera_transport='both',
                                 local_ip='192.168.0.42', domain_id='7')
        args, env = commands['insta360_x5_node']
        self.assertEqual(self.camera_params['device'], '/dev/video8')
        self.assertEqual(self.camera_params['camera_transport'], 'both')
        self.assertFalse(any('xfer_format' in arg or '/livox/' in arg or 'multi_topic' in arg or 'qos_overrides.' in arg
                             for arg in args))
        self.assertEqual(env['ROS_DOMAIN_ID'], '7')
        self.assertIn('address="192.168.0.42"', env['CYCLONEDDS_URI'])
        self.assertEqual(env['RMW_IMPLEMENTATION'], commands['livox_ros_driver2_node'][1]['RMW_IMPLEMENTATION'])

    def test_calibration_tf(self):
        args = dict(start_camera='true', test_pattern='true', domain_id='7', local_ip='127.0.0.1')
        cmd, env = self.commands('navigation_sensors.launch.py', **args)['python3']
        self.assertTrue(cmd[0].endswith('/calibration_tf.py'))
        self.assertEqual(cmd[1], 'sdk')
        expected = LAUNCH_DIR.parents[3] / 'rose_navigation/autonomy_stack/calibration/profiles/go2_r10/pose.json'
        self.assertEqual(Path(cmd[2]), expected)
        self.assertTrue(expected.is_file())
        self.assertEqual(env['ROS_DOMAIN_ID'], '7')
        self.assertIn('127.0.0.1', env['CYCLONEDDS_URI'])
        cmd, _ = self.commands('navigation_sensors.launch.py', tf_mode='pc', **args)['python3']
        self.assertEqual(cmd[1], 'pc')
        imu, env = self.commands('navigation_sensors.launch.py', tf_mode='pc', **args)['static_transform_publisher']
        self.assertEqual(imu[:10], ['--frame-id', 'livox_frame', '--child-frame-id', 'imu_link',
                                    '--x', '0.011', '--y', '0.02329', '--z', '-0.04412'])
        self.assertEqual(env['ROS_DOMAIN_ID'], '7')
        disabled = self.commands('navigation_sensors.launch.py', tf_mode='off', **args)
        self.assertNotIn('python3', disabled)
        self.assertNotIn('static_transform_publisher', disabled)

    def test_all_sensors(self):
        # Camera/LiDAR-only installations (including Docker) omit the host bridge.
        with patch('launch_ros.substitutions.ExecutableInPackage', return_value='lowstate') as bridge:
            commands = self.commands('navigation_sensors.launch.py',
                                     start_camera='true', test_pattern='true', start_go2='true',
                                     local_ip='192.168.0.22', go2_ip='192.168.123.42', domain_id='7')
        bridge.assert_called_once_with(package='rose_go2_bridge', executable='lowstate')
        self.assertEqual(set(commands), {'lowstate', 'livox_ros_driver2_node', 'insta360_x5_node', 'python3', 'static_transform_publisher'})
        self.assertEqual(commands['lowstate'][0], [
            'publish', '--navigation-domain', '7', '--local-ip', '192.168.0.22',
            '--go2-ip', '192.168.123.42'])
        for name in ['livox_ros_driver2_node', 'insta360_x5_node']:
            self.assertEqual(commands[name][1]['ROS_DOMAIN_ID'], '7')
            self.assertIn('address="192.168.0.22"', commands[name][1]['CYCLONEDDS_URI'])
        self.assertIn('/livox/lidar:=/lidar/scan', commands['livox_ros_driver2_node'][0])

    def test_bridge_unexpected_exit(self):
        check = run_path(str(LAUNCH_DIR / 'navigation_sensors.launch.py'))['check_bridge_exit']
        for code in (0, 1):
            with self.assertRaisesRegex(RuntimeError, f'status {code}'):
                check(SimpleNamespace(returncode=code), SimpleNamespace(is_shutdown=False))
        check(SimpleNamespace(returncode=-2), SimpleNamespace(is_shutdown=True))

    def test_navigation_x5_test_pattern(self):
        commands = self.commands('navigation_sensors.launch.py', start_camera='true',
                                 test_pattern='true')
        self.assertIn('insta360_x5_node', commands)
        self.assertTrue(self.camera_params['test_pattern'])
        self.assertEqual(self.camera_params['device'], 'auto')
        self.assertEqual(self.camera_params['camera_transport'], 'compressed')

    def test_network_precedence(self):
        os.environ.update(JETSON_IP='192.168.0.77', ROS_DOMAIN_ID='12')
        for overrides, ip, domain in [
            ({}, '192.168.0.77', '12'),
            (dict(local_ip='192.168.0.88', domain_id='13'), '192.168.0.88', '13'),
        ]:
            commands = self.commands('navigation_sensors.launch.py', **overrides)
            _, env = commands['livox_ros_driver2_node']
            self.assertIn(f'address="{ip}"', env['CYCLONEDDS_URI'])
            self.assertEqual(env['ROS_DOMAIN_ID'], domain)

    def test_collection_interfaces(self):
        for wifi, ip in [('false', '192.168.1.50'), ('true', '192.168.0.54')]:
            args, env = self.commands('mid360.launch.py', wifi=wifi)['livox_ros_driver2_node']
            self.assertIn(f'address="{ip}"', env['CYCLONEDDS_URI'])
            self.assertEqual(env['ROS_DOMAIN_ID'], '0')
            self.assertFalse(any('/livox/' in arg or 'xfer_format:=1' in arg or
                                 'point_percent:=' in arg or 'qos_overrides.' in arg for arg in args))

    def test_required_node_exit(self):
        for filename in ['mid360.launch.py', 'insta360_x5.launch.py', 'go2_lowstate.launch.py']:
            check = run_path(str(LAUNCH_DIR / filename))['check_exit']
            with self.assertRaisesRegex(RuntimeError, 'status 1'):
                check(SimpleNamespace(returncode=1), SimpleNamespace(is_shutdown=False))
            check(SimpleNamespace(returncode=-2), SimpleNamespace(is_shutdown=True))
            check(SimpleNamespace(returncode=0), SimpleNamespace(is_shutdown=False))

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
