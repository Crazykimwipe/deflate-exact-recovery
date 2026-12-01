"""Verify all disclosed corpus witnesses without the solver, trace or syndrome index."""
import argparse
import ctypes as C
from ctypes.util import find_library
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from zipfile import ZipFile
import zlib


class CheckEntry:
    def __init__(self,archive,plain):
        self.archive = archive
        self.plain = plain
        with ZipFile(BytesIO(archive)) as z:
            info = z.getinfo("x")
            assert info.compress_type==8 and z.read(info)==plain
        h = info.header_offset
        assert archive[h:h+4]==b"PK\x03\x04"
        self.offset = h+30+sum(struct.unpack_from("<HH",archive,h+26))
        self.n = info.compress_size
        self.crc = info.CRC

    def changed(self,mask):
        assert len(set(mask))==len(mask) and all(0<=i<8*self.n for i in mask)
        arc = bytearray(self.archive)
        for i in mask: arc[self.offset+i//8] ^= 1<<(i%8)
        return arc

    def read(self,mask,independent):
        arc = self.changed(mask)
        raw = bytes(arc[self.offset:self.offset+self.n])
        d = zlib.decompressobj(-15)
        decoded = d.decompress(raw,len(self.plain)+1)
        assert d.eof and not d.unused_data and not d.unconsumed_tail
        with ZipFile(BytesIO(arc)) as z:
            assert z.read("x")==decoded
        assert len(decoded)==len(self.plain) and zlib.crc32(decoded)==self.crc
        assert independent(raw,len(decoded))==decoded
        return decoded


class Libdeflate:
    def __init__(self):
        lib=C.CDLL(find_library("deflate") or "libdeflate.so.0")
        lib.libdeflate_alloc_decompressor.restype=C.c_void_p
        self.ctx=lib.libdeflate_alloc_decompressor()
        if not self.ctx: raise MemoryError()
        self.decode=lib.libdeflate_deflate_decompress_ex
        self.decode.argtypes=[C.c_void_p,C.c_char_p,C.c_size_t,C.c_void_p,C.c_size_t,
                              C.POINTER(C.c_size_t),C.POINTER(C.c_size_t)]
        self.free=lib.libdeflate_free_decompressor
        self.free.argtypes=[C.c_void_p]

    def __call__(self,raw,n):
        buf=C.create_string_buffer(n+1)
        used=C.c_size_t(); size=C.c_size_t()
        assert self.decode(self.ctx,raw,len(raw),buf,n+1,C.byref(used),C.byref(size))==0
        assert used.value==len(raw) and size.value==n
        return buf.raw[:n]


def xor(a,b):
    return sorted(set(a)^set(b))


def verify(cache,here,trials):
    inflate=Libdeflate()
    counts=dict(sources=0,silent=0,literal_subset=0,midpoint=0,solver_ambiguous=0,solver_witnesses=0,unzip=0)
    reps=[]
    try:
        geometries = [json.loads(l) for l in (here/"phase-geometry.jsonl").read_text().splitlines()]
        spectra = {r["key"]:r for r in map(json.loads,(here/"phase-spectrum.jsonl").read_text().splitlines())}
        decisions={}
        for file in trials:
            for line in file.read_text().splitlines():
                row=json.loads(line)
                decisions.setdefault(row["key"],[]).append(row)
        for row in geometries:
            key=row["key"]; work=cache/"entries"
            check=CheckEntry((work/(key+".zip")).read_bytes(),(work/(key+".plain")).read_bytes())
            counts["sources"]+=1
            silent=spectra[key]["silent_masks"]
            assert set(map(tuple,row["silent_masks"]))<=set(map(tuple,silent))
            counts["literal_subset"]+=len(row["silent_masks"])
            for mask in silent:
                assert 1<=len(mask)<=2 and check.read(mask,inflate)!=check.plain
                counts["silent"]+=1
            for p,q in row["midpoints"]:
                assert len(p)==len(q)==2 and p!=q
                assert check.read(xor(p,q),inflate)!=check.plain
                counts["midpoint"]+=1
            for case in decisions.get(key,[]):
                p=case["damage"]
                outs=[]
                for repair in case["bit_masks"]:
                    assert len(repair)<=case["radius"] and len(set(repair))==len(repair)
                    outs.append(check.read(xor(p,repair),inflate))
                assert len(set(outs))==len(outs)
                counts["solver_witnesses"]+=len(outs)
                if case["status"]=="ambiguous":
                    assert len(outs)==2
                    counts["solver_ambiguous"]+=1
                if case["status"]=="unique": assert outs==[check.plain]
            if key=="dickens-30k-zlib":
                pair=min(silent)
                for label,mask in (("source",[]),("alternate",pair),("received",pair[1:])):
                    path=here/"witnesses"/("dickens-"+label+".zip")
                    path.write_bytes(check.changed(mask))
                    good=subprocess.run(["unzip","-tqq",str(path)],capture_output=True).returncode==0
                    assert good==(label!="received" or len(pair)==1)
                    counts["unzip"]+=1
                reps.append(dict(key=key,endpoint=pair,received=pair[1:]))
    finally:
        inflate.free(inflate.ctx)
    return dict(counts=counts,representative=reps)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache",type=Path)
    ap.add_argument("--trials",type=Path,nargs="*",default=[])
    args=ap.parse_args()
    print(json.dumps(verify(args.cache,Path(__file__).parent,args.trials),indent=2))


if __name__=="__main__":main()
