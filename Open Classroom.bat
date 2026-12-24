@echo off
title Tiny Model Classroom (close this window to close the classroom)
cd /d "%~dp0"
rem Use the classroom's own Python (made by Setup.bat). On the computer it was built on, a shared one one folder up also works.
set "V="
if exist "%~dp0.venv\Scripts\python.exe" set "V=%~dp0.venv\Scripts\python.exe"
if not defined V if exist "%~dp0..\.venv\Scripts\python.exe" set "V=%~dp0..\.venv\Scripts\python.exe"
if not defined V goto nosetup
if not exist "data\storytime\manifest.json" goto nosetup
"%V%" app\classroom.py
pause
exit /b

:nosetup
echo The classroom isn't set up on this computer yet.
echo Double-click Setup.bat first. It only has to be done once.
pause
