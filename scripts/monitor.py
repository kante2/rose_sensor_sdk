"""Read-only ROS 2 navigation sensor monitor for the Jetson."""
import argparse
import os
import sys
import time
from collections import deque
from functools import partial

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage, Image, Imu

try:
    from livox_ros_driver2.msg import CustomMsg
    from unitree_go.msg import LowState
except ImportError as error:
    sys.exit(f"{error}. Run ./scripts/build.sh all first.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Sample for 5 seconds and exit")
    parser.add_argument("--camera-transport", choices=["compressed", "raw", "both"],
                        default=os.getenv("CAMERA_TRANSPORT", "compressed"))
    args = parser.parse_args()
    topics = {
        "/go2/lowstate": LowState,
        "/lidar/scan": CustomMsg,
        "/imu/data": Imu,
    }
    if args.camera_transport != "raw":
        topics["/camera/image/compressed"] = CompressedImage
    if args.camera_transport != "compressed":
        topics["/camera/image"] = Image

    rclpy.init(args=[])
    node = rclpy.create_node("rose_sensor_monitor", enable_rosout=False,
                             start_parameter_services=False)
    arrivals = {topic: deque() for topic in topics}
    last = {}

    def receive(topic, _data):
        last[topic] = time.monotonic()
        arrivals[topic].append(last[topic])

    for topic, message_type in topics.items():
        depth = 100 if message_type in (LowState, Imu) else 5
        qos = QoSProfile(depth=depth, reliability=ReliabilityPolicy.BEST_EFFORT)
        # Count serialized messages without decoding images or point clouds.
        node.create_subscription(message_type, topic, partial(receive, topic), qos, raw=True)

    start = time.monotonic()
    refresh = start + (5 if args.once else 0)
    try:
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.1)
            now = time.monotonic()
            if now < refresh:
                continue
            lines = [
                f"ROSE SENSOR MONITOR    Domain {os.environ['ROS_DOMAIN_ID']}    DDS {os.environ['JETSON_IP']}",
                "",
                f"{'TOPIC':<27} {'PUB':>3}  {'STATUS':<11} {'RATE':>11}  {'LAST':>7}",
            ]
            healthy = True
            for topic, times in arrivals.items():
                while times and times[0] < now - 3:
                    times.popleft()
                count = node.count_publishers(topic)
                age = now - last[topic] if topic in last else None
                if age is not None and age < 2:
                    state = "RECEIVING"
                elif age is not None:
                    state = "STALE"
                else:
                    state = "WAITING" if count or now - start < 3 else "NO PUB"
                healthy &= state == "RECEIVING"
                rate = "--"
                if len(times) >= 2 and state == "RECEIVING" and times[-1] > times[0]:
                    unit = "FPS" if topic.startswith("/camera/") else "Hz"
                    rate = f"{(len(times)-1)/(times[-1]-times[0]):.1f} {unit}"
                delay = "--" if age is None else f"{age:.2f}s"
                lines.append(f"{topic:<27} {count:>3}  {state:<11} {rate:>11}  {delay:>7}")
            if not args.once:
                lines.append("\nCtrl+C  Stop monitor")
            clear = "\033[2J\033[H" if sys.stdout.isatty() and not args.once else ""
            print(clear + "\n".join(lines), flush=True)
            if args.once:
                return 0 if healthy else 1
            refresh = now + 1
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    sys.exit(main())
