@echo off
setlocal
cd /d "%~dp0"
title Universal Video Downloader - Local
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -c "import sys; assert sys.maxsize > 2**32" >nul 2>&1
if errorlevel 1 goto other
py -3.12 -m venv .venv
if errorlevel 1 goto error
goto install
:other
python -c "import sys; assert (3,11) <= sys.version_info[:2] <= (3,14) and sys.maxsize > 2**32" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto error
:install
if exist ".venv\ready-v1" goto run
echo Installing dependencies into this folder. Please keep this window open.
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto error
echo ok>".venv\ready-v1"
:run
set "NO_PROXY=localhost,127.0.0.1"
".venv\Scripts\python.exe" local.py
if errorlevel 1 goto error
exit /b 0
:missing
echo Install Python 3.12 for Windows 64-bit from https://www.python.org/downloads/windows/
echo Enable Add Python to PATH during setup. Then double-click Start.cmd again.
pause
exit /b 1
:error
echo Setup or launch failed. Check the error above. Keep the folder extracted and writable.
pause
exit /b 1
