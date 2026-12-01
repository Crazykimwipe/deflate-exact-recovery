"""Check the 720 supplied PDF repairs from the received archive and mask list alone."""
import csv
import hashlib
from io import BytesIO
import json
import struct
from zipfile import ZipFile
import zlib
from mixed import ROOT
from phase_verify import Libdeflate


def main():
    v=ROOT/"validation"
    meta=json.loads((v/"phase-pdf.json").read_text())
    cert=v/"pdf-witnesses.csv"
    digest=lambda b:hashlib.sha256(b).hexdigest()
    assert digest(cert.read_bytes())==meta["certificate_sha256"]
    received=(ROOT/"packers/cases/zipfile-pdf.zip").read_bytes()
    assert digest(received)==meta["received_sha256"]
    with ZipFile(BytesIO(received)) as z:
        info,=z.infolist()
    h=info.header_offset; off=h+30+sum(struct.unpack_from("<HH",received,h+26))
    seen=set(); masks=set(); independent=Libdeflate()
    try:
        with cert.open() as f:
            for row in csv.DictReader(f):
                a,b=int(row["bit1"]),int(row["bit2"])
                assert 0<=a<b<8*info.compress_size and (a,b) not in masks
                masks.add((a,b))
                arc=bytearray(received)
                for bit in (a,b):arc[off+bit//8]^=1<<(bit%8)
                raw=bytes(arc[off:off+info.compress_size])
                actual=independent(raw,info.file_size)
                with ZipFile(BytesIO(arc)) as z: assert z.read(info.filename)==actual
                assert zlib.crc32(actual)==info.CRC
                sha=digest(actual)
                assert sha==row["plaintext_sha256"] and sha not in seen
                seen.add(sha)
    finally:
        independent.free(independent.ctx)
    assert len(seen)==meta["distinct_lower"]==720
    print("720 distinct output byte strings verified at exactly two compressed flips.")


if __name__=="__main__":main()
