@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0Diagnostic_Gruterra.exe" (
    start "" "%~dp0Diagnostic_Gruterra.exe"
    exit /b 0
)
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0Diagnostic_Gruterra.py"
    exit /b 0
)
echo Lancez Diagnostic_Gruterra.exe ou installez Gruterra pour utiliser ce script.
pause
