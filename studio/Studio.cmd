@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if "%~1"=="" (
  "%PY%" -I -X utf8 "%~dp0launch.py" --help
  pause
  exit /b
)
"%PY%" -I -X utf8 "%~dp0launch.py" %*
