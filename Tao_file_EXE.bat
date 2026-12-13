@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Dong goi Vid Plus
echo ============================================================
echo   DONG GOI VID PLUS (PyInstaller)  -  lan dau mat 3-6 phut
echo ============================================================
set LOG=%~dp0build_log.txt
echo. > "%LOG%"
if exist "%~dp0BUILD_OK.txt" del /q "%~dp0BUILD_OK.txt"

rem ---------- tim Python
set PY=
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set PY="%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not defined PY where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo [X] Chua co Python. Cai Python 3.12+ roi chay lai file nay.
  echo NO_PYTHON>> "%LOG%"
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/5] Tao moi truong Python...
  %PY% -m venv .venv >> "%LOG%" 2>&1 || goto fail
)
set VPY=.venv\Scripts\python.exe
echo [2/5] Cai thu vien (PySide6, requests, pyinstaller)...
%VPY% -m pip install --upgrade pip >> "%LOG%" 2>&1
%VPY% -m pip install -r requirements.txt pyinstaller >> "%LOG%" 2>&1 || goto fail

echo [3/5] Dong goi VidPlus.exe ...
%VPY% -m PyInstaller --noconfirm --clean --windowed --name VidPlus ^
  --icon "assets\icon.ico" --version-file version_info.txt ^
  --add-data "assets;assets" ^
  --hidden-import core.ed25519_pure --hidden-import core.secure --hidden-import core.license ^
  --exclude-module tkinter --exclude-module unittest --exclude-module pydoc ^
  --distpath dist --workpath build main.py >> "%LOG%" 2>&1 || goto fail

echo [4/5] Chep FFmpeg + don file thua...
if not exist "dist\VidPlus\bin" mkdir "dist\VidPlus\bin"
set FF=
if exist "..\bin\ffmpeg.exe" set FF=..\bin
if not defined FF if exist "..\ffmpeg.exe" set FF=..
if not defined FF if exist "bin\ffmpeg.exe" set FF=bin
if not defined FF (
  echo [X] Khong tim thay ffmpeg.exe / ffprobe.exe
  echo NO_FFMPEG>> "%LOG%"
  goto fail
)
copy /Y "%FF%\ffmpeg.exe" "dist\VidPlus\bin\ffmpeg.exe" >nul || goto fail
copy /Y "%FF%\ffprobe.exe" "dist\VidPlus\bin\ffprobe.exe" >nul || goto fail
set QT=dist\VidPlus\_internal\PySide6
for %%F in (opengl32sw.dll Qt6Pdf.dll Qt6Quick.dll Qt6Qml.dll Qt6QmlMeta.dll Qt6QmlModels.dll Qt6QmlWorkerScript.dll Qt6VirtualKeyboard.dll Qt6OpenGL.dll) do if exist "%QT%\%%F" del /q "%QT%\%%F"
if exist "%QT%\plugins\platforminputcontexts" rmdir /s /q "%QT%\plugins\platforminputcontexts"
if exist "%QT%\plugins\imageformats\qpdf.dll" del /q "%QT%\plugins\imageformats\qpdf.dll"
if exist "%QT%\translations" for %%F in ("%QT%\translations\qt_help_*.qm") do del /q "%%F"

echo [5/5] Kiem tra nhanh...
if exist "dist\VidPlus\selftest.txt" del /q "dist\VidPlus\selftest.txt"
start /wait "" "dist\VidPlus\VidPlus.exe" --selftest
type "dist\VidPlus\selftest.txt" >> "%LOG%"
type "dist\VidPlus\selftest.txt"
findstr /C:"ffmpeg_ok=True" "dist\VidPlus\selftest.txt" >nul || goto fail
findstr /C:"ui_import=ok" "dist\VidPlus\selftest.txt" >nul || goto fail
del /q "dist\VidPlus\selftest.txt"
echo OK> "%~dp0BUILD_OK.txt"
echo.
echo ============================================================
echo  XONG! Thu muc chuong trinh: dist\VidPlus\VidPlus.exe
echo ============================================================
set HASNSIS=
if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set HASNSIS=1
if exist "%ProgramFiles%\NSIS\makensis.exe" set HASNSIS=1
if defined HASNSIS if /I not "%~1"=="nosetup" call "%~dp0Tao_file_Setup.bat"
if not defined HASNSIS echo  Tiep theo: bam dup Tao_file_Setup.bat de tao file cai dat VidPlus_Setup.exe
exit /b 0

:fail
echo.
echo [X] Dong goi bi loi. Chi tiet trong build_log.txt
echo FAIL>> "%LOG%"
exit /b 1
