@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
.venv\Scripts\python.exe automask.py
if errorlevel 1 goto fail
.venv\Scripts\python.exe check_ffmpeg.py
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m PyInstaller --collect-all onnxruntime --add-data "models;models" --collect-all imageio_ffmpeg --copy-metadata imageio-ffmpeg --noconfirm --clean --windowed --name Tendies-Studio --icon icon.ico --version-file version_info.txt --add-data "template.tendies;." --add-data "icon.png;." --add-data "QUICKSTART_EN.md;." --add-data "QUICKSTART_RU.md;." --add-data "THIRD_PARTY_NOTICES.md;." studio.py
if errorlevel 1 goto fail
dir /s /b "dist\Tendies-Studio\_internal\imageio_ffmpeg\binaries\ffmpeg*.exe" >nul 2>nul
if errorlevel 1 goto fail
.venv\Scripts\python.exe collect_notices.py
if errorlevel 1 goto fail
 echo Built in dist\Tendies-Studio. Keep the entire folder.
pause
exit /b 0
:fail
pause
exit /b 1
