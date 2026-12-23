import time

from rclpy.serialization import deserialize_message
from rclpy.qos import qos_profile_sensor_data
from unitree_go.msg import LowState

from .runtime import TOPIC, executor_for


def view(node, screen):
    latest = None
    arrival = None
    total = 0

    def receive(data):
        nonlocal latest, arrival, total
        latest = data
        arrival = time.monotonic()
        total += 1

    node.create_subscription(LowState, TOPIC, receive, qos_profile_sensor_data, raw=True)
    rate_start = time.monotonic()
    base_count = 0
    hz = None
    last_tick = None
    tick_changed_at = rate_start

    def display():
        nonlocal rate_start, base_count, hz, last_tick, tick_changed_at
        now = time.monotonic()
        if now - rate_start >= 1:
            hz = (total - base_count) / (now - rate_start)
            rate_start, base_count = now, total
        lines = [f"{TOPIC}   |   Jetson 발행 → PC Docker 구독   |   Ctrl+C 종료"]
        if latest is None:
            lines.append("첫 메시지 대기 중…")
        else:
            state = deserialize_message(latest, LowState)
            if state.tick != last_tick:
                last_tick, tick_changed_at = state.tick, now
            age = now - arrival
            if age >= 1:
                status = f"수신 중단 · 마지막 샘플 {age:.1f}초 전"
            elif now - tick_changed_at >= 1:
                status = "tick 갱신 대기"
            else:
                status = "수신 중"
            rate = "측정 중" if hz is None else f"{hz:.1f} Hz"
            lines.extend([
                f"{status}   |   {rate}   |   누적 {total}건   |   tick {state.tick}",
                "IMU RPY (rad)   " + "  ".join(f"{v:+.3f}" for v in state.imu_state.rpy),
                "다리    발 힘     hip(rad)   thigh(rad)   calf(rad)",
            ])
            for i, leg in enumerate(("FR", "FL", "RR", "RL")):
                motors = state.motor_state[3 * i:3 * i + 3]
                angles = "  ".join(f"{motor.q:+10.3f}" for motor in motors)
                lines.append(f"{leg}     {state.foot_force[i]:4d}   {angles}")
        print(("\033[H\033[J" if screen else "") + "\n".join(lines), flush=True)

    node.create_timer(0.2, display)
    with executor_for(node) as executor:
        executor.spin()
