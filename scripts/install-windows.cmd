@echo off
setlocal
cd /d "%~dp0.."
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 or 3.13 x64 from python.org, including Python Launcher.
  pause
  exit /b 1
)
py -3.12 -m venv .venv 2>nul
if errorlevel 1 py -3.13 -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m unittest discover
if errorlevel 1 goto fail
.venv\Scripts\python.exe app\automask.py
if errorlevel 1 goto fail
.venv\Scripts\python.exe scripts\check_ffmpeg.py
if errorlevel 1 goto fail
echo Installation complete. Run start-windows.cmd.
pause
exit /b 0
:fail
echo Installation failed. Check the errors above.
pause
exit /b 1
