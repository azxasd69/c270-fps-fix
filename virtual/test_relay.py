import shutil
import sys
import time
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace
import relay


class Tests(unittest.TestCase):
    def test_fallback_is_bounded(self):
        sizes = []

        def fail(command, stop):
            sizes.append(command[command.index("-video_size") + 1])
            raise relay.SourceError("synthetic busy camera")
            yield

        args = SimpleNamespace(
            size="1280x720", strict=False, device="Fake", fps=25, ffmpeg="ffmpeg"
        )
        with patch("relay.frames", fail), patch("time.sleep"):
            with self.assertRaisesRegex(RuntimeError, "three failed"):
                relay.relay(args, Mock(), Mock(), lambda: False)
        self.assertEqual(sizes, ["1280x720", "640x480", "640x480"])

    def test_select(self):
        names = [relay.OBS, "HD C270", "Another USB camera"]
        self.assertEqual(relay.select(names, None), "HD C270")
        self.assertEqual(relay.select(names, names[2]), names[2])
        for bad in [relay.OBS, "USB", "not present"]:
            with self.assertRaises(RuntimeError):
                relay.select(names, bad)
        with self.assertRaises(RuntimeError):
            relay.select(names + ["HD C270"], None)
        with self.assertRaises(RuntimeError):
            relay.select(["HD C270"], None)

    def test_timeout(self):
        start = time.monotonic()
        source = relay.frames(
            [sys.executable, "-c", "import time;time.sleep(30)"],
            lambda: False,
            timeout=0.25,
        )
        with self.assertRaises(relay.SourceError):
            next(source)
        self.assertLess(time.monotonic() - start, 5)

    def test_partial(self):
        with self.assertRaises(relay.SourceError):
            next(relay.frames([sys.executable, "-c", "print(42)"], lambda: False))

    def test_stop(self):
        self.assertEqual(
            list(
                relay.frames(
                    [sys.executable, "-c", "import time;time.sleep(30)"], lambda: True
                )
            ),
            [],
        )

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg unavailable")
    def test_synthetic(self):
        cmd = relay.capture_command("ffmpeg", "Mock camera", "640x480", 25)
        self.assertEqual(cmd[cmd.index("-framerate") + 1], "25")
        cmd[cmd.index("-f") : cmd.index("-an")] = [
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x480:rate=25",
            "-frames:v",
            "5",
        ]
        source = relay.frames(cmd, lambda: False)
        try:
            frame = next(source)
            self.assertEqual(len(frame), relay.FRAME_BYTES)
            self.assertEqual(frame[:120], bytes(120))
            self.assertGreater(max(frame[900:1500]), 100)
        finally:
            source.close()


if __name__ == "__main__":
    unittest.main()
