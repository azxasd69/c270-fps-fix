"""Offline UVC descriptor experiments. Never load the result into a camera."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Result:
    data: bytes
    changed: int
    examined: int


def _read(buf, offset, n=2):
    if offset + n > len(buf):
        raise ValueError("truncated field")
    return int.from_bytes(buf[offset : offset + n], "little")


def _frame(record):
    if len(record) < 26:
        raise ValueError("truncated frame descriptor")
    count = record[25]
    if not count:
        if len(record) != 38:
            raise ValueError("invalid continuous interval")
        return False
    if len(record) != 26 + count * 4:
        raise ValueError("invalid discrete interval count")
    intervals = [_read(record, 26 + 4 * i, 4) for i in range(count)]
    default = _read(record, 21, 4)
    if (
        0 in intervals
        or sorted(set(intervals)) != intervals
        or default not in intervals
    ):
        raise ValueError("invalid interval table")
    if 333333 not in intervals or 400000 not in intervals:
        return False
    index = intervals.index(333333)
    del record[26 + 4 * index : 30 + 4 * index]
    record[0] -= 4
    record[25] -= 1
    if default == 333333:
        record[21:25] = (400000).to_bytes(4, "little")
    if not index:
        max_rate = _read(record, 13, 4)
        new_max = max_rate * 333333 // intervals[1]
        if intervals[1] == 400000:
            new_max = max_rate * 5 // 6
        record[13:17] = max(new_max, _read(record, 9, 4)).to_bytes(4, "little")
    return True


def transform(data):
    """Return a compact copy of a complete USB configuration descriptor."""
    if len(data) < 9 or data[:2] != bytes((9, 2)) or _read(data, 2) != len(data):
        raise ValueError("expected a single complete configuration")
    buf = bytearray()
    pos = changed = examined = 0
    streaming = False
    end = 0
    header = None
    while pos < len(data):
        length = data[pos]
        if length < 2 or pos + length > len(data):
            raise ValueError("invalid descriptor length")
        rec = bytearray(data[pos : pos + length])
        if rec[1] == 4:
            if len(rec) < 9:
                raise ValueError("truncated interface")
            if pos < end:
                raise ValueError("overlapping interface")
            streaming = rec[3] == 0 and rec[5:7] == b"\x0e\x02"
            header = None
        elif streaming and rec[1] == 36:
            if len(rec) < 3:
                raise ValueError("truncated class descriptor")
            if rec[2] == 1:
                if (
                    header is not None
                    or len(rec) < 13
                    or len(rec) < 13 + rec[3] * rec[12]
                ):
                    raise ValueError("invalid input header")
                header = len(buf)
                end = pos + _read(rec, 4)
                if end > len(data) or end < pos + length:
                    raise ValueError("invalid stream length")
            elif rec[2] in (5, 7):
                if header is None or pos >= end:
                    raise ValueError("frame outside stream")
                examined += 1
                changed += int(_frame(rec))
        if pos < end and (rec[1] != 36 or pos + length > end):
            raise ValueError("invalid stream boundary")
        buf.extend(rec)
        pos += length
        if pos == end and header is not None:
            buf[header + 4 : header + 6] = (len(buf) - header).to_bytes(2, "little")
    buf[2:4] = len(buf).to_bytes(2, "little")
    return Result(bytes(buf), changed, examined)
