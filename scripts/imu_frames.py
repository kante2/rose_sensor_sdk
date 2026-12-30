"""RViz annotations measured from the existing LiDAR to IMU transform."""
import math

from geometry_msgs.msg import Point
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.signals import SignalHandlerOptions
from tf2_ros import Buffer, TransformListener, TransformException
from visualization_msgs.msg import Marker, MarkerArray


def annotations(t):
    delta = (t.translation.x, t.translation.y, t.translation.z)
    result = MarkerArray()

    def marker(kind, xyz):
        m = Marker()
        m.header.frame_id = 'livox_frame'
        m.ns = 'mid360'
        m.id = len(result.markers)
        m.type = kind
        m.pose.orientation.w = 1.
        m.pose.position = Point(x=xyz[0], y=xyz[1], z=xyz[2])
        m.color.r, m.color.g, m.color.b, m.color.a = 1., 0.78, 0.30, 1.
        m.lifetime.sec = 3
        result.markers.append(m)
        return m

    line = marker(Marker.LINE_LIST, (0., 0., 0.))
    line.scale.x = 0.00045
    line.points = [Point(), Point(x=delta[0], y=delta[1], z=delta[2])]
    x, y, z = delta
    for text, pos in [('LiDAR   livox_frame', (0., 0., 0.031)),
                      ('IMU   imu_link', (x, y, z - 0.008))]:
        m = marker(Marker.TEXT_VIEW_FACING, pos)
        m.scale.z = 0.004
        m.color.g = m.color.b = 1.
        m.text = text
    label = marker(Marker.TEXT_VIEW_FACING, (x/2 + 0.015, y/2 + 0.02, z/2))
    label.scale.z = 0.004
    label.text = f'{math.hypot(*delta)*1000:.2f} mm'
    return result


def main():
    rclpy.init(signal_handler_options=SignalHandlerOptions.SIGINT)
    node = rclpy.create_node('rose_imu_frame_comparison')
    buffer = Buffer()
    listener = TransformListener(buffer, node)
    pub = node.create_publisher(MarkerArray, '/rose/imu_frame_comparison', 1)

    def update():
        try:
            transform = buffer.lookup_transform('livox_frame', 'imu_link', rclpy.time.Time())
        except TransformException:
            node.get_logger().warning('Waiting for livox_frame -> imu_link', throttle_duration_sec=5.)
            return
        pub.publish(annotations(transform.transform))

    node.create_timer(0.5, update)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
