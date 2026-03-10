@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

:: ============================================================
:: JMeter Compare — Windows Launcher
:: Usage:
::   run.bat C:\path\to\results\
::   run.bat file1.csv file2.csv
::   run.bat C:\path\to\results\ --recursive --apdex-t 1000
:: ============================================================

set "SCRIPT_DIR=%~dp0"
set "PYTHON_SCRIPT=%SCRIPT_DIR%jmeter_compare.py"

:: Check if running as exe (PyInstaller) or Python script
if exist "%SCRIPT_DIR%jmeter_compare.exe" (
    "%SCRIPT_DIR%jmeter_compare.exe" %*
    goto :end
)

:: Try python3 first, then python
where python3 >nul 2>&1
if %errorlevel% equ 0 (
    python3 "%PYTHON_SCRIPT%" %*
    goto :end
)

where python >nul 2>&1
if %errorlevel% equ 0 (
    python "%PYTHON_SCRIPT%" %*
    goto :end
)

echo [ERROR] Python not found. Install Python 3.8+ or use the standalone .exe
echo         Download: https://www.python.org/downloads/
pause
exit /b 1

:end
if %errorlevel% neq 0 (
    echo.
    echo [FAILED] Exit code: %errorlevel%
    pause
)
