@echo off
REM Double-click this file to open ScamShield.
cd /d "%~dp0"
if not exist "venv\Scripts\pythonw.exe" (
    echo Could not find the venv folder next to this file.
    echo Please keep "Start ScamShield.bat" inside your ScamShield folder.
    pause
    exit /b
)
start "" "venv\Scripts\pythonw.exe" "scamshield_app.py"
