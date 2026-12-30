"""Build an unsigned x64 MSIX; a test identity can never be a Store submission."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
STORE_VERSION = "0.6.2.0"
TEST_IDENTITY = {"Name": "Etincelles.TokenMeter.Test", "Publisher": "CN=Etincelles-Inc-Test", "PublisherDisplayName": "Etincelles-Inc"}
NATIVE_TEST_IDENTITY = {**TEST_IDENTITY, "Name": "Etincelles.TokenMeter.NativeTest"}
NS = "http://schemas.microsoft.com/appx/manifest/foundation/windows10"
UAP = "http://schemas.microsoft.com/appx/manifest/uap/windows10"
UAP10 = UAP + "/10"
RESCAP = "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"

def manifest(identity, version, testing=False):
    for key in ("Name", "Publisher", "PublisherDisplayName"):
        if not isinstance(identity.get(key), str) or not identity[key].strip() or "REPLACE" in identity[key].upper():
            raise ValueError("Supply the exact Partner Center " + key)
    if not re.fullmatch(r"[A-Za-z0-9.-]{3,50}", identity["Name"]):
        raise ValueError("Invalid package identity Name")
    parts = version.split(".")
    if len(parts) != 4 or any(not x.isdigit() or int(x)>65535 for x in parts) or parts[-1] != "0":
        raise ValueError("Store version must have four numeric components and end in .0")
    if not testing and identity["Name"] in {TEST_IDENTITY["Name"], NATIVE_TEST_IDENTITY["Name"]}:
        raise ValueError("Test identity cannot be used for a Store package")
    for prefix, namespace in (("",NS),("uap",UAP),("uap10",UAP10),("rescap",RESCAP)):
        ET.register_namespace(prefix,namespace)
    def element(parent, name, attrs=None, text=None):
        child=ET.SubElement(parent,name,attrs or {})
        child.text=text
        return child
    package=ET.Element("{"+NS+"}Package")
    element(package,"Identity",{"Name":identity["Name"],"Publisher":identity["Publisher"],"Version":version,"ProcessorArchitecture":"x64"})
    properties=element(package,"Properties")
    title="Etincelles Token Meter" + (" (Test)" if testing else "")
    for key,value in (("DisplayName",title),("PublisherDisplayName",identity["PublisherDisplayName"]),
                      ("Description","Engine-native AI token speedometers"),("Logo",r"Assets\StoreLogo.png")):
        element(properties,key,text=value)
    element(element(package,"Resources"),"Resource",{"Language":"en-us"})
    element(element(package,"Dependencies"),"TargetDeviceFamily",{"Name":"Windows.Desktop","MinVersion":"10.0.19041.0","MaxVersionTested":"10.0.26100.0"})
    element(element(package,"Capabilities"),"{"+RESCAP+"}Capability",{"Name":"runFullTrust"})
    app=element(element(package,"Applications"),"Application",{"Id":"TokenMeter","Executable":"EtincellesTokenMeter.exe",
        "{"+UAP10+"}RuntimeBehavior":"packagedClassicApp","{"+UAP10+"}TrustLevel":"mediumIL"})
    element(app,"{"+UAP+"}VisualElements",{"DisplayName":title,"Description":"Engine-native AI token speedometers",
        "Square150x150Logo":r"Assets\Square150x150Logo.png","Square44x44Logo":r"Assets\Square44x44Logo.png","BackgroundColor":"transparent"})
    ET.indent(package)
    return ET.tostring(package,encoding="utf-8",xml_declaration=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--test-identity",action="store_true")
    mode.add_argument("--identity",type=Path,help="JSON with exact public Partner Center identity fields")
    parser.add_argument("--version",default=STORE_VERSION)
    parser.add_argument("--test-variant",choices=("legacy","native"),default="legacy")
    parser.add_argument("--executable",type=Path,default=ROOT/"dist/EtincellesTokenMeter.exe")
    parser.add_argument("--notices",type=Path,default=ROOT/"dist/THIRD-PARTY-NOTICES.txt")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if not args.test_identity and args.test_variant != "legacy":parser.error("Test variants require --test-identity")
    testing_identity=NATIVE_TEST_IDENTITY if args.test_variant=="native" else TEST_IDENTITY
    identity=testing_identity if args.test_identity else json.loads(args.identity.read_text(encoding="utf-8-sig"))
    xml=manifest(identity,args.version,args.test_identity)
    executable=args.executable.resolve()
    if not executable.is_file():
        parser.error("Build the executable with tools/build_windows.ps1 first")
    suffix="TEST-NOT-FOR-SUBMISSION" if args.test_identity else "STORE"
    output=args.output.resolve() if args.output else ROOT/"dist"/("store-"+suffix)
    # Never delete a previous package or an unrelated directory.
    if output.exists():
        parser.error("Output already exists; archive it before rebuilding: "+str(output))
    layout=output/"layout"
    assets=layout/"Assets"
    if not args.test_identity and identity["Name"] == "EtincellesInc.EtincellesTokenMeter":
        with tempfile.TemporaryDirectory() as work:
            subprocess.run(["powershell.exe", "-NoProfile", "-File", str(ROOT/"tools/build_store_updates.ps1"),
                            "-OutputDirectory", work], check=True)
            layout.mkdir(parents=True)
            shutil.copy2(Path(work)/"StoreUpdates.dll",layout/"StoreUpdates.dll")
    assets.mkdir(parents=True)
    shutil.copy2(executable,layout/executable.name)
    shutil.copy2(ROOT/"LICENSE",layout/"LICENSE.txt")
    notices=args.notices.resolve()
    if not notices.is_file():
        parser.error("Missing bundled third-party license notices")
    shutil.copy2(notices,layout/notices.name)
    (layout/"AppxManifest.xml").write_bytes(xml)
    (layout/"msix-native-only.json").write_text(json.dumps({"owner":"etincelles-msix-native-v1","native_only":True,"activation":"not-configured"}),encoding="utf-8")
    # Use Windows' image encoder only at build time; original brand assets stay unchanged.
    script=output/"make-assets.ps1"
    script.write_text("""param([string]$Source,[string]$Destination)
Add-Type -AssemblyName System.Drawing
$image=[System.Drawing.Image]::FromFile($Source)
try {
 foreach ($item in @(@('StoreLogo.png',50),@('Square44x44Logo.png',44),@('Square150x150Logo.png',150))) {
  $bitmap=New-Object System.Drawing.Bitmap([int]$item[1],[int]$item[1])
  $graphics=[System.Drawing.Graphics]::FromImage($bitmap)
  try {
   $graphics.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
   $graphics.DrawImage($image,0,0,[int]$item[1],[int]$item[1])
   $bitmap.Save((Join-Path $Destination $item[0]),[System.Drawing.Imaging.ImageFormat]::Png)
  } finally { $graphics.Dispose(); $bitmap.Dispose() }
 }
} finally { $image.Dispose() }
""",encoding="utf-8")
    subprocess.run(["powershell.exe","-NoProfile","-File",str(script),str(ROOT/"token_speedometer/assets/etincelles-1024.png"),str(assets)],check=True)
    kits=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Windows Kits/10/bin"
    sdk=sorted(kits.glob("10.*/x64/makeappx.exe"),key=lambda p:tuple(map(int,p.parts[-3].split("."))))
    if not sdk:
        parser.error("Install the Windows SDK MakeAppx packaging tool")
    package=output/("EtincellesTokenMeter-"+args.version+"-x64-"+suffix+".msix")
    subprocess.run([str(sdk[-1]),"pack","/d",str(layout),"/p",str(package),"/o"],check=True)
    record={"test_only":args.test_identity,"identity":identity,"version":args.version,"architecture":"x64",
        "signed":False,"sha256":hashlib.sha256(package.read_bytes()).hexdigest(),"package":package.name}
    (output/"package-info.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(record,indent=2))

if __name__=="__main__":
    main()
