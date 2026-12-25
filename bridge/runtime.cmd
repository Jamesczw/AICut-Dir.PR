@echo off
setlocal
set "PYTHONUTF8=1"
set "runtime="
set "AI_CUT_CODEX_EXE="
for /f "usebackq delims=" %%P in (`powershell.exe -NoProfile -NonInteractive -Command "Get-AppxPackage 'OpenAI.CodexPrimaryRuntime*' | Sort-Object {[version]$_.Version} -Descending | ForEach-Object { Join-Path $_.InstallLocation 'dependencies\python\python.exe' } | Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1"`) do set "runtime=%%P"
for /f "usebackq delims=" %%P in (`powershell.exe -NoProfile -NonInteractive -Command "Get-AppxPackage -Name 'OpenAI.Codex' | Sort-Object {[version]$_.Version} -Descending | ForEach-Object { Join-Path $_.InstallLocation 'app\resources\codex.exe' } | Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1"`) do set "AI_CUT_CODEX_EXE=%%P"
if not defined runtime for /f "usebackq delims=" %%P in (`where.exe python.exe 2^>nul`) do if not defined runtime if exist "%%~dpPLib\os.py" set "runtime=%%P"
if not defined runtime (
 if /i "%~1"=="--install" goto standalone
 if /i "%~1"=="--check-install" goto standalone
 echo Codex desktop Python runtime not found. Install or update Codex Desktop.
 exit /b 1
)
if /i "%~1"=="mcp" goto mcp
if /i "%~1"=="--install" goto install
if /i "%~1"=="--check-install" goto install
"%runtime%" -B "%~dp0start_review.py" %1
exit /b %errorlevel%
:mcp
"%runtime%" -B "%~dp0mcp.py"
exit /b %errorlevel%
:install
"%runtime%" -B "%~dp0setup_director.py" %*
exit /b %errorlevel%
:standalone
where py.exe >nul 2>nul
if not errorlevel 1 goto pylauncher
where python.exe >nul 2>nul
if errorlevel 1 goto absent
python.exe -B "%~dp0setup_director.py" %* --system-python
exit /b %errorlevel%
:pylauncher
py.exe -3 -B "%~dp0setup_director.py" %* --system-python
exit /b %errorlevel%
:absent
echo Install Codex Desktop with the Python runtime, or Python 3.11+ and Codex CLI for Skill only.
exit /b 1
