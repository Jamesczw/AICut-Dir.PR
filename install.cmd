@echo off
setlocal
chcp 65001 >nul
echo AI-Cut-Director for Windows
call "%~dp0bridge\runtime.cmd" --install
set "result=%errorlevel%"
if not "%~1"=="--no-pause" pause
exit /b %result%
