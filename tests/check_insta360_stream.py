"""Check the X5 pipeline on loopback. Optionally test the real PC decoder binary."""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['raw', 'compressed', 'both'], default='compressed')
    parser.add_argument('--decoder', help='Path to the built rose_camera_decoder x5_decoder')
    args = parser.parse_args()
    if args.decoder and args.mode != 'compressed':
        parser.error('Only start the PC decoder with compressed-only input')
    domain = '104'
    os.environ.update(ROS_DOMAIN_ID=domain, ROS_LOCALHOST_ONLY='1')
    rclpy.init()
    node = rclpy.create_node('check_insta360_image')
    raw, jpeg = {}, {}
    expect_raw = args.mode != 'compressed' or bool(args.decoder)
    expect_jpeg = args.mode != 'raw'

    expected_rates = {"raw_fps", "jpeg_fps"}
    if args.mode == "compressed":
        expected_rates.remove("raw_fps")
    if args.mode == "raw":
        expected_rates.remove("jpeg_fps")
    rates = {}

    def diagnostics(msg):
        for status in msg.status:
            if status.hardware_id == "test_pattern":
                for pair in status.values:
                    if pair.key in expected_rates and float(pair.value) > 0:
                        rates[pair.key] = float(pair.value)

    node.create_subscription(DiagnosticArray, '/diagnostics', diagnostics, 10)

    def record(msg, samples):
        assert msg.header.frame_id == 'insta360_link'
        stamp = msg.header.stamp
        assert stamp.sec > 0
        samples[(stamp.sec, stamp.nanosec)] = (time.monotonic(), len(msg.data))

    def verify_raw(msg):
        assert (msg.width, msg.height, msg.step) == (1920, 640, 5760)
        assert msg.encoding == 'bgr8'
        assert len(msg.data) == msg.height * msg.step
        assert msg.data[:3] != msg.data[msg.step - 3:msg.step]
        record(msg, raw)

    def verify_jpeg(msg):
        assert msg.format == 'jpeg'
        data = bytes(msg.data)
        assert data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9')
        # SOF0 of the synthetic baseline JPEG, 8-bit precision followed by H and W.
        sof = data.index(b'\xff\xc0')
        assert data[sof+4:sof+9] == bytes.fromhex('08 05a0 0b40')
        record(msg, jpeg)

    node.create_subscription(Image, '/camera/image', verify_raw, qos_profile_sensor_data)
    node.create_subscription(CompressedImage, '/camera/image/compressed', verify_jpeg,
                             qos_profile_sensor_data)
    processes = []
    try:
        if args.decoder:
            processes.append(subprocess.Popen([args.decoder], start_new_session=True))
        host = ROOT / 'sh_folder/publish_insta360_data.sh'
        launch = [str(host)] if host.exists() else [
            'ros2', 'launch', 'rose_sensor_bringup', 'insta360_x5.launch.py']
        processes.append(subprocess.Popen([
            *launch, 'test_pattern:=true',
            f'domain_id:={domain}', f'camera_transport:={args.mode}',
        ], start_new_session=True))
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline and all(p.poll() is None for p in processes):
            rclpy.spin_once(node, timeout_sec=0.2)
            if (rates.keys() == expected_rates and (not expect_raw or len(raw) >= 61)
                    and (not expect_jpeg or len(jpeg) >= 61)):
                break
        assert rates.keys() == expected_rates, f'Missing diagnostic rates: {expected_rates - rates.keys()}'
        print(f'X5 diagnostics: {rates}')
        for topic, samples, expected in [('/camera/image', raw, expect_raw),
                                         ('/camera/image/compressed', jpeg, expect_jpeg)]:
            assert node.count_publishers(topic) == int(expected), topic
            if not expected:
                assert not samples
                continue
            assert len(samples) >= 61, f'{topic}: only {len(samples)} frames'
            times, sizes = zip(*samples.values())
            fps = (len(times) - 1) / (times[-1] - times[0])
            print(f'{topic}: {len(times)} frames, {fps:.1f} Hz, {sum(sizes)/len(sizes):.0f} bytes/frame')
        if expect_raw and expect_jpeg:
            assert raw.keys() & jpeg.keys(), 'No common source timestamp'
    finally:
        for proc in reversed(processes):
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGINT)
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
