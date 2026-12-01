"""Reproduce and score the selected, ambiguous two-original case on a fresh directory."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile
import zlib
from mixed import ROOT
from phase_inputs import sha
from certify import read_entry,classify


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("zip_repair",type=Path)
    tool=ap.parse_args().zip_repair.resolve()
    assert sha(tool.read_bytes())=="a78947ae0e26027d3233de2f369106027dce80efebf28ba68bd75623f6562fc3"
    base=ROOT/"validation/witnesses"
    sides=[]
    for side in ("source","alternate"):
        with ZipFile(base/("dickens-"+side+".zip")) as z: sides.append(z.read("x"))
    assert sides[0]!=sides[1] and zlib.crc32(sides[0])==zlib.crc32(sides[1])
    case=base/"dickens-received.zip"
    result,outs=classify(read_entry(case,"x",4<<20),radius=1,seconds=12)
    assert result["status"]=="ambiguous" and set(outs)==set(sides)
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td); target=folder/"recovered"; receipt=folder/"received.zip"
        receipt.write_bytes(case.read_bytes())
        p=subprocess.run([sys.executable,str(tool),str(receipt),"x","-o",str(target)],cwd=folder,
                         capture_output=True,timeout=30)
        data=target.read_bytes()
        assert p.returncode==0 and data==sides[1]
    print(json.dumps(dict(historical_sha256=sha(sides[0]),alternative_sha256=sha(sides[1]),
              comparator_sha256=sha(data),exit=p.returncode,crc32=f"{zlib.crc32(data):08x}",
              file_size=len(data),verified_masks=result["bit_masks"],classifier=result["status"]),indent=2))


if __name__=="__main__":main()
