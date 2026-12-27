@echo off
chcp 65001 >nul
title Novin Academy
cd /d "%~dp0"

echo ========================================
echo    Novin Academy - Starting...
echo ========================================
echo.

REM Prefer local virtual environment if it exists
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PY=python"
    ) else (
        where py >nul 2>nul
        if %errorlevel%==0 (
            set "PY=py"
        ) else (
            echo [ERROR] Python is not installed or not in PATH.
            echo Please install Python 3.10+ from https://www.python.org/downloads/
            echo Make sure to check "Add Python to PATH" during installation.
            echo.
            pause
            exit /b 1
        )
    )
)

REM Check required packages and install automatically if missing
"%PY%" -c "import onnxruntime, numpy" >nul 2>nul
if %errorlevel% neq 0 (
    echo First-time setup: installing required packages...
    "%PY%" -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] Failed to install packages. Check your internet connection.
        pause
        exit /b 1
    )
)

echo.
echo Starting local server and opening browser...
echo Close this window (or press Ctrl+C) to stop Novin Academy.
echo.
"%PY%" web\server.py --open
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Server stopped unexpectedly.
    pause
)
