# Linux · C270 Fix 25fps

Capture MJPEG at 25 fps from a Logitech 046d:0825 camera and expose a separate V4L2 camera to browsers and meeting apps. The original camera stays in menus.

## Before you start

Use a native Linux host with Python 3.8+, FFmpeg, v4l-utils, a working v4l2loopback module and permission to open video devices. Debian and Ubuntu users can install the tools with `sudo apt install python3 ffmpeg v4l-utils`. Check the module with `modinfo v4l2loopback`. If missing, install matching kernel headers and the distribution's v4l2loopback-dkms package. Follow the distribution's module signing process on Secure Boot machines.

## Run

Extract the archive. Close apps using the camera and run these commands from its directory as your desktop user. Press Q after each preview.

    python3 c270.py check
    python3 c270.py preview --fps 30
    python3 c270.py preview --fps 25

If only the 25 fps preview works, run:

    python3 c270.py start

Select **C270 Fix 25fps** in your app. Choose the original microphone separately. Keep the terminal open. Ctrl+C stops video. The tool uses sudo to load the loopback module when absent and set the dedicated virtual device's rate when necessary. No service or boot changes.

- Default 1280×720. Append `--size 640x480` for VGA or `--device /dev/video2` to choose among detected cameras.
- If another app loaded v4l2loopback, keep it running. With a recent v4l2loopback-ctl, add a dedicated device using `sudo v4l2loopback-ctl add -n "C270 Fix 25fps" -x 1`. Then retry.
- Start the relay before opening your browser. Check sandbox and portal permissions.
- Verify with `v4l2-ctl -d /dev/videoN --get-parm` using the output node printed at startup. An app can still request other rates from the virtual device.

## Removal

Stop the relay, close readers and delete the extracted folder. The temporary node disappears on reboot. Avoid unloading a module shared with other apps.

The relay waits for FFmpeg output before announcing readiness. After two failed HD starts it tries VGA at 25 fps when advertised. Each startup attempt allows eight seconds. Ctrl+C stops the foreground process.

## Evidence

A physical C270 connected via USB/IP to Ubuntu 24.04.5 reproduced white frames at 30 fps. In successful v0.2.0 runs a second reader received 300 frames at each resolution with no white frames. Some HD starts stalled and FFmpeg reported MJPEG metadata warnings and repeated frames. The revised launcher recovered from two failed HD starts at VGA. The reader received 150 frames at 640×480 with no white frames. A negotiated rate of 25 fps does not guarantee 25 unique frames per second. Direct USB on a native Linux desktop remains untested.

Ubuntu 24.04.5, kernel 6.8, FFmpeg 6.1.1. A synthetic MJPEG source replaced physical USB discovery. The real relay and a second FFmpeg reader exchanged 50 distinct frames at each of 1280×720 and 640×480. Both reported 25 fps after setting the virtual device rate. 

[Upstream v4l2loopback](https://github.com/v4l2loopback/v4l2loopback) · [FFmpeg devices](https://ffmpeg.org/ffmpeg-devices.html)


## Explicit testing with another USB webcam

The default remains 046d:0825. For a different USB camera, identify its video node and vendor/product ID with v4l2-ctl --list-devices and lsusb. Both arguments are required. Replace the example values below with your own.

    python3 c270.py check --device /dev/video2 --usb-id 1234:5678
    python3 c270.py preview --device /dev/video2 --usb-id 1234:5678
    python3 c270.py start --device /dev/video2 --usb-id 1234:5678

The check validates the primary node, physical USB parent and character device number before querying MJPEG format support. It does not open a preview. Use preview before starting the relay. The selected camera must offer the requested discrete resolution and 25 fps. This is experimental and does not imply hardware validation. Stop before replacing a camera.
