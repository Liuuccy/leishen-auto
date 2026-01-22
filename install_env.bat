@echo off
setlocal enabledelayedexpansion

:: Check if running as administrator
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo This script must be run as Administrator!
    echo Please right-click this file and select "Run as administrator".
    pause
    exit /b 1
)

echo Starting automatic Python installation...

:: Set Python version and download URL
set PYTHON_VERSION=3.11.9
set INSTALLER_URL=https://www.python.org/ftp/python/%PYTHON_VERSION%/python-%PYTHON_VERSION%-amd64.exe
set INSTALLER_PATH=%TEMP%\python-%PYTHON_VERSION%-amd64.exe

echo Downloading Python %PYTHON_VERSION% ...

:: Try using curl (Windows 10/11)
curl --version >nul 2>&1
if %errorlevel% equ 0 (
    curl -L -o "%INSTALLER_PATH%" "%INSTALLER_URL%"
) else (
    :: Fallback to bitsadmin (older Windows)
    bitsadmin /transfer PythonDownload /download /priority normal "%INSTALLER_URL%" "%INSTALLER_PATH%"
)

if not exist "%INSTALLER_PATH%" (
    echo Download failed! Please check your internet connection or download manually.
    pause
    exit /b 1
)

echo Installing Python silently (this may take a few minutes)...

:: Silent install with PATH added
start /wait "" "%INSTALLER_PATH%" /quiet InstallAllUsers=1 PrependPath=1 Include_test=0

:: Reload PATH from registry
call :ReloadPath

:: Verify Python and pip
python --version >nul 2>&1
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('python --version') do set PYTHON_VER=%%i
    echo Python installed successfully! Version: !PYTHON_VER!
    pip --version >nul 2>&1 && echo pip is ready.
) else (
    echo Python was not found. Installation may have failed or PATH is not updated.
    echo Please restart Command Prompt or check environment variables manually.
    pause
    exit /b 1
)

:: Clean up installer
del /f /q "%INSTALLER_PATH%" >nul 2>&1

:: ============ Install required packages ============
echo.
echo Checking and installing required Python packages...

:: Install psutil if missing
python -c "import psutil" >nul 2>&1
if %errorlevel% neq 0 (
    echo [*] Installing psutil...
    pip install psutil --quiet --disable-pip-version-check
)

:: Install requests if missing
python -c "import requests" >nul 2>&1
if %errorlevel% neq 0 (
    echo [*] Installing requests...
    pip install requests --quiet --disable-pip-version-check
)

echo.
echo All dependencies are ready.
echo Installation complete! It is recommended to restart CMD or PowerShell to ensure PATH is fully updated.
pause
exit /b 0

:: Subroutine: Reload system and user PATH into current session
:ReloadPath
set "PATH="
for /f "skip=2 tokens=2,*" %%a in ('reg query "HKLM\System\CurrentControlSet\Control\Session Manager\Environment" /v Path') do set "PATH=%%b"
for /f "skip=2 tokens=2,*" %%a in ('reg query "HKCU\Environment" /v Path 2^>nul') do (
    if defined PATH (set "PATH=!PATH!;%%b") else set "PATH=%%b"
)
goto :eof