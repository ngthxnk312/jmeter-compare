@echo off
chcp 65001 >nul 2>&1

:: ============================================================
:: Build standalone .exe for Windows (PyInstaller)
::
:: Prerequisites:
::   pip install pyinstaller
::
:: Output:
::   dist/jmeter_compare.exe  (single file, ~10MB)
:: ============================================================

echo === Building JMeter Compare (Windows .exe) ===
echo.

where pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Installing PyInstaller...
    pip install pyinstaller
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to install PyInstaller
        pause
        exit /b 1
    )
)

echo [1/2] Running PyInstaller...
pyinstaller ^
    --onefile ^
    --name jmeter_compare ^
    --console ^
    --clean ^
    --noconfirm ^
    jmeter_compare.py

if %errorlevel% neq 0 (
    echo [ERROR] Build failed
    pause
    exit /b 1
)

echo.
echo [2/2] Copying to dist/
copy /Y dist\jmeter_compare.exe . >nul 2>&1

echo.
echo === Build complete! ===
echo   Standalone: jmeter_compare.exe
echo   Usage:      jmeter_compare.exe C:\path\to\results\
echo.

:: Cleanup
rmdir /s /q build >nul 2>&1
del jmeter_compare.spec >nul 2>&1

pause
