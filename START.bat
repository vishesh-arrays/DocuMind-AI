@echo off
setlocal
cd /d "%~dp0"
title DocuMind AI
 echo.
echo ==========================================
echo          DOCUMIND AI - WINDOWS
echo ==========================================
echo.
where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.10 or newer and enable Add Python to PATH.
    pause
    exit /b 1
)
python --version
if not exist ".setup_complete" (
    echo First run: installing DocuMind packages...
    python -m pip install --upgrade pip
    if errorlevel 1 goto install_error
    python -m pip install -r requirements.txt
    if errorlevel 1 goto install_error
    echo complete>"%~dp0.setup_complete"
)
python main.py
if errorlevel 1 (
    echo.
    echo DocuMind closed with an error. Check logs\documind.log if available.
    pause
)
exit /b 0
:install_error
echo.
echo Package installation failed. Read the error above.
pause
exit /b 1
