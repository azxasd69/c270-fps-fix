# Can this C270 deliver native 30 fps?

This Windows DirectShow experiment tests whether common user controls can recover detail from a near-white image. It does not repair hardware or change firmware. Close other camera applications. Use a scene with visible edges and a moving object. Keep lighting, camera position and scene constant.

## Build and run

From this directory with MinGW-w64 GCC and the DirectShow headers installed:

    g++ -std=c++17 -Wall -O2 -static probe.cpp -o probe.exe -lstrmiids -lole32 -loleaut32 -luuid
    .\probe.exe 25
    .\probe.exe 30
    .\probe.exe 30 --experiment
    .\probe.exe 25

The probe selects the single physical 046D:0825 MI_00 video path. It requests MJPEG 1280×720. Add **--vga** for 640×480. A working C270Limit filter intentionally hides 30 fps, so run 30 fps tests on a lab machine where the filter is absent. Never remove a working driver just to collect a report.

Without **--experiment** no control writes are issued. The experiment requests manual exposure −7 and −5, gain 0 and 64, then power-line compensation 50 and 60 Hz. Each property is read and range checked. Controls without manual support or readable mode are skipped. The power-line setting uses the optional KS property index through IAMVideoProcAmp and is not exposed by every driver. Each accepted trial measures frames during one continuous graph session. The probe checks readback and restores the original mode before proceeding. Manual values must match. In automatic mode the device may choose a new value.

Do not unplug the camera or terminate the process during an experiment. Ctrl+C requests an orderly stop after restoration. If you see RESTORE FAILED, stop testing and restore the printed value and mode through the camera controls. A process crash, forced stop or USB disconnect can prevent rollback.

## Interpretation

- **fps** is measured from the first and last sample timestamps. A nominal 30 fps mode that actually delivers 15 or 25 fps is not a recovery.
- **luminance** is average sampled brightness (0–255). **contrast** is the average within-frame standard deviation. **change** is mean absolute difference between consecutive samples.
- Low brightness alone cannot confirm recovery. A flat grey image, moving stripes or noise can create false positives. Confirm any candidate visually and repeat after cold starts.
- The probe discards video after measurement, has no audio input and writes no frames or device serial numbers. It retains only sampled luma in RAM for comparison.

## Why these controls?

[Reported C270 white frames](https://www.reddit.com/r/logitech/comments/sfp03j/logitech_c270_white_screenstatic/) and [reported C270/C310 intermittent faults](https://www.reddit.com/r/LogitechG/comments/jf9h43/logitech_c270c310_white_screen_problem_is_design/) describe symptoms with multiple possible causes. They do not prove a specific component failure. Microsoft documents [logarithmic exposure units](https://learn.microsoft.com/en-us/windows-hardware/drivers/stream/ksproperty-cameracontrol-exposure) and [video processing controls](https://learn.microsoft.com/en-us/windows-hardware/drivers/stream/video-processing-amplifier-properties). A near-white output unchanged across supported exposures at 30 fps while 25 fps works makes ordinary overexposure less plausible. It does not identify a failed sensor, clock, cable or firmware component.

## Bench results

One 046d:0825 revision 0012, unfiltered Windows DirectShow. Each open requested 12 MJPEG frames, converted to 96 × 54 grayscale. We measured spatial standard deviation of the final frame on a 0–255 scale. No media was retained.

| Mode | Opens | Standard deviation |
| --- | ---: | ---: |
| 720p at 30 fps | 10 | 1.0–4.1 |
| 720p or VGA at 25 fps | 90 | 75.1–97.6 |

Every tenth open used 30 fps. This measures contrast, not frame integrity or sustained reliability. A separate three-second scan flagged a corrupt 720p25 frame. A repeat with the filter active delivered 75 frames in three seconds.

With the lens covered, 720p30 mean brightness stayed near 97 while 720p25 fell to 2. VGA YUY2 showed a similar split (96 vs 0). Uncovered, 720p30 reached 232–243 with little detail. 20 and 25 fps retained detail. Manual exposure and gain changes did not restore 30 fps. The fault follows the capture rate across formats before the conferencing app processes the image. Sensor timing or firmware remain hypotheses. No component-level diagnosis or firmware modification was made.
