"""Collect licenses of the executable's bundled runtime, without network access."""
import argparse
from importlib import metadata
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]

def main():
    runtime=Path(sys.base_prefix)
    dist=metadata.distribution("pyinstaller")
    copying=next(dist.locate_file(f) for f in dist.files if str(f).endswith("licenses/COPYING.txt"))
    sources=[("OpenSSL 3 - Apache 2.0 (openssl.org)",ROOT/"tools/licenses/OPENSSL-LICENSE.txt"),
             ("CPython and bundled library notices",runtime/"LICENSE.txt"),
             ("Tcl/Tk notices",runtime/"tcl/tk8.6/license.terms"),
             ("PyInstaller bootloader and exception",copying)]
    text="Etincelles Token Meter - bundled runtime notices\nApplication license: MIT (see LICENSE.txt).\n\n"
    yaml_dist=metadata.distribution("PyYAML")
    yaml_license=next(yaml_dist.locate_file(f) for f in yaml_dist.files if str(f).endswith("LICENSE"))
    sources.append(("PyYAML",yaml_license))
    for name,path in sources:
        text+="="*72+"\n"+name+"\n"+"="*72+"\n"+path.read_text(encoding="utf-8")+"\n\n"
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"dist/THIRD-PARTY-NOTICES.txt")
    output=parser.parse_args().output
    output.parent.mkdir(exist_ok=True)
    output.write_text(text,encoding="utf-8")
    print(output.name)

if __name__=="__main__":main()
