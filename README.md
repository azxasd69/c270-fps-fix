# C270 Fix

**Logitech C270 shows a white screen or stripes in some apps?** Compare 30 fps with 25 fps before changing drivers. If 25 fps works, choose it directly in your app or feed that mode to a virtual camera.

[Windows x64 download](https://github.com/azxasd69/c270-fps-fix/releases/download/v0.3.0/C270-Fix-Windows-x64-v0.3.0.zip) · [Linux download](https://github.com/azxasd69/c270-fps-fix/releases/download/v0.3.0/C270-Linux-v0.3.0.tar.gz) · [Checksums and release notes](https://github.com/azxasd69/c270-fps-fix/releases/tag/v0.3.0) · [Report a camera](https://github.com/azxasd69/c270-fps-fix/issues/new?template=camera.md)

## Windows 10 and 11 x64

1. Close camera apps. Extract the ZIP and open **C270-Fix.exe** as a regular user. This experimental build is unsigned. Review the [build instructions](desktop/README.md) if you prefer running from source.
2. Select your webcam and click **Run diagnostics**. Move a hand in normal light. Allow the verified FFmpeg download if prompted. Repeat if a mode reports a corrupt frame.
3. Choose a working MJPEG row, usually **1280 × 720 at 25 fps**. **Save profile** remembers it in C270 Fix.
4. Install [OBS Studio](https://obsproject.com/download) with its virtual camera component if needed. Leave OBS closed. Click **Start virtual camera** and allow the verified relay dependency download.
5. Keep C270 Fix open. In your meeting app select **OBS Virtual Camera** and your usual microphone. Click **Stop** when done.

The physical camera stays in the list with all its modes. The desktop app needs no test signing, administrator privileges or boot changes. OBS installation may require an administrator. No audio or photos are saved. The optional JSON report contains measurements.

![C270 Fix recommending 720p at 25 fps on a previously filtered C270](desktop/scan.png)

*Measured on a C270 with the experimental 30 fps filter active. Unfiltered devices can show additional rows.*

## Which option fits?

| Option | Scope | Limits |
| --- | --- | --- |
| [Windows desktop](desktop/README.md) | DirectShow diagnostics for MJPEG and YUY2 | OBS relay accepts MJPEG 720p or VGA at 25, 20 or 15 fps |
| [Windows one-click script](virtual/README.md) | Start.cmd selects a unique C270 at 25 fps | Requires Python, FFmpeg and OBS |
| [Linux](linux/README.md) | V4L2 loopback at 25 fps with VGA fallback | Requires v4l2loopback. Other USB IDs require explicit selection |
| [Experimental driver and rollback](DRIVER.md#recovery) | Separate v0.2.2 package for the specific C270 interface | Test machines only. Normal boot can block the camera with Code 52 |

Only one physical C270 has been validated. Other cameras are candidates for [diagnostics](diagnostics/README.md). A blank frame at every rate may indicate another fault. Check lighting, privacy settings and camera access before filing an issue.

## Evidence and development

In 100 short opens on one device, all 10 samples at 30 fps had very low contrast. All 90 at 25 fps retained contrast. [Read the measurements and limitations](research/README.md#bench-results) and [platform tests](VALIDATION.md).

[Offline UVC experiments](uvc/README.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

Independent community project. No affiliation with Logitech or OBS.
