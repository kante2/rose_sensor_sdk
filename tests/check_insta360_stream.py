"""Run the standalone X5 script with a synthetic MJPEG source and verify ROS output."""
import os
from pathlib import Path
import signal
import subprocess
import time

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image


ROOT = Path(__file__).resolve().parents[1]


def main():
    # Keep test frames out of the robot's domain.
    domain = '104'
    os.environ.update(ROS_DOMAIN_ID=domain, ROS_LOCALHOST_ONLY='1')
    rclpy.init()
    node = rclpy.create_node('check_insta360_image')
    arrivals = []

    def verify(msg):
        assert (msg.width, msg.height, msg.step) == (1920, 640, 5760)
        assert msg.encoding == 'bgr8'
        assert msg.header.frame_id == 'insta360_link'
        assert msg.header.stamp.sec > 0
        assert len(msg.data) == msg.height * msg.step
        # The leftmost and rightmost upper SMPTE bars should differ.
        assert msg.data[:3] != msg.data[msg.step - 3:msg.step]
        arrivals.append(time.monotonic())

    node.create_subscription(Image, '/camera/image', verify, qos_profile_sensor_data)
    proc = subprocess.Popen([
        str(ROOT / 'sh_folder/publish_insta360_data.sh'), 'test_pattern:=true',
        f'domain_id:={domain}',
    ], start_new_session=True)
    try:
        deadline = time.monotonic() + 15
        while len(arrivals) < 61 and time.monotonic() < deadline and proc.poll() is None:
            rclpy.spin_once(node, timeout_sec=0.2)
        assert len(arrivals) >= 61, f'Only received {len(arrivals)} frames'
        fps = (len(arrivals) - 1) / (arrivals[-1] - arrivals[0])
        print(f'/camera/image: {len(arrivals)} frames, 1920x640 bgr8, {fps:.1f} Hz')
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGINT)
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                raise
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
