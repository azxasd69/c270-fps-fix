import argparse
from pathlib import Path

from . import transform

parser = argparse.ArgumentParser(
    description="Offline USB configuration analyzer. No hardware access."
)
parser.add_argument(
    "fixture", type=Path, help="Complete configuration as hexadecimal text"
)
parser.add_argument(
    "--out", type=Path, help="Optional new hex file containing the compact copy"
)
args = parser.parse_args()
try:
    raw = bytes.fromhex(args.fixture.read_text(encoding="ascii"))
    result = transform(raw)
    print(
        f"{result.changed}/{result.examined} frames changed, {len(raw)} -> {len(result.data)} bytes"
    )
    if args.out:
        with args.out.open("x", encoding="ascii") as output:
            output.write(result.data.hex() + "\n")
except (ValueError, OSError) as exc:
    parser.error(str(exc))
