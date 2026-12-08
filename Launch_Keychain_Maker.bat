@echo off
setlocal enabledelayedexpansion
title Pniktrix 3D Keychain Maker Studio
cd /d "%~dp0"

set "PY_CMD="

:: 1. Prefer local venv if present
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=.venv\Scripts\python.exe"
)

:: 2. Try python on PATH (avoid Windows Store stub)
if not defined PY_CMD (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
)

:: 3. Try Windows Python Launcher (py)
if not defined PY_CMD (
    py -3 -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=py -3"
)

if not defined PY_CMD (
    echo.
    echo [ERROR] Python 3 was not found on this PC.
    echo Please install Python 3 from https://www.python.org/downloads/
    echo and check "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

:: Check required packages (opencv-python & numpy)
%PY_CMD% -c "import cv2, numpy, tkinter" >nul 2>&1
if errorlevel 1 (
    echo Installing required libraries ^(opencv-python, numpy^)...
    %PY_CMD% -m pip install --quiet opencv-python numpy
    if errorlevel 1 (
        echo.
        echo [ERROR] Failed to install required Python packages.
        pause
        exit /b 1
    )
)

:: Verify app script loads cleanly before launching GUI
%PY_CMD% -m py_compile keychain_app.py
if errorlevel 1 (
    echo.
    echo [ERROR] keychain_app.py failed to compile.
    pause
    exit /b 1
)

echo Launching Pniktrix 3D Keychain Maker Studio...
for /f "delims=" %%I in ('%PY_CMD% -c "import sys, os; pw=os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'); print(pw if os.path.exists(pw) else sys.executable)"') do set "PY_GUI=%%I"

start "" "%PY_GUI%" "%~dp0keychain_app.py"
if errorlevel 1 (
    %PY_CMD% "%~dp0keychain_app.py"
    if errorlevel 1 (
        echo.
        echo [ERROR] Application exited with an error.
        pause
        exit /b 1
    )
)
exit /b 0
