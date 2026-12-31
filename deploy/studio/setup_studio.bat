@echo off
setlocal
cd /d "%~dp0"
title TMC Studio Setup
powershell.exe -NoProfile -File "%~dp0install.ps1"
if errorlevel 1 (
    echo Setup could not finish. You can also open start_tmc_studio.bat from this folder.
    pause
    exit /b 1
)
echo Open TMC Studio from the desktop shortcut.
pause
