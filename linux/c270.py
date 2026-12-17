#!/usr/bin/env python3
"""C270 preview and foreground V4L2 relay. Never write camera settings to disk."""

import argparse
import select
import signal
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

SYS = Path("/sys/class/video4linux")
LABEL = "C270 Fix 25fps"


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def cameras(root=SYS, usb_id="046d:0825"):
    for node in sorted(root.glob("video[0-9]*")):
        if not re.fullmatch(r"video[0-9]+", node.name) or read(node / "index") != "0":
            continue
        for parent in (node / "device").resolve().parents:
            vid, pid = read(parent / "idVendor"), read(parent / "idProduct")
            if vid and pid:
                if f"{vid}:{pid}".lower() == usb_id.lower():
                    yield "/dev/" + node.name
                break


def supports(info, size, fps):
    mjpeg = match = False
    for line in info.splitlines():
        if re.search(r"\[\d+\]:", line):
            mjpeg = "'MJPG'" in line
            match = False
        elif "Size:" in line:
            match = mjpeg and line.split()[-1] == size
        elif match and re.search(rf"\({fps}(?:\.0+)? fps\)", line):
            return True
    return False


def output(root=SYS):
    matches = [
        p
        for p in root.glob("video[0-9]*")
        if read(p / "name") == LABEL and "virtual" in p.resolve().parts
    ]
    if len(matches) > 1:
        raise SystemExit("Multiple matching loopbacks. Stop duplicate devices first.")
    return "/dev/" + matches[0].name if matches else None


def relay(source, target, size):
    return [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-nostats",
        "-progress",
        "pipe:1",
        "-f",
        "v4l2",
        "-input_format",
        "mjpeg",
        "-video_size",
        size,
        "-framerate",
        "25",
        "-i",
        source,
        "-an",
        "-vf",
        "format=yuyv422",
        "-c:v",
        "rawvideo",
        "-threads",
        "1",
        "-r",
        "25",
        "-f",
        "v4l2",
        target,
    ]


def stream(args, fallback=None):
    """Wait for actual output before announcing readiness. Retry startup only."""
    for attempt in range(3):
        if attempt == 2 and fallback:
            print("Trying 640x480 at 25 fps.", flush=True)
            args = fallback
        proc = subprocess.Popen(args, stdout=subprocess.PIPE)
        ready = False
        deadline = time.monotonic() + 8
        pending = b""
        try:
            while True:
                timeout = None if ready else max(0, deadline - time.monotonic())
                if not select.select([proc.stdout], [], [], timeout)[0]:
                    break
                data = os.read(proc.stdout.fileno(), 4096)
                if not data:
                    break
                if not ready:
                    lines = (pending + data).split(b"\n")
                    pending = lines.pop()
                    if any(re.fullmatch(rb"frame=\s*[1-9]\d*", line) for line in lines):
                        ready = True
                        print(
                            "Select",
                            LABEL,
                            args[-1],
                            "in your app. Ctrl+C stops capture.",
                            flush=True,
                        )
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        if ready:
            raise SystemExit(proc.returncode)
        if attempt < 2:
            print("No frames yet. Retrying capture...", flush=True)
            time.sleep(1)
    raise SystemExit(
        "No frames after three attempts. Close other camera apps or try --size 640x480."
    )


def set_rate(target):
    node = SYS / Path(target).name
    if not re.fullmatch(r"video[0-9]+", node.name) or output() != target:
        raise SystemExit("Loopback identity changed. Retry.")
    rate = node / "format"
    if not rate.exists():
        raise SystemExit("This loopback lacks a writable format control.")
    if read(rate).endswith("@25"):
        return
    if os.access(rate, os.W_OK):
        rate.write_text("@25\n")
    else:
        print("Using sudo to set the dedicated loopback rate to 25 fps.", flush=True)
        subprocess.run(["sudo", "tee", str(rate)], input="@25\n", text=True, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["check", "preview", "start"], nargs="?", default="check"
    )
    parser.add_argument("--device", help="Select a detected camera, e.g. /dev/video2")
    parser.add_argument(
        "--usb-id", help="Explicit USB VID:PID for another model. Requires --device."
    )
    parser.add_argument("--size", choices=["1280x720", "640x480"], default="1280x720")
    parser.add_argument(
        "--fps", type=int, choices=[25, 30], default=25, help="preview only"
    )
    args = parser.parse_args()
    if args.fps != 25 and args.action != "preview":
        parser.error("30 fps is only available for comparison in preview")
    if args.usb_id is not None and (
        not args.device
        or not re.fullmatch(r"[a-fA-F0-9]{4}:[a-fA-F0-9]{4}", args.usb_id)
    ):
        parser.error("--usb-id requires VID:PID and an explicit --device /dev/videoN")
    identity = args.usb_id or "046d:0825"
    nodes = list(cameras(usb_id=identity))
    if not nodes:
        raise SystemExit(
            f"No USB {identity} capture node detected. Connect the camera on the Linux host."
        )
    source = args.device or (nodes[0] if len(nodes) == 1 else None)
    if source not in nodes:
        parser.error("Use --device with one of: " + ", ".join(nodes))
    if args.usb_id:
        device = Path(source)
        if device.is_symlink() or not device.is_char_device():
            parser.error("Expected a V4L2 character device, not a symlink")
        dev = device.stat().st_rdev
        if read(SYS / device.name / "dev") != f"{os.major(dev)}:{os.minor(dev)}":
            parser.error("Device number does not match sysfs")
    for tool in ["v4l2-ctl"] + {
        "start": ["ffmpeg"],
        "preview": ["ffplay"],
        "check": [],
    }[args.action]:
        if not shutil.which(tool):
            raise SystemExit("Missing " + tool + ". See README.md for packages.")
    info = subprocess.check_output(
        ["v4l2-ctl", "-d", source, "--list-formats-ext"],
        text=True,
        env=dict(os.environ, LC_ALL="C"),
    )
    print(
        source,
        "MJPEG",
        args.size,
        "advertised rates:",
        [x for x in (25, 30) if supports(info, args.size, x)],
        flush=True,
    )
    if not supports(info, args.size, args.fps):
        raise SystemExit("Requested MJPEG rate unavailable. Try --size 640x480.")
    if args.action == "check":
        return
    if args.action == "preview":
        os.execvp(
            "ffplay",
            [
                "ffplay",
                "-f",
                "v4l2",
                "-input_format",
                "mjpeg",
                "-framerate",
                str(args.fps),
                "-video_size",
                args.size,
                source,
            ],
        )
    target = output()
    if not target:
        if Path("/sys/module/v4l2loopback").exists():
            raise SystemExit(
                "Loopback already loaded. See README.md to add a dedicated device."
            )
        print(
            "Loading v4l2loopback with sudo for this boot. No persistent settings.",
            flush=True,
        )
        subprocess.run(
            [
                "sudo",
                "modprobe",
                "v4l2loopback",
                "devices=1",
                "exclusive_caps=1",
                "card_label=" + LABEL,
            ],
            check=True,
        )
        for _ in range(30):
            time.sleep(0.1)
            target = output()
            if target and os.access(target, os.W_OK):
                break
    if not target or not os.access(target, os.W_OK):
        raise SystemExit(
            "No writable C270 loopback. Check device access and module signing."
        )
    set_rate(target)

    fallback = (
        relay(source, target, "640x480")
        if args.size == "1280x720" and supports(info, "640x480", 25)
        else None
    )
    stream(relay(source, target, args.size), fallback)


if __name__ == "__main__":
    try:
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
