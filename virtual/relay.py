"""Foreground Windows camera relay. Frames remain in memory."""

import argparse
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

WIDTH, HEIGHT = 1280, 720
FRAME_BYTES = WIDTH * HEIGHT * 3
OBS = "OBS Virtual Camera"


class SourceError(RuntimeError):
    pass


def stop_file():
    return Path(os.environ["LOCALAPPDATA"]) / "C270Fix" / "stop.request"


def list_devices(exe):
    result = subprocess.run(
        [exe, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
        stderr=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        timeout=15,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    log = result.stderr.decode("utf-8", "replace")
    names = re.findall(r'"([^"]+)" \(video\)', log)
    if OBS not in names and '"OBS Virtual Camera" (none)' in log:
        names.append(OBS)
    return names


def select(devices, requested):
    if OBS not in devices:
        raise RuntimeError(
            "OBS Virtual Camera missing. Install OBS Studio for Windows with its virtual camera component."
        )
    matches = [
        d
        for d in devices
        if (d == requested if requested else "c270" in d.lower()) and d != OBS
    ]
    if len(matches) != 1:
        raise RuntimeError(
            "Select exactly one physical camera using --device. Run --list to check names."
        )
    return matches[0]


def capture_command(exe, name, size, fps):
    return [
        exe,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "dshow",
        "-video_size",
        size,
        "-framerate",
        str(fps),
        "-vcodec",
        "mjpeg",
        "-i",
        "video=" + name,
        "-an",
        "-vf",
        "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
        "-pix_fmt",
        "rgb24",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "pipe:1",
    ]


def frames(command, stop, timeout=8):
    """Bound latency to the latest frame. Never block shutdown on a stalled camera."""
    latest = queue.Queue(maxsize=1)
    finished = threading.Event()
    child = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    def reader():
        try:
            while not finished.is_set():
                data = child.stdout.read(FRAME_BYTES)
                if len(data) != FRAME_BYTES:
                    break
                try:
                    latest.get_nowait()
                except queue.Empty:
                    pass
                latest.put_nowait(data)
        finally:
            finished.set()

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    try:
        until = time.monotonic() + timeout
        while not stop():
            try:
                yield latest.get(timeout=0.15)
                until = time.monotonic() + timeout
            except queue.Empty:
                if finished.is_set():
                    raise SourceError(
                        "FFmpeg stopped. Check device access, format and other camera apps."
                    )
                if time.monotonic() > until:
                    raise SourceError("No complete frames received in time.")
    finally:
        finished.set()
        if child.poll() is None:
            child.kill()
        child.wait(timeout=5)
        thread.join(timeout=3)
        child.stdout.close()


def relay(args, camera, np, stop, ready=None):
    sizes = [args.size]
    if args.size == "1280x720" and not args.strict:
        sizes.append("640x480")
    blank = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    failures = 0
    while not stop():
        size = sizes[min(failures, len(sizes) - 1)]
        print(f"Opening {args.device} at {size}, {args.fps} fps.", flush=True)
        sent = 0
        source = frames(capture_command(args.ffmpeg, args.device, size, args.fps), stop)
        try:
            for data in source:
                image = np.frombuffer(data, np.uint8).reshape((HEIGHT, WIDTH, 3))
                camera.send(image)
                sent += 1
                if sent == 1:
                    if ready:
                        ready(size)
                    print(
                        f"Frames arriving. Select {OBS} in your app. Press Ctrl+C to stop.",
                        flush=True,
                    )
                camera.sleep_until_next_frame()
        except SourceError as exc:
            camera.send(blank)
            print(exc, file=sys.stderr, flush=True)
            if sent >= args.fps * 10:
                failures = 0
            failures += 1
            if failures >= 3:
                raise RuntimeError(
                    "Capture stopped after three failed starts."
                ) from exc
            for _ in range(20):
                if stop():
                    return
                time.sleep(0.1)
        finally:
            source.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--device", help="Exact DirectShow camera name. Default: unique C270."
    )
    parser.add_argument("--size", default="1280x720", choices=["1280x720", "640x480"])
    parser.add_argument("--fps", type=int, default=25, choices=[25, 20, 15])
    parser.add_argument(
        "--strict", action="store_true", help="Do not fall back from HD to VGA."
    )
    parser.add_argument("--ffmpeg", default="ffmpeg.exe")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Use the linux/ relay on Linux.")
    marker = stop_file()
    marker.parent.mkdir(parents=True, exist_ok=True)
    if args.stop:
        marker.touch()
        return
    args.ffmpeg = shutil.which(args.ffmpeg)
    if not args.ffmpeg:
        parser.error("Install FFmpeg with DirectShow support or supply --ffmpeg PATH.")
    if args.list:
        print("\n".join(list_devices(args.ffmpeg)))
        return
    run(args.device, args.size, args.fps, args.ffmpeg, strict=args.strict)


def run(
    device=None,
    size="1280x720",
    fps=25,
    ffmpeg="ffmpeg.exe",
    stop=None,
    strict=False,
    ready=None,
):
    """Block until Ctrl+C, Stop.cmd, or an optional threading.Event is set."""
    if size not in ("1280x720", "640x480") or fps not in (15, 20, 25):
        raise ValueError("Unsupported mode")
    exe = shutil.which(ffmpeg)
    if not exe:
        raise RuntimeError("FFmpeg not found")
    # Scoop's launcher shim may leave the capture child running on termination.
    path = Path(exe)
    if path.parent.name.lower() == "shims":
        binary = (
            path.parent.parent / "apps" / "ffmpeg" / "current" / "bin" / "ffmpeg.exe"
        )
        if binary.is_file():
            exe = str(binary)
    marker = stop_file()
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.unlink(missing_ok=True)
    args = argparse.Namespace(
        ffmpeg=exe,
        device=select(list_devices(exe), device),
        size=size,
        fps=fps,
        strict=strict,
    )
    import numpy as np
    import pyvirtualcam

    with pyvirtualcam.Camera(
        width=WIDTH, height=HEIGHT, fps=args.fps, backend="obs"
    ) as cam:
        relay(
            args,
            cam,
            np,
            lambda: marker.exists() or (stop is not None and stop.is_set()),
            ready,
        )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError, ImportError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
