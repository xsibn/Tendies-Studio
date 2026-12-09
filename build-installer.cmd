@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 call install-windows.cmd
 if errorlevel 1 exit /b 1
)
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
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
 echo Install Inno Setup 6 from https://jrsoftware.org/isinfo.php then run this again.
 goto fail
)
"%ISCC%" setup.iss
if errorlevel 1 goto fail
echo Installer: installer\Tendies-Studio-Setup.exe
pause
exit /b 0
:fail
echo Build failed.
pause
exit /b 1
