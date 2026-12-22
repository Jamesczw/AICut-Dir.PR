@echo off
setlocal
set "PYTHONUTF8=1"
set "runtime="
set "AI_CUT_CODEX_EXE="
for /f "usebackq delims=" %%P in (`powershell.exe -NoProfile -NonInteractive -Command "Get-AppxPackage 'OpenAI.CodexPrimaryRuntime*' | Sort-Object Version -Descending | ForEach-Object { Join-Path $_.InstallLocation 'dependencies\python\python.exe' } | Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1"`) do set "runtime=%%P"
for /f "usebackq delims=" %%P in (`powershell.exe -NoProfile -NonInteractive -Command "Get-AppxPackage -Name 'OpenAI.Codex' | Sort-Object Version -Descending | ForEach-Object { Join-Path $_.InstallLocation 'app\resources\codex.exe' } | Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1"`) do set "AI_CUT_CODEX_EXE=%%P"
if not defined runtime (
 echo Codex desktop Python runtime not found. Install or update Codex desktop. 1>&2
 exit /b 1
)
if /i "%~1"=="mcp" goto mcp
if /i "%~1"=="--install" goto install
"%runtime%" -B "%~dp0start_review.py" %1
exit /b %errorlevel%
:mcp
"%runtime%" -B "%~dp0mcp.py"
exit /b %errorlevel%
:install
"%runtime%" -B "%~dp0setup_director.py" --install
exit /b %errorlevel%
