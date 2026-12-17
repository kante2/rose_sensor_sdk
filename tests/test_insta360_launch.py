"""Test X5 selection against synthetic V4L2 sysfs entries."""
from pathlib import Path
from runpy import run_path
import tempfile
import unittest


LAUNCH = Path(__file__).resolve().parents[1] / 'src/rose_sensor_bringup/launch/insta360_x5.launch.py'
find_x5 = run_path(str(LAUNCH))['find_x5']


class CameraSelectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sysfs = self.root / 'sys'
        self.dev = self.root / 'dev'
        self.sysfs.mkdir()
        (self.dev / 'v4l/by-id').mkdir(parents=True)

    def video(self, name, product, vendor, index):
        path = self.sysfs / name
        path.mkdir()
        (path / 'name').write_text(product)
        (path / 'index').write_text(str(index))
        usb = self.root / ('usb-' + name)
        (usb / 'interface').mkdir(parents=True)
        (usb / 'product').write_text(product)
        (usb / 'idVendor').write_text(vendor)
        (path / 'device').symlink_to(usb / 'interface')
        (self.dev / name).touch()

    def test_only_x5_capture_and_prefer_stable_id(self):
        self.video('video0', 'USB Webcam', '13d3', 0)
        self.video('video1', 'Insta360 X5', '2e1a', 1)
        with self.assertRaisesRegex(RuntimeError, 'No Insta360 device detected on USB'):
            find_x5(self.sysfs, self.dev, self.root / 'usb')
        with self.assertRaisesRegex(RuntimeError, 'USB device detected, but no X5 video'):
            find_x5(self.sysfs, self.dev, self.root)
        self.video('video2', 'Insta360 X5', '2e1a', 0)
        self.assertEqual(find_x5(self.sysfs, self.dev), str(self.dev / 'video2'))
        link = self.dev / 'v4l/by-id/usb-X5-video-index0'
        link.symlink_to(self.dev / 'video2')
        self.assertEqual(find_x5(self.sysfs, self.dev), str(link))

    def test_ambiguous_x5_requires_explicit_device(self):
        for name in ['video0', 'video2']:
            self.video(name, 'Insta360 X5', '2e1a', 0)
        with self.assertRaisesRegex(RuntimeError, 'Found 2'):
            find_x5(self.sysfs, self.dev)
