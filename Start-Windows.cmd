@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  py -3 start.py
) else (
  python start.py
)
if errorlevel 1 (
  echo Startup failed. See README.md for manual setup and troubleshooting.
  pause
)
