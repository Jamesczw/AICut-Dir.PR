@echo off
setlocal
chcp 65001 >nul
echo AiDir.Cut studioPR for Windows
call "%~dp0bridge\runtime.cmd" --install %*
set "result=%errorlevel%"
if /i "%~1"=="--no-pause" exit /b %result%
if /i "%~1"=="--check-install" exit /b %result%
if /i "%~1"=="--non-interactive" exit /b %result%
pause
exit /b %result%
