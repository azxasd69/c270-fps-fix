"""Read-only, local FFmpeg webcam diagnostics for Windows and Linux."""

import glob
import re
import subprocess
import sys
from collections import Counter

W, H = 96, 54
FRAME = W * H * 3
WINDOWS = sys.platform == "win32"


def _run(args, timeout=10):
    try:
        p = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return p.returncode, p.stdout, p.stderr.decode("utf8", "replace")
    except subprocess.TimeoutExpired:
        return -1, b"", "timeout"


def list_devices(ffmpeg="ffmpeg"):
    """Return capture names. Duplicate DirectShow names use their alternative IDs."""
    if WINDOWS:
        _, _, info = _run(
            [
                ffmpeg,
                "-hide_banner",
                "-list_devices",
                "true",
                "-f",
                "dshow",
                "-i",
                "dummy",
            ]
        )
        return _names(info)
    if not sys.platform.startswith("linux"):
        raise OSError("Only DirectShow and Linux V4L2 are supported")
    return sorted(glob.glob("/dev/video[0-9]*"))


def _names(info):
    matches = re.findall(
        r'"([^"\n]+)" \(video\)(?:\r?\n[^\n]*Alternative name "([^"\n]+)")?', info
    )
    counts = Counter(n for n, _ in matches)
    return [n if counts[n] == 1 else alt for n, alt in matches if counts[n] == 1 or alt]


def list_modes(device, ffmpeg="ffmpeg"):
    """Return candidate modes. DirectShow exposes ranges, not all discrete intervals."""
    if WINDOWS:
        _, _, info = _run(
            [
                ffmpeg,
                "-hide_banner",
                "-list_options",
                "true",
                "-f",
                "dshow",
                "-i",
                "video=" + device,
            ]
        )
        return _parse_modes(info, True)
    _, stdout, _ = _run(["v4l2-ctl", "-d", device, "--list-formats-ext"])
    return _parse_modes(stdout.decode("ascii", "ignore"), False)


def _parse_modes(info, windows):
    modes = set()
    fmt = size = None
    for line in info.splitlines():
        if windows:
            match = re.search(
                r"(?:pixel_format|vcodec)=(mjpeg|yuyv422)\s+min s=(\d+x\d+) fps=([\d.]+)\s+max s=(\d+x\d+) fps=([\d.]+)",
                line,
            )
            if match:
                fmt, small, lo, big, hi = match.groups()
                for size in {small, big}:
                    for rate in {float(lo), float(hi), 15, 20, 25, 30}:
                        if float(lo) <= rate <= float(hi):
                            modes.add((size, rate, fmt))
        else:
            if re.search(r"\[\d+\]:", line):
                fmt = (
                    "mjpeg"
                    if "'MJPG'" in line
                    else "yuyv422"
                    if "'YUYV'" in line
                    else None
                )
                size = None
            elif "Size:" in line:
                m = re.search(r"Discrete (\d+x\d+)", line)
                size = m[1] if m else None
            elif fmt and size:
                m = re.search(r"\(([\d.]+) fps\)", line)
                if m:
                    modes.add((size, float(m[1]), fmt))
    return [
        dict(size=s, fps=f, format=t)
        for s, f, t in sorted(modes, key=lambda m: (-_area(m[0]), -m[1], m[2]))
        if 0 < f <= 120
    ]


def _area(size):
    w, h = map(int, size.split("x"))
    return w * h


def _striped(values):
    jumps = [b - a for a, b in zip(values, values[1:]) if abs(b - a) > 32]
    return len(jumps) >= 6 and sum(a * b < 0 for a, b in zip(jumps, jumps[1:])) >= 5


def _classify(frame):
    r, g, b = frame[::3], frame[1::3], frame[2::3]
    if (
        sum(g) > len(g) * 120
        and sum(g) - max(sum(r), sum(b)) > len(g) * 90
        and sum(x > 120 for x in g) > 0.95 * len(g)
    ):
        return "green"
    gray = bytes((a + 2 * c + d) // 4 for a, c, d in zip(r, g, b))
    if sum(gray) >= 240 * len(gray) or gray.count(255) > 0.97 * len(gray):
        return "white"
    if max(gray) < 18 or gray.count(0) > 0.97 * len(gray):
        return "black"
    # Real scenes such as blinds have texture along the apparent stripes.
    vertical = sum(abs(a - b) for a, b in zip(gray, gray[W:])) / (W * (H - 1))
    horizontal = sum(
        abs(a - b) for i, (a, b) in enumerate(zip(gray, gray[1:]), 1) if i % W
    ) / ((W - 1) * H)
    if max(vertical, horizontal) < 2.0:
        return "low detail"
    if horizontal < 3 and _striped(
        [sum(gray[i : i + W]) / W for i in range(0, len(gray), W)]
    ):
        return "horizontal stripes"
    if vertical < 3 and _striped([sum(gray[i::W]) / H for i in range(W)]):
        return "vertical stripes"
    return None


def analyze(raw, times, size="1280x720", fps=25, format="mjpeg", errors=()):
    """Analyze RGB24 thumbnails with timestamp seconds. No frames in the result."""
    n, remainder = divmod(len(raw), FRAME)
    issues = list(errors)
    if remainder:
        issues.append("corrupt frame")
    if not n:
        issues.append("no frames")
    elif n < 3:
        issues.append("too few frames")
    tags = Counter()
    changed = 0
    prev = None
    for i in range(n):
        current = raw[i * FRAME : (i + 1) * FRAME]
        tags[_classify(current)] += 1
        if prev is not None and current != prev:
            changed += 1
        prev = current
    for name, count in tags.items():
        if name and count >= n * 0.8:
            issues.append(name)
    if (
        n
        and n - tags[None] >= 0.8 * n
        and not any(tag and count >= 0.8 * n for tag, count in tags.items())
    ):
        issues.append("mixed artifacts")
    if n >= 8 and not changed:
        issues.append("static")
    measured = 0.0
    if n >= 2 and len(times) == n and times[-1] > times[0]:
        measured = round((n - 1) / (times[-1] - times[0]), 3)
        if measured < fps * 0.8:
            issues.append("low fps")
        if any(b < a or b - a > max(0.5, 4 / fps) for a, b in zip(times, times[1:])):
            issues.append("irregular timestamps")
    elif n:
        issues.append("missing timestamps")
    issues = list(dict.fromkeys(issues))
    warnings = {
        "irregular timestamps",
        "low fps",
        "static",
        "horizontal stripes",
        "vertical stripes",
        "green",
    }
    status = "failed" if set(issues) - warnings else "warning" if issues else "ok"
    score = (
        round(
            min(1, measured / fps)
            * min(60, measured)
            * min(_area(size) / 921600, 4) ** 0.3,
            3,
        )
        if not issues
        else 0
    )
    return dict(
        size=size,
        fps=fps,
        format=format,
        status=status,
        measured_fps=measured,
        frames=n,
        score=score,
        issues=issues,
        changed_frames=changed,
    )


def recommend(results):
    return max(
        (r for r in results if r["status"] == "ok"),
        key=lambda r: r["score"],
        default=None,
    )


def probe(device, size="1280x720", fps=25, format="mjpeg", seconds=4, ffmpeg="ffmpeg"):
    if (
        not re.fullmatch(r"[1-9]\d{1,4}x[1-9]\d{1,4}", size)
        or not 0 < fps <= 120
        or not 1 <= seconds <= 30
        or format not in ("mjpeg", "yuyv422")
    ):
        raise ValueError("Invalid mode or duration")
    backend = "dshow" if WINDOWS else "v4l2"
    option = (
        ("-vcodec" if format == "mjpeg" else "-pixel_format")
        if WINDOWS
        else "-input_format"
    )
    return _capture(
        [
            ffmpeg,
            "-hide_banner",
            "-nostdin",
            "-nostats",
            "-f",
            backend,
            option,
            format,
            "-video_size",
            size,
            "-framerate",
            str(fps),
            "-i",
            ("video=" if WINDOWS else "") + device,
        ],
        size,
        fps,
        format,
        seconds,
    )


def _capture(args, size, fps, fmt, seconds):
    rc, raw, log = _run(
        args
        + [
            "-an",
            "-t",
            str(seconds),
            "-frames:v",
            str(min(600, max(3, int(fps * seconds)))),
            "-vf",
            f"scale={W}:{H}:flags=area,format=rgb24,showinfo",
            "-fps_mode",
            "passthrough",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        timeout=seconds + 9,
    )
    times = [float(v) for v in re.findall(r"\bpts_time:\s*([-+\d.eE]+)", log)]
    # showinfo may see one frame beyond FFmpeg's output duration cutoff.
    if len(times) == len(raw) // FRAME + 1:
        times.pop()
    errors = []
    if rc:
        errors.append(
            "timeout"
            if log == "timeout"
            else "busy"
            if re.search("already in use|device busy", log, re.I)
            else "capture error"
        )
    if re.search(
        r"corrupt decoded frame|error (?:while )?decoding|invalid jpeg|invalid (?:huffman|picture)|overread",
        log,
        re.I,
    ):
        errors.append("corrupt frame")
    return analyze(raw, times, size, fps, fmt, errors)
