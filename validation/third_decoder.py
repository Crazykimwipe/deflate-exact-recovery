"""Audit independent, exact-size raw inflaters; retain semantic disagreements."""
import ctypes as C
from ctypes.util import find_library
from itertools import combinations
import json
import subprocess
from collections import Counter
from mixed import ROOT, cases, crc
from extra_distance import inflate
from fixtures import flip
from certify import read_entry
from clean_collision import huff
from header_count import dynamic_count


def main():
    lib=C.CDLL(find_library("deflate") or "libdeflate.so.0")
    lib.libdeflate_alloc_decompressor.restype=C.c_void_p
    ctx=lib.libdeflate_alloc_decompressor()
    if not ctx: raise MemoryError()
    fun=lib.libdeflate_deflate_decompress_ex
    fun.argtypes=[C.c_void_p,C.c_char_p,C.c_size_t,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t),C.POINTER(C.c_size_t)]
    def dec(data,n):
        buf=C.create_string_buffer(n+1);used=C.c_size_t();out=C.c_size_t()
        rc=fun(ctx,data,len(data),buf,n+1,C.byref(used),C.byref(out))
        if rc==0 and used.value==len(data) and out.value==n:return buf.raw[:n]
    counters=Counter();diffs=[]
    for name,raw,n,_ in cases():
        for d in range(3):
            for m in combinations(range(len(raw)*8),d):
                blob=flip(raw,m);a=inflate(blob,n);b=dec(blob,n);counters[name]+=1
                if a!=b:
                    declared, emitted = dynamic_count(blob)
                    assert a is None and b is not None and emitted > declared
                    diffs.append(dict(case=name,mask=m,raw=blob.hex(),py=None,lib=b.hex(),
                                      declared=declared,emitted=emitted))
    e=read_entry(ROOT/"validation/witnesses/clean-a.zip",None,1024)
    base=int.from_bytes(e.data,"little");family=set()
    for literal in range(144):
        encoded=sum(bit<<k for k,bit in enumerate(huff(literal)))
        data=((base&~(255<<3))|(encoded<<3)).to_bytes(len(e.data),"little")
        a=inflate(data,e.size);b=dec(data,e.size)
        assert a is not None and a==b and crc(a)==e.crc
        family.add(a)
    assert len(family)==144
    lib.libdeflate_free_decompressor.argtypes=[C.c_void_p];lib.libdeflate_free_decompressor(ctx)
    print(json.dumps(dict(version=subprocess.check_output(["dpkg-query","-W","libdeflate0"],text=True).strip(),
                          counts=counters,disagreements=diffs,literal_family=len(family)),indent=2))


if __name__=="__main__":main()
