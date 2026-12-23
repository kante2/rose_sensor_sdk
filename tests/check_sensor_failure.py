"""Exercise real launch shutdown on loopback without opening sensor hardware."""
from pathlib import Path
import subprocess
import tempfile


def main():
    host = Path(__file__).resolve().parents[1] / 'scripts/run.sh'
    launch = [str(host), 'both'] if host.exists() else [
        'ros2', 'launch', 'rose_sensor_bringup', 'navigation_sensors.launch.py',
        'start_camera:=true',
    ]
    with tempfile.TemporaryDirectory() as tmp:
        missing = Path(tmp) / 'missing.json'
        result = subprocess.run([
            *launch, 'local_ip:=127.0.0.1', 'domain_id:=104', 'test_pattern:=true',
            f'lidar_config:={missing}',
        ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
    print(result.stdout)
    if result.returncode != 1 or not all(message in result.stdout for message in [
        f'Livox initialization failed for {missing}',
        'MID-360 node exited with status 1',
        'insta360_x5_node',
        'process has finished cleanly',
    ]):
        raise SystemExit('Expected a LiDAR configuration error to stop the combined launch')


if __name__ == '__main__':
    main()
