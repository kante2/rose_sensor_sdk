import time
from datetime import datetime

from rclpy.qos import qos_profile_sensor_data
from unitree_go.msg import LowState

from .runtime import TOPIC, executor_for


def record(node, seconds, output, storage):
    import rosbag2_py as bag

    if storage not in bag.get_registered_writers():
        raise SystemExit(f"Missing rosbag2 writer for {storage}. Try --storage sqlite3.")
    path = output / ("jetson_lowstate_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    writer = None
    first = None
    count = 0

    def save(message):
        nonlocal writer, first, count
        stamp = time.time_ns()  # Unix receive time in the PC container.
        if writer is None:
            output.mkdir(parents=True, exist_ok=True)
            writer = bag.SequentialWriter()
            writer.open(bag.StorageOptions(uri=str(path), storage_id=storage), bag.ConverterOptions("", ""))
            metadata = dict(name=TOPIC, type="unitree_go/msg/LowState", serialization_format="cdr")
            try:
                topic = bag.TopicMetadata(id=0, **metadata)
            except TypeError:  # Humble has no topic id field.
                topic = bag.TopicMetadata(**metadata)
            writer.create_topic(topic)
            first = time.monotonic()
        writer.write(TOPIC, message, stamp)
        count += 1

    node.create_subscription(LowState, TOPIC, save, qos_profile_sensor_data, raw=True)
    start = time.monotonic()
    try:
        with executor_for(node) as executor:
            while first is None or time.monotonic() - first < seconds:
                executor.spin_once(timeout_sec=0.2)
                if first is None and time.monotonic() - start >= 10:
                    raise SystemExit(f"{TOPIC} 메시지가 10초 동안 도착하지 않았습니다.")
    finally:
        if writer is not None:
            writer.close()
            print(f"{count} LowState messages saved to {path}", flush=True)
