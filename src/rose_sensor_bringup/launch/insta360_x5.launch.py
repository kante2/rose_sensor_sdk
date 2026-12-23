"""Publish a standalone X5 panorama for the ROSE image subscriber."""
import os
from pathlib import Path

import yaml
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def insta360_usb_present(usb_devices):
    """Check USB independently of V4L2 so we can distinguish a missing camera from a mode issue."""
    for vendor_file in usb_devices.glob('*/idVendor'):
        try:
            if vendor_file.read_text().strip().lower() == '2e1a':
                return True
            product = vendor_file.with_name('product')
            if product.exists() and 'insta360' in product.read_text().lower():
                return True
        except OSError:
            continue
    return False


def find_x5(sysfs=Path('/sys/class/video4linux'), dev=Path('/dev'),
            usb_devices=Path('/sys/bus/usb/devices')):
    """Select only an X5 capture interface, never a generic laptop webcam."""
    matches = []
    for entry in sorted(sysfs.glob('video*')):
        try:
            if (entry / 'index').read_text().strip() != '0':
                continue
            usb = (entry / 'device').resolve().parent
            name = (entry / 'name').read_text().lower()
            if (usb / 'product').exists():
                name += ' ' + (usb / 'product').read_text().lower()
            vendor = (usb / 'idVendor').read_text().strip().lower()
            if 'x5' in name and ('insta360' in name or vendor == '2e1a'):
                matches.append(dev / entry.name)
        except OSError:
            continue
    if not matches:
        if not insta360_usb_present(usb_devices):
            raise RuntimeError(
                'No Insta360 device detected on USB. Power on the X5 and reconnect '
                'directly with a USB data cable. Check lsusb, then select Webcam mode.')
        raise RuntimeError(
            'Insta360 USB device detected, but no X5 video capture interface. '
            'Select Webcam mode, then check v4l2-ctl --list-devices. '
            'If the X5 appears under another name, specify device:=/dev/videoN.')
    if len(matches) > 1:
        raise RuntimeError(
            f'Found {len(matches)} Insta360 X5 capture devices: {", ".join(map(str, matches))}. '
            'Specify device:=/dev/videoN.')
    for link in sorted((dev / 'v4l/by-id').glob('*')):
        if link.resolve() == matches[0]:
            return str(link)
    return str(matches[0])


def check_exit(event, context):
    if event.returncode and not context.is_shutdown:
        raise RuntimeError(f'Insta360 node exited with status {event.returncode}')


def start_camera(context):
    test_pattern = LaunchConfiguration('test_pattern').perform(context) == 'true'
    device = LaunchConfiguration('device').perform(context)
    if device == 'auto' and not test_pattern:
        device = find_x5()
    config = Path(LaunchConfiguration('camera_config').perform(context)).expanduser()
    if not config.is_file():
        raise RuntimeError(f'Camera configuration missing: {config}')
    transport = LaunchConfiguration('camera_transport').perform(context)
    return [Node(
        package='insta360_x5_ros2',
        executable='insta360_x5_node',
        name='insta360_x5_node',
        namespace='camera',
        parameters=[str(config), {
            'device': device,
            **({'camera_transport': transport} if transport else {}),
            'test_pattern': test_pattern,
            'reliable': LaunchConfiguration('reliable').perform(context) == 'true',
        }],
        output='screen',
        on_exit=check_exit,
    )]


def generate_launch_description():
    network = yaml.safe_load((Path(__file__).resolve().parents[1] / 'config/network.yaml').read_text())
    config = Path(__file__).resolve().parents[1] / 'config' / 'insta360_x5.yaml'
    return LaunchDescription([
        DeclareLaunchArgument('domain_id', default_value=os.getenv('ROS_DOMAIN_ID', str(network['navigation_domain']))),
        DeclareLaunchArgument('camera_transport', default_value=os.getenv('CAMERA_TRANSPORT', ''),
                              choices=['', 'compressed', 'raw', 'both']),
        DeclareLaunchArgument('device', default_value='auto'),
        DeclareLaunchArgument('camera_config', default_value=str(config)),
        DeclareLaunchArgument('test_pattern', default_value='false', choices=['true', 'false']),
        DeclareLaunchArgument('reliable', default_value='false', choices=['true', 'false']),
        SetEnvironmentVariable('ROS_DOMAIN_ID', LaunchConfiguration('domain_id')),
        OpaqueFunction(function=start_camera),
    ])
