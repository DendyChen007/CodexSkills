@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" (
 echo Python missing. Ask desktop Codex to run check.py with Python 3.12.
 pause
 exit /b 1
)
"%PY%" -I -X utf8 "%~dp0check.py"
pause
