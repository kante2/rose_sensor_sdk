"""Shared DDS interface selection and ROS context lifetimes."""
import os
import socket
from contextlib import contextmanager
from ipaddress import IPv4Address
from pathlib import Path

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor

TOPIC = "/go2/lowstate"


def load_network():
    if "ROSE_NETWORK_CONFIG" in os.environ:
        path = Path(os.environ["ROSE_NETWORK_CONFIG"])
    else:
        path = Path(get_package_share_directory("rose_go2_bridge")) / "config/network.yaml"
    return yaml.safe_load(path.read_text())


def configure_dds(on_jetson, *, navigation_domain=None, local_ip=None, go2_ip=None):
    network = load_network()
    jetson = str(IPv4Address(local_ip or os.getenv("JETSON_IP", network["wifi_ip"])))
    robot_ip = str(IPv4Address(go2_ip or network["go2_ip"]))
    domain = int(network["go2_bridge_domain"] if navigation_domain is None else navigation_domain)
    if not 1 <= domain <= 232:
        raise ValueError("Go2 output domain must be in 1..232, separate from wired domain 0")
    if on_jetson:
        local_ip = jetson
        peers = ""
    else:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect((jetson, 9))
            local_ip = sock.getsockname()[0]
        peers = f'<Peers><Peer address="{jetson}"/></Peers>'
    # Navigation subscribers use normal DDS discovery. The standalone bridge
    # retains its private unicast domain and explicit PC peer configuration.
    discovery = "" if navigation_domain is not None else (
        f'<Discovery><ParticipantIndex>auto</ParticipantIndex>{peers}</Discovery>'
    )
    multicast = "spdp" if navigation_domain is not None else "false"
    wifi = (
        f'<Domain Id="{domain}"><General><Interfaces><NetworkInterface address="{local_ip}"/>'
        f'</Interfaces><AllowMulticast>{multicast}</AllowMulticast></General>{discovery}</Domain>'
    )
    robot = (
        f'<Domain Id="0"><General><Interfaces><NetworkInterface address="{robot_ip}"/>'
        '</Interfaces><AllowMulticast>spdp</AllowMulticast></General></Domain>' if on_jetson else ""
    )
    os.environ.pop("ROS_LOCALHOST_ONLY", None)
    os.environ.update(RMW_IMPLEMENTATION="rmw_cyclonedds_cpp",
                      CYCLONEDDS_URI=f"<CycloneDDS>{robot}{wifi}</CycloneDDS>")
    return domain


@contextmanager
def ros_node(name, domain):
    context = Context()
    context.init(domain_id=domain)
    try:
        node = rclpy.create_node(name, context=context, enable_rosout=False,
                                 start_parameter_services=False)
        try:
            yield node
        finally:
            node.destroy_node()
    finally:
        context.try_shutdown()


@contextmanager
def executor_for(node):
    executor = SingleThreadedExecutor(context=node.context)
    executor.add_node(node)
    try:
        yield executor
    finally:
        executor.shutdown()
