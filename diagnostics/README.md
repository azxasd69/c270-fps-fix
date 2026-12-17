# Local camera diagnostics

Requires Python 3.9+ and recent FFmpeg with DirectShow or V4L2 support. Linux also requires v4l2-ctl. Run from the repository root.

    python -m diagnostics
    python -m diagnostics --device "Logi C270 HD WebCam" --list
    python -m diagnostics --device "Logi C270 HD WebCam" --profile my-camera.json
    python -m diagnostics --device /dev/video0 --all --seconds 3
    python -m unittest diagnostics.test_diagnostics

Use the exact device string printed by the first command. Keep those strings private because alternative names may contain serial numbers. Close other camera applications before opening a stream. The default scan covers 720p and VGA at 25 and 30 fps. The optional full scan visits MJPEG and YUY2 candidate modes in sequence. DirectShow reports ranges, so common intermediate rates are guesses and may be rejected. On Linux the parser uses advertised discrete intervals. Other formats are outside the scanner's scope.

Aim at a normally lit, textured scene and move a hand occasionally. Avoid deliberate stripes or bright white backgrounds. Capture uses no microphone. FFmpeg sends RGB thumbnails to memory. JSON profiles contain measurements and the recommendation, without images or device names. Existing profile files are never overwritten.

Blank, green, striped and repeated frames are heuristics. The stripe check looks for repeated line or column brightness jumps. Fine patterns may disappear in the thumbnail. Decoder errors and incomplete RGB buffers can flag corruption. A repeated frame sequence may reflect a stationary subject. Low rates below 80% of target are flagged. The measured rate uses first and last frame timestamps. Only modes without issues are ranked, weighting effective speed and pixel area. No recommendation is returned if all candidates have warnings or fail. Results do not alter camera configuration outside the tested capture session.
