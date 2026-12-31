@echo off
setlocal
cd /d "%~dp0"
title TMC Studio - Ctrl+C to stop
if exist "runtime\python.exe" (
  "runtime\python.exe" -B -X utf8 -m tmc_processor.studio --browser
) else (
  if not exist ".venv\Scripts\python.exe" (
    echo Use the Windows offline package or see docs\STUDIO.md for setup.
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -B -X utf8 -m tmc_processor.studio --browser
)
if errorlevel 1 pause
