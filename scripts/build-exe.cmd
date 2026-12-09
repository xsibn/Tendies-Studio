@echo off
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
.venv\Scripts\python.exe app\automask.py
if errorlevel 1 goto fail
.venv\Scripts\python.exe scripts\check_ffmpeg.py
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean scripts\Tendies-Studio.spec
if errorlevel 1 goto fail
dir /s /b "dist\Tendies-Studio\_internal\imageio_ffmpeg\binaries\ffmpeg*.exe" >nul 2>nul
if errorlevel 1 goto fail
.venv\Scripts\python.exe scripts\collect_notices.py
if errorlevel 1 goto fail
 echo Built in dist\Tendies-Studio. Keep the entire folder.
pause
exit /b 0
:fail
pause
exit /b 1
