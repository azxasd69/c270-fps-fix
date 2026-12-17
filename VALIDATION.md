# Hardware validation

One physical 046d:0825 revision 0012. Test results are scoped to this specimen and transport. No captured images or audio are included.

## Windows 10 22H2 x64

Clean Enterprise Evaluation build 19045.2006 on Hyper-V, 4 vCPUs, 6 GiB fixed memory. The physical USB composite device was exported via usbipd-win 5.3.0 and imported with usbip-win2 0.9.8.1. Windows loaded usbvideo and usbaudio. This is different from Remote Desktop camera redirection.

| Test | Result |
| --- | --- |
| Before installation, 720p30 MJPEG | 121 of 121 frames near-white |
| Install v0.2.1 test package | KMDF service running, camera status OK, 30 fps rows fell from 56 to zero |
| Explicit 30 fps | Rejected |
| 320×240 MJPEG at requested 25 fps with microphone | 37 frames, 36 changes, 14.797 measured fps, audio samples present |
| 640×480 and 1280×720 MJPEG at 25 fps | Stalls both before and after filter installation |
| Remove | Test certificate removed from both stores, 56 rate rows restored, 91 of 91 frames near-white at 720p30 |
| Reinstall | 62 frames at 320×240, 61 changes, zero near-white frames, 14.893 measured fps |

USB/IP low-latency mode, disabling receive segment coalescing temporarily, fixed VM memory and YUY2 did not establish reliable VGA or HD. The transport is a possible confounder. These results do not prove a limitation on native Windows 10. A [related USB/IP report](https://github.com/dorssel/usbipd-win/issues/1006) discusses stalls at higher resolutions.

## Windows 11 x64, native USB

Build 26300. Hardware tests covered installation and removal of the signed driver shared by v0.2.0 through v0.2.2. The original local filter was restored. With microphone enabled, a 30-second test received 721 video frames without near-white output. A separate timestamp check measured 24.997 fps after 1.21 seconds of startup latency. Audio presence was checked, not subjective sound quality.

A second DirectShow graph failed when another process exclusively held the camera. The diagnostic detected the busy error, waited five seconds and received 101 frames after the first process exited. It never kills the competing process.

## Limits of the evidence

[OBS users](https://obsproject.com/forum/threads/one-of-the-logitech-webcam-c270-hd-cameras-in-obs-studio-sometimes-freezes.150917/) reported freezes with two identical cameras. This lab has only one. [A Debian report](https://mail-archive.com/debian-kernel@lists.debian.org/msg151668.html) concerns idle PipeWire probing on Linux 6.12. This is not established by the Ubuntu USB/IP tests. No global power, microphone, or USB registry changes are shipped for these reports.

## Desktop v0.3.0

- Windows 11, physical C270 on normal boot after driver rollback. A separate FFmpeg process read 55 OBS Virtual Camera frames at 1280 × 720, nominal 25 fps. Start.cmd and Stop.cmd also exercised.
- Windows 10 22H2 lab VM, test signing off. Packaged EXE produced synthetic frames through OBS. Independent DirectShow consumer read 25 changing frames. This does not establish physical 720p performance on Windows 10.
- Returning from a one-time test boot with the legacy filter installed caused Code 52. Package removal restored normal camera status. Remove the filter before returning to ordinary boot.
- Short tests only. No endurance claim. Linux hardware evidence in this document refers to prior versions unless explicitly indicated.
