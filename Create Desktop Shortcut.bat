@echo off
REM Double-click once to put a ScamShield icon on the Desktop.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$desk = [Environment]::GetFolderPath('Desktop');" ^
  "$s = $ws.CreateShortcut((Join-Path $desk 'ScamShield.lnk'));" ^
  "$s.TargetPath = (Join-Path '%~dp0' 'venv\Scripts\pythonw.exe');" ^
  "$s.Arguments = '\"' + (Join-Path '%~dp0' 'scamshield_app.py') + '\"';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.IconLocation = (Join-Path '%~dp0' 'assets\scamshield.ico');" ^
  "$s.Description = 'ScamShield - check if a message is a scam';" ^
  "$s.Save()"
echo.
echo Done! Look for the blue ScamShield shield on your Desktop.
pause
