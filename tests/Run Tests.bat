@echo off
title Tiny Model Classroom tests
cd /d "%~dp0.."
rem Same Python as Open Classroom.bat: the classroom's own, or the shared one a folder up.
set "V="
if exist ".venv\Scripts\python.exe" set "V=.venv\Scripts\python.exe"
if not defined V if exist "..\.venv\Scripts\python.exe" set "V=..\.venv\Scripts\python.exe"
if not defined V (
  echo The classroom isn't set up on this computer yet. Double-click Setup.bat first.
  pause
  exit /b 1
)
"%V%" -u tests\run_all.py
echo.
echo Press any key to open the report...
pause >nul
start "" "%~dp0results\REPORT-latest.md"
