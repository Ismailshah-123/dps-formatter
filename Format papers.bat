@echo off
REM Double-click to format every .docx in the "papers" folder into "formatted".
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_local.ps1" %*
echo.
pause
