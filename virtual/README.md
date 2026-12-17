# Windows relay using OBS Virtual Camera

Use this option on Windows 10 or 11 x64 when your physical webcam produces usable MJPEG at 25 fps. The relay uses the existing OBS virtual camera. It installs no kernel driver and needs no test signing, firmware changes, certificate import or boot changes. The physical webcam remains visible to applications.

## First use

1. Install [OBS Studio](https://obsproject.com/download) with its Windows virtual camera component. Close OBS and any apps using the physical camera. Only one program can feed the OBS virtual camera at a time.
2. Install 64-bit [Python](https://www.python.org/downloads/windows/) 3.11 through 3.14 and [FFmpeg](https://ffmpeg.org/download.html) with DirectShow. Ensure the python and ffmpeg commands work in a new terminal. Prefer a direct FFmpeg executable path over a process-launcher shim.
3. Double-click **Start.cmd** as your regular user. On first run it creates a private environment under %LOCALAPPDATA%\C270Fix\relay-v1 and downloads pinned binary wheels from PyPI. It selects a unique camera with C270 in its name.
4. When frames arrive, choose **OBS Virtual Camera** in your meeting app. Select the microphone separately. Keep the console open. Close camera access with **Stop.cmd** or Ctrl+C.

The virtual device is local. Any application allowed to access it can see the live video. No audio is captured and no video files are written. A successful frame read does not prove that the image is usable. Check your preview before joining a call.

## Other devices and capture modes

    Start.cmd --list
    Start.cmd --device "USB Video Device" --size 640x480 --fps 25
    Start.cmd --device "HD C270" --fps 20 --strict
    Start.cmd --ffmpeg "C:\Tools\ffmpeg\bin\ffmpeg.exe"

Use an exact unique name from the list. Select the intended physical camera only. An explicit selection may work with other models supporting the chosen MJPEG mode. Duplicate friendly names are ambiguous. This path does not modify USB descriptors or hide 30 fps on the real device.

Output stays 1280x720. The relay preserves aspect ratio with black side bars for VGA input. Choose 25, 20 or 15 fps. FFmpeg requests that rate from the camera. Actual unique frame rates may be lower. A stalled stream times out after eight seconds without a complete frame. The relay sends a blank frame, then retries twice with two-second pauses. HD switches to 640?480 on retry unless --strict is set. It never force-closes the competing application. Recovery assumes the same device name. Stop the relay before swapping webcams.

## Removal and development

Stop the relay and remove its extracted folder and private relay-v1 environment. OBS, FFmpeg and your global Python remain installed. OBS can be removed separately from Windows Settings if it was installed solely for this purpose.

The MIT project ships source scripts. [pyvirtualcam](https://github.com/letmaik/pyvirtualcam) is a separate GPLv2 dependency installed locally. OBS Studio, NumPy and FFmpeg retain their respective licenses. Do not redistribute a combined binary without license review.

Run **python -m unittest discover -s virtual -v** from the repository root. Tests use synthetic inputs, no webcam and no registration of a virtual device. For integration testing, verify opening OBS Virtual Camera from a second application and check that Stop.cmd releases the physical camera.
