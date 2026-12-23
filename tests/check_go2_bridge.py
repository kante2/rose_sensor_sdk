"""Forward synthetic LowState on two loopback domains and read back the bag."""
import os
from pathlib import Path
import tempfile

from rclpy.qos import qos_profile_sensor_data
from rclpy.serialization import deserialize_message
import rosbag2_py as bag
from unitree_go.msg import LowState

from rose_go2_bridge.bridge import connect
from rose_go2_bridge.recorder import record
from rose_go2_bridge.runtime import TOPIC, executor_for, ros_node


def main():
    os.environ.update(
        RMW_IMPLEMENTATION="rmw_cyclonedds_cpp",
        CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/>'
                       '</Interfaces></General></Domain></CycloneDDS>',
    )
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp)
        with ros_node("test_wired", 105) as wired, ros_node("test_wifi", 106) as wifi:
            connect(wired, wifi)
            source = wired.create_publisher(LowState, "/lowstate", qos_profile_sensor_data)
            with executor_for(wired) as executor:
                def send():
                    source.publish(LowState(tick=42))
                    executor.spin_once(timeout_sec=0.05)

                wifi.create_timer(0.05, send)
                record(wifi, 1, output, "sqlite3")

        reader = bag.SequentialReader()
        reader.open(bag.StorageOptions(uri=str(next(output.iterdir())), storage_id="sqlite3"),
                    bag.ConverterOptions("", ""))
        count = 0
        while reader.has_next():
            topic, message, stamp = reader.read_next()
            assert topic == TOPIC and stamp > 0
            assert deserialize_message(message, LowState).tick == 42
            count += 1
        assert count > 0
        print(f"Verified {count} forwarded LowState messages")


if __name__ == "__main__":
    main()
