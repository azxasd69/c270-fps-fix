"""Optional per-user runtime. No elevated operations or registry edits."""

import hashlib
import io
import os
from pathlib import Path
import shutil
import sys
import urllib.request
import zipfile

HOME = (
    Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "C270Fix"
)
SITE = HOME / "runtime-312-v1"
PACKAGES = {
    name: (url, digest)
    for name, url, digest in (
        line.split()
        for line in Path(__file__).with_name("wheels.txt").read_text().splitlines()
        if line.strip()
    )
}


def ffmpeg():
    exe = SITE / "ffmpeg.exe"
    if exe.is_file():
        return str(exe)
    binary = shutil.which("ffmpeg")
    if binary and Path(binary).parent.name.lower() == "shims":
        direct = (
            Path(binary).parents[1]
            / "apps"
            / "ffmpeg"
            / "current"
            / "bin"
            / "ffmpeg.exe"
        )
        if direct.is_file():
            return str(direct)
    return binary


def install(name):
    url, digest = PACKAGES[name]
    if not url.startswith("https://files.pythonhosted.org/"):
        raise ValueError("Unexpected package host")
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(95000000)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Package hash mismatch: " + name)
    SITE.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if name == "imageio-ffmpeg":
            binary = next(p for p in z.namelist() if p.endswith(".exe"))
            tmp = SITE / "ffmpeg.part"
            tmp.write_bytes(z.read(binary))
            tmp.replace(SITE / "ffmpeg.exe")
        else:
            if sys.version_info[:2] != (3, 12) or sys.platform != "win32":
                raise RuntimeError(
                    "Use the x64 Windows build or install the relay dependencies with pip."
                )
            z.extractall(SITE)
            (SITE / (name + ".ready")).write_text(digest)


def load_runtime():
    if SITE.exists() and str(SITE) not in sys.path:
        sys.path.append(str(SITE))
