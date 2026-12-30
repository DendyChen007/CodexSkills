@echo off
cd /d "%~dp0"
chcp 65001 >nul
where pwsh.exe >nul 2>nul
if errorlevel 1 (
  powershell.exe -NoProfile -File "%~dp0studio.ps1" doctor
) else (
  pwsh.exe -NoProfile -File "%~dp0studio.ps1" doctor
)
echo.
echo If script execution is blocked, open this folder in Codex and ask it to run studio.ps1 with your existing permissions.
pause
