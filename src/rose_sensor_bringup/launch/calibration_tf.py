"""Publish the navigation optical pose and the MID-360 startup gravity alignment."""
import json
import math
from pathlib import Path
import sys

from geometry_msgs.msg import TransformStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu
from tf2_ros import StaticTransformBroadcaster


def read_pose(path):
    obj = json.loads(Path(path).read_text())
    keys = ('camX', 'camY', 'camZ', 'camRoll', 'camPitch', 'camYaw')
    values = [obj.get(k) for k in keys]
    for key, value, limit in zip(keys, values, [3]*3 + [2*math.pi]*3):
        if type(value) not in (float, int) or not math.isfinite(value) or abs(value) > limit:
            raise ValueError(f'Invalid {path} field {key}')
    return tuple(map(float, values))


def transform(parent, child, x=0., y=0., z=0., roll=0., pitch=0., yaw=0.):
    msg = TransformStamped()
    msg.header.frame_id = parent
    msg.child_frame_id = child
    t = msg.transform.translation
    t.x, t.y, t.z = x, y, z
    # ROS fixed-axis RPY: Rz(yaw) Ry(pitch) Rx(roll).
    sr, sp, sy = (math.sin(v/2) for v in (roll, pitch, yaw))
    cr, cp, cy = (math.cos(v/2) for v in (roll, pitch, yaw))
    q = msg.transform.rotation
    q.x = sr*cp*cy - cr*sp*sy
    q.y = cr*sp*cy + sr*cp*sy
    q.z = cr*cp*sy - sr*sp*cy
    q.w = cr*cp*cy + sr*sp*sy
    return msg


def level_transform(ax, ay, az):
    # ARISE's inverse of Rx(phi) Ry(theta), with the MID-360 identity IMU rotation.
    return transform('sensor', 'livox_frame', roll=math.atan2(ay, az),
                     pitch=-math.atan2(ax, math.hypot(ay, az)))


class CalibrationTF(Node):
    def __init__(self, mode, path):
        super().__init__('rose_calibration_tf')
        self.broadcaster = StaticTransformBroadcaster(self)
        self.frames = []
        if mode == 'sdk':
            pose = read_pose(path)
            self.frames = [transform('sensor', 'camera', *pose),
                           transform('camera', 'insta360_link')]
            self.publish_frames()
            self.get_logger().info(f'sensor -> camera -> insta360_link from {path}: {pose}')
        self.samples = []
        self.imu = self.create_subscription(Imu, '/imu/data', self.on_imu, qos_profile_sensor_data)
        self.get_logger().info('Keep MID-360 still for initial sensor -> livox_frame alignment')

    def publish_frames(self):
        stamp = self.get_clock().now().to_msg()
        for frame in self.frames:
            frame.header.stamp = stamp
        # Humble transient-local history retains only the last TFMessage.
        self.broadcaster.sendTransform(self.frames)

    def on_imu(self, msg):
        a, w = msg.linear_acceleration, msg.angular_velocity
        if (msg.header.frame_id != 'livox_frame' or a.z <= 0 or
                not all(map(math.isfinite, (a.x, a.y, a.z, w.x, w.y, w.z))) or
                math.hypot(w.x, w.y, w.z) > 0.08):
            self.samples.clear()
            return
        self.samples.append((a.x, a.y, a.z))
        if len(self.samples) < 100:
            return
        mean = tuple(sum(axis)/len(self.samples) for axis in zip(*self.samples))
        if max(math.dist(v, mean) for v in self.samples) > 0.08 * math.hypot(*mean):
            self.samples.clear()
            return
        self.frames.append(level_transform(*mean))
        self.publish_frames()
        self.destroy_subscription(self.imu)
        self.get_logger().info(f'Published sensor -> livox_frame from mean acceleration {mean}')


if __name__ == '__main__':
    rclpy.init(args=[])
    try:
        node = CalibrationTF(*sys.argv[1:])
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
