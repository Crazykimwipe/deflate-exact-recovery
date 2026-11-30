"""Reproduce kernel witnesses through Python's ordinary ZIP writer, including dynamic Huffman."""
from io import BytesIO
import json
from pathlib import Path
import random
import zipfile
import zlib

from clean_collision import dependency
from mixed import ROOT, crc
from extra_distance import inflate
from certify import read_entry, classify
from fixtures import flip


def archive(plain):
    stream = BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as z:
        info = zipfile.ZipInfo("x",(2020,1,1,0,0,0))
        info.create_system=3
        info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,plain)
    return stream.getvalue()


def payload(arc):
    # ZipInfo's one-byte ASCII name and empty extra field follow a 30-byte local header.
    with zipfile.ZipFile(BytesIO(arc)) as z:
        info=z.getinfo("x")
        assert info.header_offset==0 and arc[:4]==b"PK\x03\x04" and arc[26:30]==b"\x01\x00\x00\x00"
        return arc[31:31+info.compress_size]


def main():
    mask=dependency(13)
    pattern=bytearray(418)
    for j in range(mask.bit_length()):
        pattern[1+13*j]=(mask>>j)&1
    rng=random.Random(18)
    suffix=bytes(rng.randrange(8) for _ in range(96))
    report={}
    for kind,tail in (("fixed",b""),("dynamic",suffix)):
        symbols=(1,3) if kind=="fixed" else (3,4)
        plains=[bytes(t*i for i in pattern)+tail for t in symbols]
        arcs=[archive(p) for p in plains]
        a,b=map(payload,arcs)
        assert (a[0]&7)==(3 if kind=="fixed" else 5)
        assert len(a)==len(b) and len(arcs[0])==len(arcs[1])
        dif=int.from_bytes(a,"little")^int.from_bytes(b,"little")
        assert dif.bit_count()==1 and (int.from_bytes(arcs[0],"little")^int.from_bytes(arcs[1],"little")).bit_count()==1
        target=crc(plains[0]); assert target==crc(plains[1]) and plains[0]!=plains[1]
        sides=[]
        for label,arc,received,p in zip(("a","b"),arcs,(a,b),plains):
            with zipfile.ZipFile(BytesIO(arc)) as z:
                assert z.testzip() is None and z.read("x")==p
            dest=ROOT/"validation/witnesses"/("stock-"+kind+"-"+label+".zip")
            dest.write_bytes(arc)
            n=len(p); vals=set();nonempty=set();reencoded=set();reencoded_one=set();masks=[];stock_masks=[]
            for m in [()]+[(i,) for i in range(8*len(received))]:
                raw=flip(received,m);out=inflate(raw,n)
                if out is None or crc(out)!=target:continue
                vals.add(out);masks.append(list(m))
                if m:nonempty.add(out)
                encoded=archive(out)
                if payload(encoded)==raw:
                    assert encoded==flip(arc,[31*8+bit for bit in m])
                    reencoded.add(out);stock_masks.append(list(m))
                    if m:reencoded_one.add(out)
            e=read_entry(dest,"x",4096)
            info,witnesses=classify(e,radius=1)
            assert info["status"]=="ambiguous" and len(set(witnesses))==2
            assert set(plains)<=reencoded<=vals
            if label=="a":
                assert len(reencoded_one)>=3
            sides.append(dict(side=label,distinct=len(vals),nonempty_distinct=len(nonempty),
                              stock_distinct=len(reencoded),stock_exactly_one=len(reencoded_one),accepted_masks=masks,
                              stock_masks=stock_masks,
                              native_witnesses=info["bit_masks"]))
        report[kind]=dict(zip_bytes=len(arcs[0]),payload_bytes=len(a),output_bytes=len(plains[0]),
                          crc=f"{target:08x}",differing_payload_bit=dif.bit_length()-1,
                          differing_archive_bit=31*8+dif.bit_length()-1,
                          trials_per_side=1+8*len(a),sides=sides)
    print(json.dumps(dict(zlib=zlib.ZLIB_RUNTIME_VERSION,cases=report),indent=2))


if __name__=="__main__":main()
