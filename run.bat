@echo off
setlocal
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo Python was not found. Install Python 3.9 or later and add it to PATH.
    pause
    exit /b 1
)

%PY% -m furusato.web
if errorlevel 1 (
    echo Failed to start the app.
    pause
    exit /b 1
)
