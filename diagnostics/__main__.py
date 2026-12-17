"""Run with python -m diagnostics from the repository root."""

import argparse
import json
from pathlib import Path

from . import list_devices, list_modes, probe, recommend


def main():
    parser = argparse.ArgumentParser(
        description="Probe one webcam locally. No media files are saved."
    )
    parser.add_argument("--device", help="exact camera name or Linux video node")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument(
        "--list", action="store_true", help="list modes without starting a stream"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="probe every candidate mode sequentially (can be slow)",
    )
    parser.add_argument("--seconds", type=int, default=4, choices=range(1, 31))
    parser.add_argument(
        "--profile",
        type=Path,
        help="write a new JSON file containing only measurements",
    )
    args = parser.parse_args()
    if not args.device:
        print(json.dumps(list_devices(args.ffmpeg), indent=2))
        return
    modes = list_modes(args.device, args.ffmpeg)
    if args.list:
        print(json.dumps(modes, indent=2))
        return
    if not args.all:
        modes = [
            m
            for m in modes
            if m["size"] in ("1280x720", "640x480") and m["fps"] in (25, 30)
        ]
    if not modes:
        parser.error(
            "No matching MJPEG or YUY2 modes. Check permissions, --list or --all."
        )
    results = []
    for mode in modes:
        result = probe(args.device, seconds=args.seconds, ffmpeg=args.ffmpeg, **mode)
        print(json.dumps(result), flush=True)
        results.append(result)
    best = recommend(results)
    print(json.dumps({"recommended": best}))
    if args.profile:
        with args.profile.open("x", encoding="utf-8") as file:
            json.dump(
                {"version": 1, "results": results, "recommended": best}, file, indent=2
            )
    if best is None:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except OSError as exc:
        raise SystemExit(str(exc))
