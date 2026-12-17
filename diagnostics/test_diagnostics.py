import shutil
import unittest
from unittest.mock import patch

import diagnostics as d


def frames(frame):
    return d.analyze(frame * 10, [i / 25 for i in range(10)])


class Tests(unittest.TestCase):
    def test_blanks(self):
        for color, label in [
            ((0, 0, 0), "black"),
            ((253, 253, 253), "white"),
            ((0, 240, 0), "green"),
        ]:
            self.assertIn(label, frames(bytes(color) * d.W * d.H)["issues"])

    def test_stripes(self):
        for direction in ("horizontal", "vertical"):
            frame = b"".join(
                bytes([220 if (x if direction == "vertical" else y) % 4 < 2 else 40])
                * 3
                for y in range(d.H)
                for x in range(d.W)
            )
            self.assertIn(direction + " stripes", frames(frame)["issues"])

    def test_corruption(self):
        self.assertIn("corrupt frame", d.analyze(b"a", [])["issues"])
        self.assertIn("static", frames(b"A" * d.FRAME)["issues"])
        self.assertIsNone(d.recommend([frames(bytes(d.FRAME))]))

    def test_fps(self):
        raw = b"".join(
            bytes([i + 70] * 3 + [i + 100] * 3) * (d.FRAME // 6) for i in range(10)
        )
        good = d.analyze(raw, [i / 25 for i in range(10)])
        slow = d.analyze(raw, [i / 10 for i in range(10)])
        self.assertEqual(good["measured_fps"], 25)
        self.assertEqual(good["status"], "ok")
        self.assertIn("low fps", slow["issues"])
        self.assertEqual(d.recommend([slow, good]), good)

    def test_regression(self):
        for base in (152, 215, 243):
            raw = b"".join(
                bytes([base + i % 2 - x // 24] * 3)
                for i in range(10)
                for y in range(d.H)
                for x in range(d.W)
            )
            report = d.analyze(raw, [i / 25 for i in range(10)])
            self.assertIn("white" if base == 243 else "low detail", report["issues"])
            self.assertIsNone(d.recommend([report]))
        raw = b"".join(
            bytes([(210 if x // 8 % 2 else 30) + 8 * (y % 2) + i] * 3)
            for i in range(10)
            for y in range(d.H)
            for x in range(d.W)
        )
        log = " ".join("pts_time:" + str(i / 25) for i in range(11))
        with patch.object(d, "_run", return_value=(0, raw, log)):
            report = d.probe("fake")
            self.assertEqual(report["status"], "ok", report)
            self.assertEqual(report["measured_fps"], 25)

    def test_modes(self):
        mode = dict(size="640x480", format="mjpeg", fps=25)
        windows = "vcodec=mjpeg  min s=640x480 fps=5 max s=640x480 fps=25"
        linux = "[0]: 'MJPG'\n Size: Discrete 640x480\n Interval: Discrete 0.040s (25.000 fps)"
        self.assertIn(mode, d._parse_modes(windows, True))
        self.assertEqual([mode], d._parse_modes(linux, False))
        self.assertEqual(
            d._names(
                '"Same" (video)\n Alternative name "cam1"\n"Same" (video)\n Alternative name "cam2"'
            ),
            ["cam1", "cam2"],
        )

    def test_probe_errors(self):
        with patch.object(d, "_run", return_value=(1, b"", "device already in use")):
            self.assertIn("busy", d.probe("fake")["issues"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg unavailable")
    def test_end_to_end(self):
        result = d._capture(
            [
                "ffmpeg",
                "-hide_banner",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=640x480:rate=25",
            ],
            "640x480",
            25,
            "mjpeg",
            1,
        )
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(result["frames"], 25)


if __name__ == "__main__":
    unittest.main()
