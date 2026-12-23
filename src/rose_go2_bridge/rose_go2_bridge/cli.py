import argparse
from pathlib import Path

from rclpy.executors import ExternalShutdownException

from .bridge import publish
from .recorder import record
from .runtime import configure_dds, ros_node
from .viewer import view


def main(default_output=Path("data")):
    parser = argparse.ArgumentParser(description="Go2 LowState bridge and PC tools")
    commands = parser.add_subparsers(dest="command", required=True)
    forward = commands.add_parser("publish")
    forward.add_argument("--navigation-domain", type=int, help="Use navigation DDS discovery")
    forward.add_argument("--local-ip", help="Jetson IP facing the navigation PC")
    forward.add_argument("--go2-ip", help="Jetson IP facing the wired Go2")
    commands.add_parser("view").add_argument("--screen", action="store_true")
    capture = commands.add_parser("record")
    capture.add_argument("seconds", type=int)
    capture.add_argument("--output", type=Path, default=default_output)
    capture.add_argument("--storage", choices=("mcap", "sqlite3"), default="mcap")
    args = parser.parse_args()
    if args.command == "record" and args.seconds <= 0:
        parser.error("seconds must be positive")
    try:
        if args.command == "publish":
            publish(navigation_domain=args.navigation_domain, local_ip=args.local_ip, go2_ip=args.go2_ip)
            return
        domain = configure_dds(on_jetson=False)
        with ros_node("go2_pc_subscriber", domain) as node:
            if args.command == "view":
                view(node, args.screen)
            else:
                record(node, args.seconds, args.output, args.storage)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
