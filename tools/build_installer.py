"""Build a per-user Store-compatible offline EXE installer. No signing or publication."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from token_speedometer import __version__
from token_speedometer.managed_install import OWNER

def quote(value):
    return str(value).replace('$','$$').replace('"','$\\"')

def script(payload, output, marker, test_only):
    name='Etincelles Token Meter'+(' Test' if test_only else '')
    state='TokenMeterTest' if test_only else 'TokenMeter'
    values={'NAME':name,'STATE':state,'PAYLOAD':quote(payload),'OUTPUT':quote(output),'MARKER':quote(marker),
            'VERSION':__version__,'ICON':quote(ROOT/'token_speedometer/assets/etincelles.ico')}
    text=r'''Unicode true
!include "LogicLib.nsh"
!include "x64.nsh"
Name "@NAME@"
OutFile "@OUTPUT@"
InstallDir "$LOCALAPPDATA\Programs\@NAME@"
RequestExecutionLevel user
ManifestDPIAware true
SetCompressor zlib
ShowInstDetails show
ShowUninstDetails show
Icon "@ICON@"
UninstallIcon "@ICON@"
VIProductVersion "0.5.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "@NAME@"
VIAddVersionKey /LANG=1033 "CompanyName" "Etincelles-Inc"
VIAddVersionKey /LANG=1033 "LegalCopyright" "Etincelles-Inc"
VIAddVersionKey /LANG=1033 "FileDescription" "Etincelles Token Meter installer"
VIAddVersionKey /LANG=1033 "FileVersion" "@VERSION@"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Function .onInit
  ${IfNot} ${RunningX64}
    SetErrorLevel 1633
    Abort
  ${EndIf}
  SetShellVarContext current
  SetRegView 64
  ; Fixed per-user location. Command-line /D cannot authorize arbitrary overwrites.
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\@NAME@"
  ; Reject redirected install directories before writing payload files.
  System::Call 'kernel32::GetFileAttributesW(w "$INSTDIR") i .r0'
  IntCmp $0 -1 check_parent
  IntOp $0 $0 & 0x400
  IntCmp $0 0 check_parent unsafe_path unsafe_path
check_parent:
  System::Call 'kernel32::GetFileAttributesW(w "$LOCALAPPDATA\Programs") i .r0'
  IntCmp $0 -1 safe_path
  IntOp $0 $0 & 0x400
  IntCmp $0 0 safe_path unsafe_path unsafe_path
unsafe_path:
  SetErrorLevel 1603
  Abort
safe_path:
FunctionEnd
Function un.onInit
  SetShellVarContext current
  SetRegView 64
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\@NAME@" +3
    SetErrorLevel 1603
    Abort
FunctionEnd

Section "Install"
  IfFileExists "$INSTDIR\EtincellesTokenMeter.exe" existing
  IfFileExists "$INSTDIR\*" failed fresh
existing:
  ClearErrors
  ExecWait '"$INSTDIR\EtincellesTokenMeter.exe" --prepare-update' $0
  IfErrors failed
  StrCmp $0 0 fresh failed
fresh:
  SetOutPath "$INSTDIR"
  File "@PAYLOAD@\EtincellesTokenMeter.exe"
  File "@PAYLOAD@\LICENSE.txt"
  File "@PAYLOAD@\THIRD-PARTY-NOTICES.txt"
  File /oname=distribution.json "@MARKER@"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Etincelles"
  IfFileExists "$SMPROGRAMS\Etincelles\@NAME@.lnk" skip_shortcut
  CreateShortCut "$SMPROGRAMS\Etincelles\@NAME@.lnk" "$INSTDIR\EtincellesTokenMeter.exe"
skip_shortcut:
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "DisplayName" "@NAME@"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "DisplayVersion" "@VERSION@"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "Publisher" "Etincelles-Inc"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "DisplayIcon" "$INSTDIR\EtincellesTokenMeter.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "QuietUninstallString" '$\"$INSTDIR\Uninstall.exe$\" /S'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "NoRepair" 1
  Delete "$LOCALAPPDATA\Etincelles\@STATE@\Settings\removal-pending.json"
  SetErrorLevel 0
  Goto finished
failed:
  IfSilent +2
    MessageBox MB_OK|MB_ICONSTOP "Setup could not safely restore the existing AI connections. Existing files were kept. Review automatic setup in Token Meter and try again."
  SetErrorLevel 1603
  Abort
finished:
SectionEnd

Section "Uninstall"
  ClearErrors
  ExecWait '"$INSTDIR\EtincellesTokenMeter.exe" --prepare-uninstall' $0
  IfErrors failed
  StrCmp $0 0 restored failed
restored:
  ClearErrors
  Delete "$INSTDIR\EtincellesTokenMeter.exe"
  IfErrors failed
  ; Exact application payload only. No recursive delete and no wildcard customer data removal.
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\THIRD-PARTY-NOTICES.txt"
  Delete "$INSTDIR\distribution.json"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  RMDir "$SMPROGRAMS\Etincelles"
  Delete "$LOCALAPPDATA\Etincelles\@STATE@\Settings\removal-pending.json"
  RMDir "$LOCALAPPDATA\Etincelles\@STATE@\Settings"
  RMDir "$LOCALAPPDATA\Etincelles\@STATE@"
  RMDir "$LOCALAPPDATA\Etincelles"
  ReadRegStr $0 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@" "InstallLocation"
  StrCmp $0 $INSTDIR 0 keep_registration
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\@NAME@"
keep_registration:
  SetErrorLevel 0
  Goto finished
failed:
  IfSilent +2
    MessageBox MB_OK|MB_ICONSTOP "Removal stopped because an AI connection or running Token Meter could not be safely restored. The app was kept installed. Close the meter, review Automatic setup, and try again."
  SetErrorLevel 1603
  Abort
finished:
SectionEnd
'''
    for key,value in values.items():text=text.replace('@'+key+'@',value)
    return text

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--payload',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--test-only',action='store_true')
    args=parser.parse_args()
    payload=args.payload.resolve();output=args.output.resolve()
    if output.exists():parser.error('Output already exists; preserve it and choose a new path.')
    for name in ('EtincellesTokenMeter.exe','LICENSE.txt','THIRD-PARTY-NOTICES.txt'):
        if not (payload/name).is_file():parser.error('Missing payload '+name)
    result=subprocess.run([str(payload/'EtincellesTokenMeter.exe'),'--version'],capture_output=True,text=True,timeout=30)
    if result.returncode or __version__ not in result.stdout:
        parser.error('Rebuild the executable: its version does not match the cleanup source.')
    output.parent.mkdir(parents=True,exist_ok=True)
    work=ROOT/'build'/('installer-test' if args.test_only else 'installer-development')
    work.mkdir(parents=True,exist_ok=True)
    marker=work/'distribution.json'
    marker.write_text(json.dumps({'owner':OWNER,'test_only':args.test_only,'version':__version__}),encoding='utf-8')
    source=work/'installer.nsi';source.write_text(script(payload,output,marker,args.test_only),encoding='utf-8')
    subprocess.run([str(args.compiler.resolve()),'/V2',str(source)],check=True)
    license_file=args.compiler.resolve().parent/'COPYING'
    if license_file.is_file():shutil.copy2(license_file,output.parent/'NSIS-LICENSE.txt')
    record={'version':__version__,'test_only':args.test_only,'store_submission_ready':False,
            'signing':'UNSIGNED DEVELOPMENT BUILD - publisher signing and hosting required',
            'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'silent_switch':'/S',
            'cleanup':'restore-before-remove; failure aborts removal','installer':output.name}
    output.with_suffix('.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(record,indent=2))

if __name__=='__main__':main()
