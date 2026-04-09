@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
if /i "%SCRIPT_DIR:~0,4%"=="\\?\" set "SCRIPT_DIR=%SCRIPT_DIR:~4%"
cd /d "%SCRIPT_DIR%" || (
  echo Failed to enter project directory: %SCRIPT_DIR%
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%scripts\clean-workspace.ps1" %*
exit /b %ERRORLEVEL%
