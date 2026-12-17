# Experimental offline UVC transformer

Run from the repository root. No hardware access, driver installation or firmware writes are involved.

    python -m uvc driver/config.hex
    python -m uvc driver/config.hex --out compact.hex
    python -m unittest uvc.test_uvc

The input must be a complete USB configuration descriptor in hexadecimal. The optional output is created exclusively. The transformer recognizes VideoStreaming input interfaces with alternate setting zero and conventional uncompressed or MJPEG frame descriptors. It removes exactly 333333 (30 fps) only when 400000 (25 fps) exists in the same discrete table. Continuous ranges and 29.97 fps remain untouched. Existing defaults other than 30 fps are preserved. Faster modes remain, so this is not a global 25 fps cap.

For the recorded C270 configuration 28 of 38 frames change. The 2466-byte input becomes 2354 bytes. The compact stream matches the checked-in driver's replacement before its padding, and the audio bytes remain unchanged. The experiment updates stream and configuration lengths instead of inserting padding. It cannot replace a live USB response or expand the driver's supported device IDs.

Tests include truncations, malformed counts and rates, alternative layouts, absence of 25 fps, faster frame rates and idempotence. Validation covers the fields involved in rewriting, not every USB or UVC constraint. Maximum bitrate adjustment for a removed fastest interval is an estimate. Do not treat successful parsing as evidence that an untested device can stream.
