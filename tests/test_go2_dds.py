"""Validate Go2 DDS configuration without opening a participant."""
import os
from pathlib import Path
from runpy import run_path
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

SRC = Path(__file__).resolve().parents[1] / "src"
configure_dds = run_path(str(SRC / "rose_go2_bridge/rose_go2_bridge/runtime.py"))["configure_dds"]


class Go2DdsTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, ROSE_NETWORK_CONFIG=str(SRC / "rose_sensor_bringup/config/network.yaml"),
                         JETSON_IP="192.168.0.54")
        env.start()
        self.addCleanup(env.stop)

    def test_navigation(self):
        self.assertEqual(configure_dds(True, navigation_domain=7, local_ip="192.168.0.22",
                                       go2_ip="192.168.123.42"), 7)
        root = ElementTree.fromstring(os.environ["CYCLONEDDS_URI"])
        for domain, ip in [("0", "192.168.123.42"), ("7", "192.168.0.22")]:
            general = root.find(f"Domain[@Id='{domain}']/General")
            self.assertEqual(general.find("Interfaces/NetworkInterface").get("address"), ip)
            self.assertEqual(general.findtext("AllowMulticast"), "spdp")

    def test_standalone(self):
        self.assertEqual(configure_dds(True), 23)
        root = ElementTree.fromstring(os.environ["CYCLONEDDS_URI"])
        self.assertEqual(root.findtext("Domain[@Id='0']/General/AllowMulticast"), "spdp")
        self.assertEqual(root.findtext("Domain[@Id='23']/General/AllowMulticast"), "false")

    def test_wired_domain_is_reserved(self):
        with self.assertRaises(ValueError):
            configure_dds(True, navigation_domain=0)
