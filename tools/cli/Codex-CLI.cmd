@echo off
setlocal
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" (
  echo Codex Python runtime missing.
  pause
  exit /b 1
)
"%PY%" -I -X utf8 "%~dp0check_enhanced.py" --cli %*
if errorlevel 1 pause
