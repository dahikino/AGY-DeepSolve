@echo off
setlocal
set "PS_SCRIPT=%~dp0run_deep_solve.ps1"
if not exist "%PS_SCRIPT%" (
  set "PS_SCRIPT=%USERPROFILE%\.gemini\config\skills\deep-solve\scripts\run_deep_solve.ps1"
)
where pwsh >nul 2>&1
if %ERRORLEVEL%==0 (
  pwsh -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" %*
  exit /b %ERRORLEVEL%
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" %*
exit /b %ERRORLEVEL%
