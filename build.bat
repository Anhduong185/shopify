@echo off
echo ============================================
echo   Shopify Batch Tool - Build EXE
echo ============================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python not found!
    pause
    exit /b 1
)

REM Install PyInstaller if not exists
echo [1/3] Checking PyInstaller...
pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

REM Build the EXE
echo.
echo [2/3] Building EXE (this may take a few minutes)...
pyinstaller build.spec --noconfirm

REM Create data folder in dist
echo.
echo [3/3] Setting up data folder...
if not exist "dist\shopiy\data\scraped" mkdir "dist\shopiy\data\scraped"

echo.
echo ============================================
echo   BUILD COMPLETE!
echo ============================================
echo.
echo Output folder: dist\shopiy\
echo Run: dist\shopiy\shopiy.exe
echo.
pause
