; ToHeart_EN.nsi - To Heart English patch installer (NSIS 3, Modern UI 2; runs under Wine too).
; package.py fills files\ and compiles:  makensis ToHeart_EN.nsi
;   files\LVNS3.EXE        English EXE, needs the CD (disc check, CD audio)
;   files\LVNS3_NOCD.EXE   English EXE, no disc check, BGM through _inmm.dll
;   files\LVNS3DAT.PAK, files\LVNS3SCN.PAK
;   files\inmm\            _inmm.dll and its helper programs (No-CD only)
;   ostcopy.exe            copies the user's soundtrack to CD\01..34 and writes _inmm.ini

Unicode true
SetCompressor /SOLID lzma
RequestExecutionLevel admin
!define VERSION "1.1.2"
Name "To Heart English Patch ${VERSION}"
OutFile "ToHeart_EN_Patch.exe"
InstallDir "C:\LEAF\LVNS3\"
BrandingText "To Heart English Patch ${VERSION}"
VIProductVersion "${VERSION}.0"
VIFileVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "To Heart English Patch"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "To Heart English Patch installer"

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "WordFunc.nsh"
!include "Sections.nsh"

Var OstDir

!macro _TrimSlash VAR
  ${Do}
    StrLen $9 ${VAR}
    StrCpy $8 ${VAR} 1 -1
    ${If} $8 != "\"
    ${OrIf} $9 <= 3
      ${Break}
    ${EndIf}
    StrCpy ${VAR} ${VAR} -1
  ${Loop}
!macroend
!define TrimSlash "!insertmacro _TrimSlash"

!define MUI_ABORTWARNING
!define MUI_COMPONENTSPAGE_SMALLDESC

!define MUI_WELCOMEPAGE_TEXT "This installs the English translation of To Heart into your existing installation of the game.$\r$\n$\r$\nYour original EXE and PAK files are saved in an EN_backup folder first.$\r$\n$\r$\nClick Next to continue."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS

!define MUI_DIRECTORYPAGE_TEXT_TOP "Choose your To Heart folder: the one that holds LVNS3.EXE, LVNS3DAT.PAK and LVNS3SCN.PAK."
!define MUI_DIRECTORYPAGE_TEXT_DESTINATION "To Heart folder"
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE GameDirLeave
!insertmacro MUI_PAGE_DIRECTORY

!define MUI_PAGE_HEADER_TEXT "Your soundtrack"
!define MUI_PAGE_HEADER_SUBTEXT "The No-CD patch plays the music from your own audio files."
!define MUI_DIRECTORYPAGE_TEXT_TOP "Choose the folder with your dump of the To Heart soundtrack: the 34 CD audio tracks (FLAC, MP3, WAV, OGG...), named so that they sort in track order (01 ... 34). The soundtrack is not included in this patch."
!define MUI_DIRECTORYPAGE_TEXT_DESTINATION "Soundtrack folder"
!define MUI_DIRECTORYPAGE_VARIABLE $OstDir
!define MUI_PAGE_CUSTOMFUNCTION_PRE OstDirPre
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE OstDirLeave
!insertmacro MUI_PAGE_DIRECTORY

!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "The English patch is installed.$\r$\n$\r$\nStart the game with LVNS3.EXE in your To Heart folder. Your original files are in EN_backup.$\r$\n$\r$\nNOTE for Linux (Wine) users of the No-CD patch: start the game with the launch.sh script in the game folder (bash launch.sh). It starts _inmmserv.exe first, so that LVNS3.EXE detects it and the music plays."
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

Section "English patch" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"
  CreateDirectory "$INSTDIR\EN_backup"
  !macro Backup NAME
    ${If} ${FileExists} "$INSTDIR\${NAME}"
    ${AndIfNot} ${FileExists} "$INSTDIR\EN_backup\${NAME}"
      CopyFiles /SILENT "$INSTDIR\${NAME}" "$INSTDIR\EN_backup\${NAME}"
    ${EndIf}
  !macroend
  !insertmacro Backup "LVNS3.EXE"
  !insertmacro Backup "LVNS3DAT.PAK"
  !insertmacro Backup "LVNS3SCN.PAK"
  !insertmacro Backup "_inmm.ini"
  SetFileAttributes "$INSTDIR\LVNS3.EXE" NORMAL
  SetFileAttributes "$INSTDIR\LVNS3DAT.PAK" NORMAL
  SetFileAttributes "$INSTDIR\LVNS3SCN.PAK" NORMAL
  File "files\LVNS3DAT.PAK"
  File "files\LVNS3SCN.PAK"
  File "files\LVNS3.EXE"
SectionEnd

Section /o "No-CD patch (needs your own soundtrack)" SecNoCD
  SetOutPath "$INSTDIR"
  File "/oname=LVNS3.EXE" "files\LVNS3_NOCD.EXE"
  File "files\inmm\*.*"
  File "files\launch.sh"
  File "files\_inmm_sound.reg"
  WriteRegDWORD HKCU "Software\irori\_inmm.dll" "Enabled" 1
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "cddrive" 0
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "cdplayer" 0
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "default" 6
  WriteRegStr   HKCU "Software\irori\_inmm.dll\Player" "FileMask0" "*.flac|*.mp3|*.ogg|*.oga|*.opus|*.wav|*.wma|*.m4a|*.aac|*.ape|*.wv|*.mpc|*.tta|*.mp2|*.aif|*.aiff"
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "Player0" 6
  WriteRegStr   HKCU "Software\irori\_inmm.dll\Player" "FileMask1" "*.mid|*.rmi"
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "Player1" 0
  WriteRegStr   HKCU "Software\irori\_inmm.dll\Player" "FileMask2" ""
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "Player2" 0
  WriteRegStr   HKCU "Software\irori\_inmm.dll\Player" "FileMask3" ""
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "Player3" 0
  WriteRegStr   HKCU "Software\irori\_inmm.dll\Player" "FileMask4" ""
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "Player4" 0
  WriteRegStr   HKCU "Software\irori\_inmm.dll\Player" "FileMask5" ""
  WriteRegDWORD HKCU "Software\irori\_inmm.dll\Player" "Player5" 0
  InitPluginsDir
  File "/oname=$PLUGINSDIR\ostcopy.exe" "ostcopy.exe"
  ExecWait '"$PLUGINSDIR\ostcopy.exe" --ini "$INSTDIR"' $0
  ${If} $0 > 0
    DetailPrint "Keeping your _inmm.ini ($0 tracks)."
    Return
  ${EndIf}
  ${If} $OstDir == ""
    MessageBox MB_ICONSTOP "No soundtrack folder was given (/NOCD=<folder>). The music will not play." /SD IDOK
    Abort
  ${EndIf}
  ${TrimSlash} $OstDir
  DetailPrint "Copying your soundtrack to $INSTDIR\CD ..."
  ExecWait '"$PLUGINSDIR\ostcopy.exe" "$OstDir" "$INSTDIR"' $0
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "Copying the soundtrack failed (code $0). The music will not play." /SD IDOK
    Abort
  ${EndIf}
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} "The English script, menus and font (LVNS3.EXE, LVNS3DAT.PAK, LVNS3SCN.PAK). Without the No-CD patch the game needs the To Heart CD in the drive and plays the music from it."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecNoCD} "Runs the game without the CD and plays the music from audio files through _inmm.dll. You must provide your own dump of the game's soundtrack (34 tracks); it is not included."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

!macro TryDir DIR
  ${If} ${FileExists} "${DIR}\LVNS3SCN.PAK"
  ${AndIf} ${FileExists} "${DIR}\LVNS3DAT.PAK"
    StrCpy $INSTDIR "${DIR}"
    Return
  ${EndIf}
!macroend

Function .onInit
  ${GetParameters} $R0
  ClearErrors
  ${WordFind} "$R0" "/NOCD" "E+1}" $R1
  ${IfNot} ${Errors}
    StrCpy $R2 $R1 1
    ${If} $R2 == "="
      StrCpy $R1 $R1 "" 1
    ${Else}
      StrCpy $R1 ""
    ${EndIf}
    ${WordFind} "$R1" " /" "+1{" $R1
    ${WordReplace} "$R1" '\"' "" "+" $R1          ; Wine passes inner quotes escaped
    ${WordReplace} "$R1" '"' "" "+" $R1
    StrCpy $OstDir $R1
    !insertmacro SelectSection ${SecNoCD}
  ${EndIf}
  ${If} ${FileExists} "$INSTDIR\LVNS3SCN.PAK"
    Return
  ${EndIf}
  !insertmacro TryDir "$EXEDIR"
  ${GetParent} "$EXEDIR" $0
  !insertmacro TryDir "$0"
  ReadRegStr $0 HKCU "Software\Leaf\ToHeart" "DataDir"
  ${If} $0 != ""
    !insertmacro TryDir "$0"
  ${EndIf}
  ReadRegStr $0 HKLM "Software\Leaf\ToHeart" "DataDir"
  ${If} $0 != ""
    !insertmacro TryDir "$0"
  ${EndIf}
  !insertmacro TryDir "C:\LEAF\LVNS3"
  !insertmacro TryDir "C:\LEAF\ToHeart"
  !insertmacro TryDir "C:\LEAF"
  !insertmacro TryDir "$PROGRAMFILES\LEAF\LVNS3"
  !insertmacro TryDir "$PROGRAMFILES\LEAF\ToHeart"
  !insertmacro TryDir "$PROGRAMFILES\LEAF"
  !insertmacro TryDir "$PROGRAMFILES64\LEAF\LVNS3"
  !insertmacro TryDir "$PROGRAMFILES64\LEAF\ToHeart"
FunctionEnd

Function GameDirLeave
  ${IfNot} ${FileExists} "$INSTDIR\LVNS3SCN.PAK"
  ${OrIfNot} ${FileExists} "$INSTDIR\LVNS3DAT.PAK"
    MessageBox MB_ICONEXCLAMATION "LVNS3DAT.PAK and LVNS3SCN.PAK are not in this folder.$\r$\nChoose the folder where To Heart is installed."
    Abort
  ${EndIf}
FunctionEnd

Function OstDirPre
  ${IfNot} ${SectionIsSelected} ${SecNoCD}
    Abort
  ${EndIf}
  InitPluginsDir
  File "/oname=$PLUGINSDIR\ostcopy.exe" "ostcopy.exe"
  ExecWait '"$PLUGINSDIR\ostcopy.exe" --ini "$INSTDIR"' $0
  ${If} $0 > 0
    Abort
  ${EndIf}
FunctionEnd

Function OstDirLeave
  InitPluginsDir
  File "/oname=$PLUGINSDIR\ostcopy.exe" "ostcopy.exe"
  ${TrimSlash} $OstDir
  ExecWait '"$PLUGINSDIR\ostcopy.exe" --check "$OstDir"' $0
  ${If} $0 != 34
    MessageBox MB_ICONEXCLAMATION "This folder has $0 audio files. The game needs exactly 34, one per CD audio track, named so that they sort in track order (01 ... 34)."
    Abort
  ${EndIf}
FunctionEnd
