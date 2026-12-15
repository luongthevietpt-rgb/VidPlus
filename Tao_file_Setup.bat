@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Tao file cai dat VidPlus_Setup.exe
if not exist "dist\VidPlus\VidPlus.exe" (
  echo [X] Chua co dist\VidPlus\VidPlus.exe - hay chay Tao_file_EXE.bat truoc.
  pause
  exit /b 1
)
set MN=
if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set MN="%ProgramFiles(x86)%\NSIS\makensis.exe"
if not defined MN if exist "%ProgramFiles%\NSIS\makensis.exe" set MN="%ProgramFiles%\NSIS\makensis.exe"
if not defined MN (
  echo Dang cai NSIS (cong cu tao file Setup) qua winget...
  winget install -e --id NSIS.NSIS --accept-package-agreements --accept-source-agreements
  if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set MN="%ProgramFiles(x86)%\NSIS\makensis.exe"
)
if not defined MN (
  echo [X] Khong cai duoc NSIS. Tai tai https://nsis.sourceforge.io roi chay lai file nay.
  pause
  exit /b 1
)
echo Dang nen file cai dat (1-3 phut)...
cd installer
%MN% /V2 /DSRC=..\dist\VidPlus /DOUTFILE=..\VidPlus_Setup_1.2.1.exe /DGUIDE=..\HuongDanSuDung_VidPlus.pdf VidPlus.nsi || goto fail
cd ..
if not exist "Ban_gui_khach" mkdir "Ban_gui_khach"
copy /Y "VidPlus_Setup_1.2.1.exe" "Ban_gui_khach\VidPlus_Setup_1.2.1.exe" >nul
copy /Y "HuongDanSuDung_VidPlus.pdf" "Ban_gui_khach\HuongDanSuDung_VidPlus.pdf" >nul
echo Tao SHA256SUMS.txt (bat buoc cho tinh nang tu cap nhat)...
".venv\Scripts\python.exe" -c "import hashlib,sys;p=sys.argv[1];n=sys.argv[2];h=hashlib.sha256(open(p,'rb').read()).hexdigest();open(sys.argv[3],'w',newline='\n').write(h+'  '+n+'\n');print(h)" "Ban_gui_khach\VidPlus_Setup_1.2.1.exe" "VidPlus_Setup_1.2.1.exe" "Ban_gui_khach\SHA256SUMS.txt"
echo.
echo ============================================================
echo  XONG! File gui khach: Ban_gui_khach\VidPlus_Setup_1.2.1.exe
echo        kem Ban_gui_khach\HuongDanSuDung_VidPlus.pdf va SHA256SUMS.txt
echo  Phat hanh: tao Release tren GitHub (tag v1.2.1), dinh kem file Setup + SHA256SUMS.txt
echo ============================================================
explorer "Ban_gui_khach"
pause
exit /b 0
:fail
cd ..
echo [X] Tao file Setup bi loi.
pause
exit /b 1
