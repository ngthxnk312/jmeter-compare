@echo off
chcp 65001 >nul 2>&1

:: ============================================================
:: Build GUI .exe for Windows (PyInstaller)
::
:: Prerequisites:
::   pip install pyinstaller
::
:: Output:
::   jmeter_compare_gui.exe  (single file, ~15MB)
:: ============================================================

echo.
echo === Building JMeter Compare GUI (Windows .exe) ===
echo.

where pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Installing PyInstaller...
    pip install pyinstaller
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to install PyInstaller. Run: pip install pyinstaller
        pause
        exit /b 1
    )
)

echo [1/3] Cleaning previous build...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul
del *.spec 2>nul

echo [2/3] Running PyInstaller...
pyinstaller ^
    --onefile ^
    --windowed ^
    --name "JMeter Compare" ^
    --hidden-import jmeter_compare ^
    --add-data "jmeter_compare.py;." ^
    --clean ^
    --noconfirm ^
    jmeter_compare_gui.py

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

echo [3/3] Copying output...
copy /Y "dist\JMeter Compare.exe" ".\JMeter Compare.exe" >nul 2>&1

:: Cleanup build artifacts
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul
del *.spec 2>nul

echo.
echo === Build complete! ===
echo.
echo   Output:  JMeter Compare.exe
echo   Size:    %~z0
echo.
echo   Double-click "JMeter Compare.exe" to run.
echo   No Python installation required.
echo.

dir /b "JMeter Compare.exe" 2>nul
echo.
pause
