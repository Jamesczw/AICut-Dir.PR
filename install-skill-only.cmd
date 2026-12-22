@echo off
call "%~dp0install.cmd" --skill-only
exit /b %errorlevel%
