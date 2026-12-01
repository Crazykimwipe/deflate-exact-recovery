"""Check the three distributed ZIP files and both radius-one repairs offline."""
import hashlib
import json
from zipfile import ZipFile
from mixed import ROOT
from certify import read_entry, classify, replay


def main():
    v=ROOT/"validation"
    expected=json.loads((v/"phase-forensic.json").read_text())
    files=[v/"witnesses"/("dickens-"+name+".zip") for name in ("source","alternate","received")]
    entries=[read_entry(p,"x",4<<20) for p in files]
    assert len({(e.size,e.crc,len(e.data)) for e in entries})==1
    with ZipFile(files[0]) as z: source=z.read("x")
    with ZipFile(files[1]) as z: alternate=z.read("x")
    assert source!=alternate
    assert hashlib.sha256(source).hexdigest()==expected["historical_sha256"]
    assert hashlib.sha256(alternate).hexdigest()==expected["alternative_sha256"]
    received=entries[2]
    for original,mask in ((source,[222054]),(alternate,[127076])):
        assert replay(received,mask)==original
    info,outputs=classify(received,radius=1,seconds=30)
    assert info["status"]=="ambiguous" and set(outputs)=={source,alternate}
    print("Both one-bit repairs recovered the two archived, distinct 77,324-byte plaintexts.")


if __name__=="__main__":main()
