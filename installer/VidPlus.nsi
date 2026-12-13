; Bộ cài Vid Plus – 1 file Setup duy nhất, cài cho tài khoản hiện tại (không cần quyền Admin)
Unicode true
SetCompressor /SOLID lzma
SetCompressorDictSize 64

!define APPNAME "Vid Plus"
!define APPID "VidPlus"
!define COMPANY "Viet Theo AI"
!ifndef VERSION
  !define VERSION "1.2.0"
!endif
!ifndef SRC
  !define SRC "..\dist\VidPlus"
!endif
!ifndef OUTFILE
  !define OUTFILE "..\VidPlus_Setup_${VERSION}.exe"
!endif
!ifndef GUIDE
  !define GUIDE "..\HuongDanSuDung_VidPlus.pdf"
!endif

Name "${APPNAME}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\${APPID}"
InstallDirRegKey HKCU "Software\${APPID}\Install" "InstallDir"
RequestExecutionLevel user
BrandingText "${APPNAME} ${VERSION} · by Việt Theo AI"
ShowInstDetails nevershow
ShowUninstDetails nevershow

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "CompanyName" "${COMPANY}"
VIAddVersionKey "FileDescription" "Cài đặt ${APPNAME}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "(c) ${COMPANY}"

!include "MUI2.nsh"
!include "FileFunc.nsh"
!define MUI_ICON "icon.ico"
!define MUI_UNICON "icon.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEFINISHPAGE_BITMAP "wizard.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "wizard.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "header.bmp"
!define MUI_BGCOLOR "FFFFFF"

!define MUI_WELCOMEPAGE_TITLE "Chào mừng đến với ${APPNAME} ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Vid Plus giúp bạn ghép video siêu tốc, tách video hàng loạt và dùng AI (Gemini / GPT) tự cắt các đoạn highlight hấp dẫn cho TikTok, Reels, Shorts.$\r$\n$\r$\nBấm Tiếp để cài đặt. Không cần quyền Admin, không cần cài thêm FFmpeg hay Python."
!define MUI_FINISHPAGE_RUN "$INSTDIR\VidPlus.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Mở Vid Plus ngay"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\HuongDanSuDung_VidPlus.pdf"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Xem hướng dẫn sử dụng"
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Vietnamese"

Function .onInit
  ; cập nhật tự động (/S): đợi app tự thoát rồi mới đóng hẳn
  IfSilent 0 +2
    Sleep 2000
  ; đóng Vid Plus nếu đang mở để ghi đè bản mới
  nsExec::Exec 'taskkill /F /IM VidPlus.exe'
  Sleep 500
FunctionEnd

Function .onInstSuccess
  ; tham số /RUN → mở lại Vid Plus sau khi cập nhật xong
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/RUN" $R1
  IfErrors +2
    Exec '"$INSTDIR\VidPlus.exe"'
FunctionEnd

Section "Vid Plus" SecMain
  SetOutPath "$INSTDIR"
  ; xoá bản cũ (giữ nguyên dữ liệu & bản quyền ở %LOCALAPPDATA%\VidPlus)
  RMDir /r "$INSTDIR\_internal"
  File /r "${SRC}\*.*"
  File "${GUIDE}"

  CreateDirectory "$SMPROGRAMS\${APPNAME}"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" "$INSTDIR\VidPlus.exe" "" "$INSTDIR\VidPlus.exe" 0
  CreateShortcut "$SMPROGRAMS\${APPNAME}\Hướng dẫn sử dụng.lnk" "$INSTDIR\HuongDanSuDung_VidPlus.pdf"
  CreateShortcut "$SMPROGRAMS\${APPNAME}\Gỡ cài đặt ${APPNAME}.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\VidPlus.exe" "" "$INSTDIR\VidPlus.exe" 0

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\${APPID}\Install" "InstallDir" "$INSTDIR"
  !define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPID}"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "${COMPANY}"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\VidPlus.exe"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /F /IM VidPlus.exe'
  Delete "$DESKTOP\${APPNAME}.lnk"
  RMDir /r "$SMPROGRAMS\${APPNAME}"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APPID}"
  DeleteRegKey HKCU "Software\${APPID}\Install"
SectionEnd
