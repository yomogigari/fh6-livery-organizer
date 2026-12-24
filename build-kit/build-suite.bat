@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where uv >nul 2>nul
if errorlevel 1 (
  echo ERROR: uv is not installed or is not on PATH.
  pause
  exit /b 1
)
uv run --no-project --python 3.12 python -X utf8 "%~dp0build-suite.py" %*
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%
