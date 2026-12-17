# C270 Fix desktop

Extract the ZIP, close other camera apps and launch C270-Fix.exe. Run diagnostics, select a working MJPEG 25 fps row and click Start virtual camera. Use OBS Virtual Camera in your call. Install OBS Studio from https://obsproject.com/download first. Leave OBS closed. Choose your microphone separately.

The Windows x64 GUI uses FFmpeg from PATH or offers to fetch it from the imageio-ffmpeg wheel. The OBS relay loads pyvirtualcam separately. Downloads are checked against SHA-256 values in desktop/wheels.txt. Internet access is needed for missing components. OBS, FFmpeg and pyvirtualcam are independent projects with their own licenses. The archive includes Python and NumPy notices. The EXE is unsigned.

Stop closes capture. Reset clears the selected profile. To uninstall, close the app and delete its folder. Remove %LOCALAPPDATA%\C270Fix to erase all profiles, downloaded components and the optional script environment. OBS is managed separately.

## Build from the repository root

Use Windows x64 with Python 3.12 and Tk. Run in a fresh virtual environment.

    python -m pip install pyinstaller==6.22.3 numpy==2.5.5
    python -m PyInstaller --onefile --windowed --name C270-Fix --add-data "desktop/wheels.txt;desktop" --hidden-import numpy --hidden-import platform --hidden-import ctypes --exclude-module pyvirtualcam camera_lab.py

Run python camera_lab.py for source mode. For an offline synthetic test after dependencies are installed, run C270-Fix.exe --self-test with OBS closed. The result is in %LOCALAPPDATA%\C270Fix\self-test.txt. This temporarily sends a gray signal to OBS Virtual Camera. Close meeting apps first.
