@echo off
setlocal
cd /d "%~dp0"
echo Installing optional RAG packages...
python -m pip install -r requirements-rag.txt
if errorlevel 1 (
    echo RAG package installation failed.
    pause
    exit /b 1
)
echo.
echo RAG packages installed.
echo Make sure Ollama is installed and the configured models are available.
pause
