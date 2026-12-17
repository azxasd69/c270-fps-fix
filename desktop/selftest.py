"""Synthetic producer and independent DirectShow consumer. No hardware input."""
import subprocess
import threading
import time
from desktop import runtime


def check():
    runtime.load_runtime()
    import numpy as np
    import pyvirtualcam

    with pyvirtualcam.Camera(width=1280, height=720, fps=25, backend="obs") as cam:
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        done = threading.Event()

        def feed():
            while not done.is_set():
                frame.fill(int(time.monotonic() * 200) % 256)
                cam.send(frame)
                cam.sleep_until_next_frame()

        thread = threading.Thread(target=feed)
        thread.start()
        try:
            time.sleep(0.5)
            data = subprocess.check_output(
                [runtime.ffmpeg(), "-v", "error", "-f", "dshow", "-i",
                 "video=OBS Virtual Camera", "-frames:v", "25", "-vf",
                 "scale=1:1", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                creationflags=subprocess.CREATE_NO_WINDOW, timeout=12)
            if len(data) != 25 or len(set(data)) < 5:
                raise RuntimeError("Missing or static virtual frames")
        finally:
            done.set()
            thread.join()
