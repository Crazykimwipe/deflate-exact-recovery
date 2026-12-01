"""Enumerate the distinct-root, two-literal repairs of the archived 323,175-byte PDF payload."""
import argparse
import csv
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
from zipfile import ZipFile
import zlib
import numpy as np
from phase_geometry import trace, strict
from phase_verify import Libdeflate
from mixed import ROOT
from fixtures import flip
from certify import classify, read_entry


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("cache",type=Path)
    ap.add_argument("certificate",type=Path);args=ap.parse_args()
    row=next(r for r in json.loads((ROOT/"packers/manifest.json").read_text()) if r["id"]=="zipfile-pdf")
    path=ROOT/"packers/cases"/row["archive"]; arc=path.read_bytes()
    digest=lambda b:hashlib.sha256(b).hexdigest()
    assert digest(arc)==row["zip_sha256"]
    entry=read_entry(path,row["entry"],4<<20)
    info,first=classify(entry,radius=2,seconds=8)
    assert info["status"]=="ambiguous" and len(set(first))==2
    with ZipFile(BytesIO(arc)) as z: h=z.getinfo(row["entry"]).header_offset
    offset=h+30+sum(struct.unpack_from("<HH",arc,h+26))
    base=strict(entry.data,entry.size)
    if base is None: raise ValueError("expected parseable received payload")
    ends,cross,edits=trace(args.cache.resolve(),entry.data,entry.size)
    needed=zlib.crc32(base)^entry.crc
    order=np.argsort(edits[:,2],kind="stable"); sig=edits[order,2]
    keys=edits[:,2]^needed
    lo=np.searchsorted(sig,keys,side="left");hi=np.searchsorted(sig,keys,side="right")
    values=set(); inflater=Libdeflate()
    # The classifier and syndrome join above used only this received entry.
    original=(ROOT/"packers/originals"/row["original"]).read_bytes()
    assert digest(original)==row["original_sha256"]
    seen_original=False; listed=set()
    try:
        with args.certificate.open("w",newline="") as f:
            out=csv.writer(f,lineterminator="\n");out.writerow(("bit1","bit2","plaintext_sha256"))
            for a in np.flatnonzero(lo!=hi):
                for b in order[lo[a]:hi[a]]:
                    if a>=b or edits[a,1]==edits[b,1]: continue
                    m=(int(edits[a,0]),int(edits[b,0]))
                    repaired=flip(entry.data,m)
                    x=inflater(repaired,entry.size)
                    assert x==strict(repaired,entry.size) and zlib.crc32(x)==entry.crc
                    with ZipFile(BytesIO(arc[:offset]+repaired+arc[offset+len(repaired):])) as z:
                        assert z.read(row["entry"])==x
                    sha=digest(x);assert sha not in values;values.add(sha);listed.add(m)
                    out.writerow((*m,sha));seen_original|=x==original
    finally:
        inflater.free(inflater.ctx)
    assert all(tuple(sorted(m)) in listed for m in info["bit_masks"])
    assert strict(flip(entry.data,row["bits"]),entry.size)==original
    print(json.dumps(dict(source="zipfile-pdf",received_sha256=digest(arc),blocks=len(ends),
        compressed=len(entry.data),size=entry.size,cross_block_copy_bytes=cross,
        literal_edits=len(edits),all_verified_distinct_literal_pairs=len(values),
        original_in_literal_list=seen_original,distinct_lower=len(values)+(not seen_original),
        original_mask=row["bits"],first_two=info["bit_masks"],time_to_ambiguity_s=info["seconds"],
        certificate_sha256=digest(args.certificate.read_bytes())),indent=2))


if __name__=="__main__":main()
