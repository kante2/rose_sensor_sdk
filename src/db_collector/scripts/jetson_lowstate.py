"""Compatibility entry point for source checkouts."""
import os
from pathlib import Path
import sys

src = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(src / "rose_go2_bridge"))
os.environ.setdefault("ROSE_NETWORK_CONFIG", str(src / "rose_sensor_bringup/config/network.yaml"))

from rose_go2_bridge.cli import main

if __name__ == "__main__":
    main(default_output=src / "db_collector/data")
