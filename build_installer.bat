@echo off
echo ============================================
echo   Build Windows Installer
echo ============================================
echo.

REM Kiem tra Inno Setup da cai chua
set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"

if not exist "%ISCC%" (
    echo [ERROR] Inno Setup 6 chua duoc cai dat!
    echo.
    echo Vui long tai va cai Inno Setup 6 tai:
    echo https://jrsoftware.org/isdl.php
    echo.
    echo Sau khi cai xong, chay lai file nay.
    echo.
    pause
    exit /b 1
)

REM ----------------------------------------------------
REM STEP 1: COMPILE EXE (PyInstaller)
REM ----------------------------------------------------
echo.
echo [1/2] Compiling EXE with PyInstaller...
pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

pyinstaller build.spec --noconfirm --clean

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller Build Failed!
    pause
    exit /b 1
)

REM ----------------------------------------------------
REM STEP 2: BUILD INSTALLER (Inno Setup)
REM ----------------------------------------------------
echo.
echo [2/2] Building Installer...
"%ISCC%" installer.iss

if errorlevel 1 (
    echo.
    echo [ERROR] Build that bai!
    pause
    exit /b 1
)

echo.
echo [2/2] Done!
echo.
echo ============================================
echo   INSTALLER CREATED SUCCESSFULLY!
echo ============================================
echo.
echo Output: installer_output\ShopifyBatchTool_Setup_v1.0.0.exe
echo.
echo Ban co the chia se file nay cho nguoi dung khac.
echo Ho chi can chay file Setup va cai dat nhu binh thuong.
echo.
pause
