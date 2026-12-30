@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" (
 echo Codex Python not found. Ask local Codex to run install.py with Python 3.12.
 pause
 exit /b 1
)
set PYTHONUTF8=1
chcp 65001 >nul
"%PY%" -I -X utf8 "%~dp0install.py"
if errorlevel 1 echo Some steps failed. Check the report above.
pause
