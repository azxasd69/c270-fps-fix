import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import c270

INFO = """
    [0]: 'YUYV' (YUYV 4:2:2)
        Size: Discrete 1280x720
            Interval: Discrete 0.040s (25.000 fps)
    [1]: 'MJPG' (Motion-JPEG, compressed)
        Size: Discrete 1280x720
            Interval: Discrete 0.033s (30.000 fps)
            Interval: Discrete 0.040s (25.000 fps)
        Size: Discrete 640x480
            Interval: Discrete 0.033s (30.000 fps)
"""


class Tests(unittest.TestCase):
    def test_rates(self):
        self.assertTrue(c270.supports(INFO, "1280x720", 25))
        self.assertFalse(c270.supports(INFO, "640x480", 25))
        self.assertFalse(c270.supports(INFO.replace("MJPG", "YUYV"), "1280x720", 25))
        self.assertFalse(
            c270.supports(INFO.replace("25.000", "24.999"), "1280x720", 25)
        )

    def test_sysfs(self):
        with tempfile.TemporaryDirectory() as top:
            root = Path(top)
            usb = root / "usb"
            interface = usb / "interface"
            interface.mkdir(parents=True)
            (usb / "idVendor").write_text("046d\n")
            (usb / "idProduct").write_text("0825\n")
            for i in range(2):
                node = root / f"video{i}"
                node.mkdir()
                (node / "index").write_text(str(i))
                (node / "device").symlink_to(interface)
                (node / "name").write_text(c270.LABEL)
            self.assertEqual(list(c270.cameras(root)), ["/dev/video0"])
            self.assertIsNone(c270.output(root))
            virtual = root / "virtual" / "video8"
            virtual.mkdir(parents=True)
            (virtual / "name").write_text(c270.LABEL)
            (root / "video8").symlink_to(virtual)
            self.assertEqual(c270.output(root), "/dev/video8")
            (usb / "idProduct").write_text("9999")
            self.assertEqual(list(c270.cameras(root)), [])
            self.assertEqual(list(c270.cameras(root, "046D:9999")), ["/dev/video0"])
            (root / "video0" / "index").write_text("1")
            self.assertEqual(list(c270.cameras(root, "046d:9999")), [])

    def test_explicit_opt_in(self):
        for options in [
            ["--usb-id", "1234:5678"],
            ["--device", "/dev/video2", "--usb-id", "bad"],
        ]:
            with (
                patch("sys.argv", ["c270", "start", *options]),
                patch("subprocess.check_output") as run,
            ):
                with self.assertRaises(SystemExit):
                    c270.main()
                run.assert_not_called()

    def test_start(self):
        with (
            patch("sys.argv", ["c270", "start"]),
            patch("c270.cameras", return_value=["/dev/video0"]),
            patch("shutil.which", return_value=True),
            patch("subprocess.check_output", return_value=INFO),
            patch("c270.output", return_value="/dev/video8"),
            patch("os.access", return_value=True),
            patch("c270.set_rate") as rate,
            patch("c270.stream") as execute,
        ):
            c270.main()
            rate.assert_called_once_with("/dev/video8")
            args = execute.call_args.args[0]
            self.assertEqual(args[args.index("-framerate") + 1], "25")
            self.assertEqual(args[-1], "/dev/video8")
            self.assertNotIn("30", args)

    def test_empty_start_retries(self):
        with (
            patch("time.sleep"),
            patch("subprocess.Popen") as popen,
            patch("select.select", return_value=([], [], [])),
        ):
            with self.assertRaisesRegex(SystemExit, "three attempts"):
                c270.stream(["ffmpeg"])
            self.assertEqual(popen.call_count, 3)

    def test_no_device(self):
        with (
            patch("sys.argv", ["c270", "start"]),
            patch("c270.cameras", return_value=[]),
            patch("subprocess.run") as run,
        ):
            with self.assertRaises(SystemExit):
                c270.main()
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
