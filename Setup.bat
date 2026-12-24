@echo off
title Tiny Model Classroom setup
cd /d "%~dp0"
echo Tiny Model Classroom setup
echo ==========================
echo This sets up the classroom on this computer. It only has to be done once.
echo It makes a Python environment just for the classroom (a folder called .venv),
echo installs what the classroom needs, then downloads and builds its datasets.
echo Plan on 10 to 20 minutes and about 5 GB of space. Most of that is PyTorch.
echo.

if exist ".venv\Scripts\python.exe" goto havevenv

rem Find Python: 3.12 first (what the classroom was tested with), then any Python on this computer.
set "PY="
py -3.12 -c "" >nul 2>nul && set "PY=py -3.12"
if defined PY goto makevenv
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=python"
if defined PY goto makevenv
echo Python isn't installed, or it's too old. The classroom needs Python 3.10 or newer; 3.12 is best.
echo Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH" while installing.
echo Then double-click Setup.bat again.
pause
exit /b 1

:makevenv
echo Step 1 of 3: making the classroom's Python environment...
%PY% -m venv .venv
if errorlevel 1 goto failed

:havevenv
set "V=.venv\Scripts\python.exe"
echo.
echo Step 2 of 3: installing what the classroom needs. PyTorch is big, so this is the slow part...
"%V%" -m pip install --upgrade pip >nul
where nvidia-smi >nul 2>nul
if errorlevel 1 goto cpuonly
echo Found an NVIDIA graphics card, so installing the version of PyTorch that can use it.
"%V%" -m pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto failed
goto rest
:cpuonly
echo No NVIDIA graphics card found, so the classroom will train on the processor. That works; it's just slower.
:rest
"%V%" -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo.
echo Step 3 of 3: downloading and building the datasets, then checking them...
"%V%" setup\setup.py
if errorlevel 1 goto failed
echo.
echo Setup is finished. Double-click Open Classroom.bat to start.
pause
exit /b 0

:failed
echo.
echo Setup stopped because something went wrong. The messages above say what.
echo It's safe to fix the problem and double-click Setup.bat again: it picks up where it left off.
pause
exit /b 1
