"""Numerical checks for the static camera pose and the startup gravity rotation."""
import math
from pathlib import Path
from runpy import run_path
import tempfile
import unittest
from unittest.mock import Mock

from sensor_msgs.msg import Imu

ROOT = Path(__file__).resolve().parents[1] / 'src/rose_sensor_bringup'
tf = run_path(str(ROOT / 'launch/calibration_tf.py'))


class CalibrationTest(unittest.TestCase):
    def test_r10_optical_pose(self):
        # Fixed reference for the RPY convention, independent of subsequent calibration edits.
        m = tf['transform']('sensor', 'camera', 0.088, 0., 0.261,
                            -1.531029305220825, 0.000740951022235532, 1.5535901938409866)
        t, q = m.transform.translation, m.transform.rotation
        self.assertEqual((t.x, t.y, t.z), (0.088, 0., 0.261))
        for actual, expected in zip((q.x, q.y, q.z, q.w),
                                    (-0.49434426, -0.48553629, 0.50562028, 0.51402957)):
            self.assertAlmostEqual(actual, expected)

    def test_reject_partial_pose(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'pose.json'
            file.write_text('{"camX": 0.088}')
            with self.assertRaisesRegex(ValueError, 'camY'):
                tf['read_pose'](file)

    def test_level_frame(self):
        # The raw gravity direction must map onto the positive sensor Z axis.
        for g in [(0., 0., 1.), (0.36, -0.07, 0.92), (-0.1, 0.3, 0.97)]:
            m = tf['level_transform'](*g)
            self.assertEqual((m.header.frame_id, m.child_frame_id), ('sensor', 'livox_frame'))
            q = m.transform.rotation
            row_z = (2*(q.x*q.z-q.w*q.y), 2*(q.y*q.z+q.w*q.x), 1-2*(q.x*q.x+q.y*q.y))
            for actual, expected in zip(row_z, g):
                self.assertAlmostEqual(actual, expected/math.hypot(*g))

    def test_wait_for_stable_imu(self):
        node = Mock(samples=[], frames=[])
        msg = Imu()
        msg.header.frame_id = 'livox_frame'
        msg.linear_acceleration.z = 1.
        update = tf['CalibrationTF'].on_imu
        update(node, msg)
        msg.angular_velocity.z = 1.
        update(node, msg)
        msg.angular_velocity.z = 0.
        for _ in range(99):
            update(node, msg)
        node.publish_frames.assert_not_called()
        update(node, msg)
        node.publish_frames.assert_called_once()
        node.destroy_subscription.assert_called_once_with(node.imu)


if __name__ == '__main__':
    unittest.main()
