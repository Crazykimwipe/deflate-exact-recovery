"""Deliver the ordinary deadline exception immediately after saving the first witness."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from mixed import ROOT, replace


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for f in ("zipcert.cpp","deflate_tokens.hpp","layout_crc.inc","literal_roots.hpp","single_edit.inc","certify.py","extra_distance.py"):
            shutil.copyfile(ROOT/f,work/f)
        path=work/"zipcert.cpp"
        saved="first_out.assign(out.begin(),out.begin()+size);"
        path.write_text(replace(path.read_text(),saved,saved+"\n        throw Deadline{};"))
        subprocess.run(["g++","-O2","-std=c++17","-fPIC","-shared","zipcert.cpp","-lz","-o","zipcert.so"],cwd=work,check=True)
        inputs=[ROOT/"validation/witnesses/clean-a.zip",ROOT/"bench/cases/stored-block-uniform.zip"]
        for arc in inputs:
            dest=work/"extracted"
            p=subprocess.run([sys.executable,"certify.py",str(arc),"--extract",str(dest)],cwd=work,
                             text=True,capture_output=True,check=True)
            r=json.loads(p.stdout)
            assert r["status"]=="incomplete" and len(r["bit_masks"])==1 and not dest.exists()
            print(arc.name,r["status"],r["bit_masks"])


if __name__=="__main__":
    main()
