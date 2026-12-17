# C270 FPS Fix

[Download the test package](https://github.com/azxasd69/c270-fps-fix/releases/tag/v0.1.0) · [How it works](#how-it-works) · [Recovery](#recovery) · [Contributing](CONTRIBUTING.md)

A small Windows 11 driver filter for a specific Logitech C270 failure. If your webcam produces white frames or stripes at **30 fps** but works at **25 fps**, this filter removes the 30 fps option from the affected formats. Apps still see the physical camera. No background app or virtual camera is required.

> [!WARNING]
> **Experimental kernel driver for test machines only.** The package is test-signed, not Microsoft production-signed. Standard Windows installations cannot load it. Setup checks the current boot mode and leaves boot settings, Secure Boot and BitLocker untouched. Kernel bugs can crash Windows. Keep a recovery path available.

## Is this your issue?

| Check | Expected result |
| --- | --- |
| Video interface hardware ID | `USB\VID_046D&PID_0825&REV_0012&MI_00` |
| OS | Windows 11 x64, build 22621 or later |
| Same scene, same resolution | White or striped at 30 fps, clear at 25 fps |
| App behavior | Accepts a negotiated rate below 30 fps |

Check Device Manager → Cameras → Properties → Details → Hardware Ids. If your app lets you select 25 fps directly, try that first. An app that insists on 30 fps may fail to open the camera with this filter.

## Quick start on a test machine

1. Download **C270-v0.1.0.zip** from [Releases](https://github.com/azxasd69/c270-fps-fix/releases). Compare `Get-FileHash .\C270-v0.1.0.zip` with the release SHA-256. Extract the entire ZIP. GitHub's automatic source archives do not include binaries.
2. Close camera apps. Run **Check.cmd** for a read-only check. If Windows policy blocks scripts or test signing is inactive, stop. See [Microsoft's test-signing documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/the-testsigning-boot-configuration-option).
3. Run **Install.cmd**, approve the administrator prompt and type **INSTALL**. This trusts the included public test certificate in Local Machine Root and Trusted Publishers, verifies both signatures and installs the extension via PnPUtil. Keep the extracted folder for removal.
4. Reopen your app. Verify live motion and check the available rates. A running service alone does not establish that the descriptor matched.

## Recovery

Run **Remove.cmd** and approve elevation **before leaving a test boot**. It locates the published INF by matching the installed driver binary hash, removes that package and deletes only this release's test certificate. Reboot if requested. No firmware changes are made.

If the camera prevents startup, unplug it, restart Windows and run Remove with the camera disconnected. If removal fails, use [PnPUtil](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/pnputil-command-syntax) to identify the published name corresponding to C270Limit.inf. Remove only that extension. Never remove Logitech's base packages. Verify the certificate thumbprint in setup/Setup.ps1 before manual cleanup.

## Validation

One C270 on Windows 11 Pro build 26300 was tested with a locally signed build of this driver. The public package uses a separate certificate. Its installer has passed a read-only preflight. A clean-machine install and recovery test are still needed.

| DirectShow test | Before | With filter |
| --- | --- | --- |
| Default 640×480 YUY2 | 30 fps, white | 25 fps, live |
| 1280×720 MJPEG | 30 fps, white | 25 fps, live |
| Explicit 30 fps request | Opens with bad frames | Rejected |
| Microphone | Detected | Detected, audio quality untested |

The original user confirmed working video. Other revisions, sleep/resume and application-specific capture paths remain unverified. These results do not establish the underlying hardware fault.

## How it works

The KMDF lower filter attaches to the video interface only. On a successful full USB configuration descriptor read, it compares the complete VideoStreaming block against a measured 1,846-byte fixture. Unrecognized or partial data passes through unchanged.

The generated replacement removes the 333333 interval from 28 of 38 frame records, sets their default interval to 400000 (100 ns units), and adjusts the maximum bit rate. The shortened block is followed by a 112-byte opaque descriptor of type 0xFF to preserve the overall length. This padding is experimental. The audio descriptors are byte-identical. The camera firmware is untouched.

See [build and test instructions](CONTRIBUTING.md) and [security policy](SECURITY.md). MIT licensed. Independent community project, unaffiliated with Logitech or Microsoft.
