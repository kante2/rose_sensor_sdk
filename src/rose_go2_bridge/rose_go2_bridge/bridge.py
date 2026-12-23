from rclpy.qos import qos_profile_sensor_data
from unitree_go.msg import LowState

from .runtime import TOPIC, configure_dds, executor_for, ros_node


def connect(wired, wifi):
    """Forward serialized messages without decoding motor and IMU fields."""
    publisher = wifi.create_publisher(LowState, TOPIC, qos_profile_sensor_data)
    wired.create_subscription(LowState, "/lowstate", publisher.publish, qos_profile_sensor_data, raw=True)


def publish(*, navigation_domain=None, local_ip=None, go2_ip=None):
    domain = configure_dds(on_jetson=True, navigation_domain=navigation_domain,
                           local_ip=local_ip, go2_ip=go2_ip)
    with ros_node("go2_wired_receiver", 0) as wired, ros_node("go2_jetson_publisher", domain) as wifi:
        connect(wired, wifi)
        print(f"Jetson: /lowstate (유선, domain 0) → {TOPIC} (Wi-Fi, domain {domain})", flush=True)
        with executor_for(wired) as executor:
            executor.spin()
