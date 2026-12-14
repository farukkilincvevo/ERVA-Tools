Unicode true
!include "MUI2.nsh"
!define MUI_ICON "${PAYLOAD}\branding\app.ico"
!define MUI_UNICON "${PAYLOAD}\branding\app.ico"
Name "${APP} ${VER}"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\ERVA Software Tools\${APP}"
RequestExecutionLevel user
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP}.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Turkish"
Section "Install"
  SetShellVarContext current
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File /oname=payload.zip "${ARCHIVE}"
  File /oname=ErvaSetupHelper.exe "${PAYLOAD}\ErvaUpdater.exe"
  ExecWait '"$PLUGINSDIR\ErvaSetupHelper.exe" --install "$INSTDIR" "$PLUGINSDIR\payload.zip" ${DIGEST} ${APP} ${VER}' $0
  StrCmp $0 "0" +2
  Abort "Kurulum basarisiz. Uygulamayi tamamen kapatip tekrar deneyin."
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "DisplayVersion" "${VER}"
  CreateDirectory "$SMPROGRAMS\ERVA Software Tools"
  CreateShortcut "$SMPROGRAMS\ERVA Software Tools\${APP}.lnk" "$INSTDIR\${APP}.exe" "" "$INSTDIR\branding\app.ico"
  CreateShortcut "$DESKTOP\${APP}.lnk" "$INSTDIR\${APP}.exe" "" "$INSTDIR\branding\app.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "DisplayIcon" "$INSTDIR\branding\app.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "DisplayName" "${APP}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "Publisher" "ERVA Software Tools - Faruk KILINÇ"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}" "NoRepair" 1
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  IfFileExists "$INSTDIR\.erva-install.json" +2
  Abort "Kurulum isareti bulunamadi."
  Delete "$DESKTOP\${APP}.lnk"
  Delete "$SMPROGRAMS\ERVA Software Tools\${APP}.lnk"
  RMDir "$SMPROGRAMS\ERVA Software Tools"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}"
  !if "${APP}" == "ErvaDownload"
    ExecWait '"$INSTDIR\ErvaDownload.exe" --unregister'
  !endif
  Delete "$INSTDIR\${APP}.exe"
  Delete "$INSTDIR\ErvaUpdater.exe"
  Delete "$INSTDIR\ErvaBrowserHost.exe"
  Delete "$INSTDIR\Uninstall.exe"
  Delete "$INSTDIR\.erva-install.json"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\NOTICE.md"
  Delete "$INSTDIR\README.md"
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\extension"
  RMDir /r "$INSTDIR\branding"
  RMDir "$INSTDIR"
SectionEnd
