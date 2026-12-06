@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is required. Install it from https://python.org
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install .
if errorlevel 1 goto fail
".venv\Scripts\runvelope.exe" install-skill --directory .agents\skills
if errorlevel 1 goto fail
echo.
echo Installed Runvelope and its local agent skill.
echo Run .venv\Scripts\runvelope.exe --help to begin.
pause
exit /b 0
:fail
echo Installation failed. Read the message above.
pause
exit /b 1
