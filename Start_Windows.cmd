@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHON=%CD%\.runtime\venv\Scripts\python.exe"
if exist "%PYTHON%" goto launch

echo Installing Python 3.13...
set "TOOLS=%CD%\.runtime\tools"
set "UV=%TOOLS%\uv.exe"
if exist "%UV%" goto python
if not exist "%TOOLS%" (
    mkdir "%TOOLS%" || goto failed
)

set "PLATFORM="
set "ARCH=%PROCESSOR_ARCHITECTURE%"
if defined PROCESSOR_ARCHITEW6432 set "ARCH=%PROCESSOR_ARCHITEW6432%"
if /i "%ARCH%"=="AMD64" set "PLATFORM=x86_64"
if /i "%ARCH%"=="ARM64" set "PLATFORM=aarch64"
if not defined PLATFORM (
    echo Use a 64-bit Windows 11 PC with an x64 or ARM64 processor.
    goto failed
)

set "UV_URL=https://releases.astral.sh/github/uv/releases/download/0.13.14/uv-%PLATFORM%-pc-windows-msvc.zip"
set "UV_ZIP=%TOOLS%\uv.zip"
set "UV_SUM=%TOOLS%\uv.sha256"
set "CURL=%SystemRoot%\System32\curl.exe"
set "TAR=%SystemRoot%\System32\tar.exe"
set "POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
"%CURL%" --fail --show-error --location --retry 2 --connect-timeout 15 --proto "=https" --proto-redir "=https" --output "%UV_ZIP%" "%UV_URL%" || goto failed
"%CURL%" --fail --show-error --location --retry 2 --connect-timeout 15 --proto "=https" --proto-redir "=https" --output "%UV_SUM%" "%UV_URL%.sha256" || goto failed
"%POWERSHELL%" -NoProfile -NonInteractive -Command "$ErrorActionPreference = 'Stop'; $expected = ((Get-Content -LiteralPath $env:UV_SUM -Raw).Trim() -split '\s+')[0]; if ((Get-FileHash -LiteralPath $env:UV_ZIP -Algorithm SHA256).Hash -ne $expected) { throw 'uv checksum mismatch' }" || goto failed
"%TAR%" -xf "%UV_ZIP%" -C "%TOOLS%" || goto failed
if not exist "%UV%" (
    for /d %%D in ("%TOOLS%\uv-*") do if exist "%%~fD\uv.exe" move /y "%%~fD\uv.exe" "%UV%" >nul
)
if not exist "%UV%" goto failed
del "%UV_ZIP%" "%UV_SUM%"

:python
set "UV_PYTHON_INSTALL_DIR=%CD%\.runtime\python"
"%UV%" venv --python 3.13 --managed-python --seed ".runtime\venv" || goto failed

:launch
set "PYTHONUTF8=1"
chcp 65001 >nul
"%PYTHON%" support\install_and_start.py %* || goto failed
exit /b 0

:failed
echo.
echo Setup failed. See the error above, then run Start_Windows.cmd again.
pause
exit /b 1
