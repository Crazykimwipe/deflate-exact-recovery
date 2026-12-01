"""Independent bit-serial radius-one tests for complete recovery and full CRC spectra."""
import argparse
import ctypes as C
from collections import defaultdict
import json
from pathlib import Path
import random
import subprocess
import tempfile
import zlib
from mixed import cases, crc, instrument, ROOT
from extra_distance import inflate
from fixtures import flip
from phase_geometry import trace


def corpus():
    rng=random.Random(124231)
    for name,raw,n,_ in cases(): yield name,raw,n
    for i in range(24):
        n=12+2*i
        x=bytes(rng.choice([0,1,2,65,66,67]) for _ in range(n//2))
        plain=(x+x)[:n]
        co=zlib.compressobj(6,zlib.DEFLATED,-15)
        p=1+i%max(1,len(x)-1)
        raw=co.compress(plain[:p])+co.flush(zlib.Z_BLOCK)
        raw+=co.compress(plain[p:len(x)])+co.flush(zlib.Z_BLOCK)
        raw+=co.compress(plain[len(x):])+co.flush()
        yield f"blocks-{i}",raw,len(plain)
        yield f"changed-{i}",flip(raw,[rng.randrange(len(raw)*8)]),len(plain)
        yield f"bad-size-{i}",raw,len(plain)+(-1 if i%2 else 1)
        yield f"bad-end-{i}",raw+b"\0" if i%2 else raw[:-1],len(plain)


def main():
    with tempfile.TemporaryDirectory() as folder:
        here=Path(folder); lib=instrument(here)
        for name in ("single_spectrum","root_trace"):
            subprocess.run(["g++","-O2","-std=c++17",str(ROOT/"validation"/(name+".cpp")),
                            "-lz","-o",str(here/name)],check=True)
        callback=C.CFUNCTYPE(None,C.c_int,C.c_int,C.c_int,C.c_void_p,C.c_int)
        fn=lib.certify_payload
        fn.argtypes=[C.c_char_p,C.c_int,C.c_int,C.c_uint32,C.c_int,C.c_double,C.c_int,
                     C.POINTER(C.c_int),C.POINTER(C.c_uint64)]
        lib.configure.argtypes=[callback,C.c_int,C.c_int]
        centers=targets=total_masks=spectra=recorded=literal=0
        for name,raw,n in corpus():
            centers+=1
            expected=defaultdict(set); original=inflate(raw,n); changed={}
            for bit in range(-1,8*len(raw)):
                mask=[] if bit<0 else [bit]
                x=inflate(flip(raw,mask),n); total_masks+=1
                if x is None: continue
                value=crc(x); expected[value].add(x)
                if bit>=0 and original is not None and x!=original:
                    changed[bit]=value^crc(original)
            for target in set(expected)|{0x122602}:
                actual=set()
                @callback
                def observe(i,j,route,buf,size):
                    actual.add(C.string_at(buf,size))
                lib.configure(observe,0,0)
                rc=fn(raw,len(raw),n,target,1,15,0,(C.c_int*5)(),(C.c_uint64*12)())
                assert rc==0 and actual==expected[target],(name,target,rc,actual,expected[target])
                targets+=1
            if original is None: continue
            run=subprocess.check_output([str(here/"single_spectrum"),str(n)],input=raw)
            import struct
            pairs=list(struct.iter_unpack("<II",run))
            assert len(pairs)==len(set(i for i,_ in pairs))
            assert dict(pairs)==changed,(name,dict(pairs).items()^changed.items())
            _,_,edits=trace(here,raw,n)
            for bit,root,s in edits: assert changed[int(bit)]==int(s)
            spectra+=1; recorded+=len(pairs); literal+=len(edits)
    print(json.dumps(dict(centers=centers,exhaustive_masks=total_masks,plaintext_sets=targets,
                      full_spectra=spectra,verified_spectrum_entries=recorded,literal_entries=literal),indent=2))


if __name__=="__main__":main()
