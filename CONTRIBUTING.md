# Contributing

Run commands in driver/ from a Windows x64 command prompt with Python 3 and MinGW-w64 GCC on PATH.

    python gen.py
    gcc -shared -O2 test.c -o check.dll
    python test.py check.dll

The fixture is a USB configuration descriptor in hexadecimal. Tests cover interval lists, defaults, unchanged audio, repeated application, 2,466 truncated inputs and 1,846 individual mutations. They run in user space without a webcam. Do not use Python optimization flags because checks use assertions.

## Build the driver

Install Visual Studio 2022 Build Tools (MSVC x64) and Windows SDK 10.0.26100.0. Extract [Microsoft.Windows.WDK.x64 10.0.26100.6584](https://www.nuget.org/packages/Microsoft.Windows.WDK.x64/10.0.26100.6584) and pass its c directory to build.cmd.

    build.cmd D:\wdk\c

The script assumes the default Build Tools location. Output is an unsigned C270Limit.sys. Run InfVerif /w on the INF. Release order is embedded signing, Inf2Cat /os:10_VB_X64,10_CO_X64,10_NI_X64, catalog signing, then updating all setup pins. A rebuilt binary cannot reuse an existing catalog or the published installer hashes. Never commit signing keys.

## Reporting results

Include Windows build, hardware ID without instance serial, format, resolution, requested rate, observed rate and removal outcome. Do not upload personal video, serial numbers or unredacted logs. For new revisions provide a sanitized fixture and regression tests in a separate pull request. Keep matching narrow.

Before a release, test on a recoverable lab machine. Check both capture APIs, duplicate install, unplug/replug, microphone, suspend/resume and removal with the device disconnected.

On Linux run python3 -m unittest discover -s linux -v from the repository root. Tests use synthetic sysfs entries and mocked capture tools.

## Windows submission candidate

Run **./driver/package.ps1 -Wdk D:\wdk\c** from PowerShell after extracting the pinned WDK. The public **Unsigned Windows driver** workflow regenerates the descriptor table, checks it for drift, executes regression tests and builds with MSVC. It runs InfVerif /w and /h and Inf2Cat, packages SYS, INF, CAT and PDB in a driver subdirectory, then checks every extracted file against the original. The unsigned CAB is attached to the workflow run under its commit SHA. Review local symbol files for source paths before sharing.

This CAB is for engineering review. It cannot be installed as a production driver. It contains no publisher signature and no HLK results. The [Microsoft hardware program](https://learn.microsoft.com/en-us/windows-hardware/drivers/dashboard/register-for-the-hardware-program) requires organizational verification. [Signing options](https://learn.microsoft.com/en-us/windows-hardware/drivers/dashboard/driver-signing-offerings) distinguish HLK certification from test attestation. Test-signed releases and unsigned CI artifacts must remain clearly separated. Do not distribute any future production package with the test certificate installer.
