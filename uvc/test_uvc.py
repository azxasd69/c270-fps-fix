import re
import unittest
from pathlib import Path

from uvc import transform

DRIVER = Path(__file__).resolve().parents[1] / "driver"
C270 = bytes.fromhex((DRIVER / "config.hex").read_text())


def fixture(intervals, default=None, kind=7):
    header = bytearray([14, 36, 1, 1, 0, 0, 129, 0, 5, 0, 0, 0, 1, 0])
    fmt = bytearray([11, 36, 6, 1, 1, 1, 1, 0, 0, 0, 0])
    frame = bytearray(26)
    frame[0:5] = bytes([26 + len(intervals) * 4, 36, kind, 1, 1])
    frame[5:9] = bytes([128, 2, 224, 1])
    frame[13:17] = (3000000).to_bytes(4, "little")
    frame[21:25] = (intervals[0] if default is None else default).to_bytes(4, "little")
    frame[25] = len(intervals)
    for i in intervals:
        frame.extend(i.to_bytes(4, "little"))
    header[4:6] = (len(header) + len(fmt) + len(frame)).to_bytes(2, "little")
    raw = (
        bytearray([9, 2, 0, 0, 1, 1, 0, 128, 50, 9, 4, 0, 0, 0, 14, 2, 0, 0])
        + header
        + fmt
        + frame
    )
    raw[2:4] = len(raw).to_bytes(2, "little")
    return bytes(raw)


class Tests(unittest.TestCase):
    def test_device(self):
        r = transform(C270)
        self.assertEqual((r.examined, r.changed, len(r.data)), (38, 28, 2354))
        self.assertEqual(r.data[4:207], C270[4:207])
        self.assertEqual(r.data[1941:], C270[2053:])
        table = (
            (DRIVER / "table.h").read_text().split("limited[] = {")[1].split("};")[0]
        )
        self.assertEqual(
            r.data[207:1941], bytes(map(int, re.findall(r"\d+", table)))[:1734]
        )
        self.assertEqual(transform(r.data).data, r.data)

    def test_other(self):
        original = fixture([333333, 400000, 500000])
        result = transform(original)
        self.assertEqual(result.changed, 1)
        self.assertEqual(int.from_bytes(result.data[56:60], "little"), 2500000)
        self.assertEqual(result.data[-8:], original[-8:])
        self.assertEqual(transform(result.data).changed, 0)
        fast = fixture([166666, 333333, 400000], default=166666)
        self.assertEqual(transform(fast).data, fixture([166666, 400000]))
        for rates in ([333333, 500000], [333667, 400000], [400000]):
            raw = fixture(rates)
            self.assertEqual(transform(raw).data, raw)

    def test_bad(self):
        for i in range(len(C270)):
            with self.assertRaises(ValueError):
                transform(C270[:i])
        for raw in [
            fixture([0, 333333]),
            fixture([333333, 333333]),
            fixture([400000, 333333]),
            fixture([333333, 400000], default=1),
        ]:
            with self.assertRaises(ValueError):
                transform(raw)
        for i in (9, 207, 211, 250, 275):
            raw = bytearray(C270)
            raw[i] = 0
            with self.assertRaises(ValueError):
                transform(raw)
