# C270 FPS Fix

[Download v0.2.2](https://github.com/azxasd69/c270-fps-fix/releases/tag/v0.2.2) · [How it works](#how-it-works) · [Recovery](#recovery) · [Contributing](CONTRIBUTING.md)

A Windows 10/11 filter and Linux relay for a specific Logitech C270 failure. If your webcam produces white frames or stripes at **30 fps** but works at **25 fps**, choose the approach for your platform.

| Platform | What changes | Evidence for v0.2.2 |
| --- | --- | --- |
| [Linux](linux/README.md) | Adds a 25 fps virtual camera. The original modes remain visible. | Ubuntu 24.04.5, physical C270 over USB/IP, 720p and VGA capture. Intermittent HD startup, automatic VGA fallback |
| Windows 10 x64, build 19041+ | Removes 30 fps from the matched physical interface | Windows 10 22H2, real C270 via USB/IP. Filter and rollback worked. Live 320×240 below target rate. VGA/HD stalled with and without the filter. |
| Windows 11 x64 | Same physical device filter | Physical C270 on build 26300. Install, capture, rate rejection and removal verified. |

## Linux quick start

Download **C270-Linux-v0.2.2.tar.gz** from [Releases](https://github.com/azxasd69/c270-fps-fix/releases/tag/v0.2.2). Extract it and follow the [Linux setup guide](linux/README.md). With FFmpeg, v4l-utils and v4l2loopback installed, run **python3 c270.py start** and choose **C270 Fix 25fps**. Ctrl+C stops the relay. The Windows certificate is unnecessary on Linux.

## Windows driver

> [!WARNING]
> **Experimental kernel driver for test machines only.** The package is test-signed, not Microsoft production-signed. Standard Windows installations cannot load it. Setup checks the current boot mode and leaves boot settings, Secure Boot and BitLocker untouched. Kernel bugs can crash Windows. Keep a recovery path available.

## Is this your issue?

| Check | Expected result |
| --- | --- |
| Video interface hardware ID | `USB\VID_046D&PID_0825&REV_0012&MI_00` |
| OS | Windows 10 or 11 x64, build 19041 or later |
| Same scene, same resolution | White or striped at 30 fps, clear at 25 fps |
| App behavior | Accepts a negotiated rate below 30 fps |

Check Device Manager → Cameras → Properties → Details → Hardware Ids. If your app lets you select 25 fps directly, try that first. An app that insists on 30 fps may fail to open the camera with this filter.

## Quick start on a test machine

1. Download **C270-Windows-x64-v0.2.2.zip** from [Releases](https://github.com/azxasd69/c270-fps-fix/releases). Compare `Get-FileHash .\C270-Windows-x64-v0.2.2.zip` with the release SHA-256. Extract the entire ZIP. GitHub's automatic source archives do not include binaries.
2. Close camera apps. Run **Check.cmd** for a read-only check. If Windows policy blocks scripts or test signing is inactive, stop. See [Microsoft's test-signing documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/the-testsigning-boot-configuration-option).
3. Run **Install.cmd**, approve the administrator prompt and type **INSTALL**. This trusts the included public test certificate in Local Machine Root and Trusted Publishers, verifies both signatures and installs the extension via PnPUtil. Keep the extracted folder for removal.
4. Reopen your app. Verify live motion and check the available rates. A running service alone does not establish that the descriptor matched.

## Optional Windows diagnostics

Run **Diagnose.cmd** as a normal user with FFmpeg on PATH. It reads six seconds of MJPEG at 720p25, prints aggregate measurements and saves no media. It opens the microphone only if you explicitly request audio. A busy DirectShow graph gets one retry after five seconds. Close other camera previews when prompted. This cannot make an exclusive capture source shareable.

    .\Diagnose.ps1 -Size 640x480 -Seconds 10
    .\Diagnose.ps1 -Size 320x240 -Audio -Microphone "Microphone (USB Audio Device)"
    .\Diagnose.ps1 -Video "USB Video Device" -Fps 30

The last command checks a suspect rate before installation. Rejection is expected with the filter. The generic Windows device name is selected automatically only for a unique matching camera. For multiple devices pass the exact DirectShow name. Use a recent FFmpeg build with DirectShow, signalstats and metadata support. The driver itself does not depend on FFmpeg.

**Measured** uses first and last frame timestamps, excluding startup. **White** counts frames with average luma above 240. A bright scene can trigger a false positive. A low rate below 80% of the requested value is flagged. **Modes30** counts reported DirectShow rows including duplicates. A timeout does not identify a hardware fault.

## Recovery

Avoid the v0.1.0 and v0.2.0 setup scripts. A localized administrator group name can trigger repeated elevation. For an existing installation use the corrected Setup.ps1 from v0.2.2 in the original extracted folder, retaining the original four file hashes and certificate thumbprint if removing v0.1.0. Do not mix driver packages.

Run **Remove.cmd** and approve elevation **before leaving a test boot**. It locates the published INF by matching the installed driver binary hash, removes that package and deletes only this release's test certificate. Reboot if requested. No firmware changes are made.

If the camera prevents startup, unplug it, restart Windows and run Remove with the camera disconnected. If removal fails, use [PnPUtil](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/pnputil-command-syntax) to identify the published name corresponding to C270Limit.inf. Remove only that extension. Never remove Logitech's base packages. Verify the certificate thumbprint in setup/Setup.ps1 before manual cleanup.

## Windows hardware validation

One physical C270 on Windows 11 Pro build 26300. The v0.2.2 installer uses the same test-signed SYS, INF and CAT as v0.2.0. Installation was exercised with an automated confirmation in an elevated process. Removal was launched from a standard process. After removal both test certificate entries were absent and DirectShow advertised 30 fps again. Direct USB on bare-metal Windows 10 remains untested. See the [lab report](VALIDATION.md).

| DirectShow test | Before | With filter |
| --- | --- | --- |
| Default 640×480 YUY2 | 30 fps, white | 25 fps, live |
| 1280×720 MJPEG | 30 fps, white | 25 fps, live |
| Explicit 30 fps request | Opens with bad frames | Rejected |
| Microphone | Detected | Detected, audio quality untested |

The original user confirmed working video. Other revisions, sleep/resume and application-specific capture paths remain unverified. These results do not establish the underlying hardware fault.

## Field reports and limits

A [Fedora 40 report](https://discussion.fedoraproject.org/t/logitech-c270-webcam-shows-white-screen-on-google-meet-misidentified-but-works-fine-on-zoom/133056) describes white frames in Meet and normal video in Zoom. [C270 owners](https://www.reddit.com/r/logitech/comments/sfp03j/logitech_c270_white_screenstatic/) also report white frames and static. Neither establishes that frame rate is the cause on other devices. Compare 25 and 30 fps before installing anything.

The Windows package uses [KMDF 1.27](https://learn.microsoft.com/en-us/windows-hardware/drivers/wdf/kmdf-version-history) and [AddFilter](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/inf-addfilter-directive). The build floor is a compatibility target, not a recommendation to use unsupported Windows editions. Windows 7/8, x86 and ARM64 are outside this release.

## How it works

The KMDF lower filter attaches to the video interface only. On a successful full USB configuration descriptor read, it compares the complete VideoStreaming block against a measured 1,846-byte fixture. Unrecognized or partial data passes through unchanged.

The generated replacement removes the 333333 interval from 28 of 38 frame records, sets their default interval to 400000 (100 ns units), and adjusts the maximum bit rate. The shortened block is followed by a 112-byte opaque descriptor of type 0xFF to preserve the overall length. This padding is experimental. The audio descriptors are byte-identical. The camera firmware is untouched.

See [build and test instructions](CONTRIBUTING.md) and [security policy](SECURITY.md). MIT licensed. Independent community project, unaffiliated with Logitech or Microsoft.



