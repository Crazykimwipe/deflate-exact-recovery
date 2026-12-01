"""Full plaintext-set differential audit. Run on Linux with g++ and zlib."""
import ctypes as C
import hashlib
import json
import random
import subprocess
import sys
import tempfile
from collections import defaultdict, Counter
from itertools import combinations
from pathlib import Path
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from extra_distance import inflate
from fixtures import deflate, flip, multi, unusual_distances, AMBIGUOUS


def crc(data):
    v=0xffffffff
    for x in data:
        v^=x
        for _ in range(8):
            v=(v>>1)^(0xedb88320 if v&1 else 0)
    return v^0xffffffff


def replace(src,old,new):
    if src.count(old)!=1: raise ValueError(old)
    return src.replace(old,new)


def instrument(folder):
    src=(ROOT/"zipcert.cpp").read_text()
    layout=(ROOT/"layout_crc.inc").read_text()
    pre='''using Observer=void(*)(int,int,int,const uint8_t*,int);
static Observer observer;
static int policy, route, mutant;
extern "C" void configure(Observer f,int p,int m){observer=f;policy=p;mutant=m;route=0;}
'''
    src=replace(src,"struct Mask {",pre+"struct Mask {")
    src=replace(src,"        if (found && std::equal(first_out.begin(),first_out.end(),out.begin())) return;",
                """        if (observer) { observer(mask.first,mask.second,route,out.data(),size); return; }
        if (found && std::equal(first_out.begin(),first_out.end(),out.begin())) return;""")
    layout=replace(layout,"if (symbols>=2*1024*1024)", "if ((policy==1 && symbols>=4) || (policy==2 && bit%2==0) || symbols>=2*1024*1024)")
    src=replace(src,"verify(mask.add(bit).add(j));",'''route=0;
                    if (expected_layout && !layout.by_bit.empty()) {
                        bool firstIndexed=layout.by_bit[bit]>=0;
                        bool secondIndexed=layout.by_bit[j]>=0 && layout.edits[layout.by_bit[j]].begin==p;
                        if (firstIndexed!=secondIndexed) route=firstIndexed ? 1 : 2;
                    }
                    if (!mutant || mutant!=route) verify(mask.add(bit).add(j));
                    route=0;''')
    for name in ("deflate_tokens.hpp","literal_roots.hpp","single_edit.inc"):
        (folder/name).write_bytes((ROOT/name).read_bytes())
    for name,data in (("zipcert.cpp",src),("layout_crc.inc",layout)):
        (folder/name).write_text(data)
    subprocess.run(["g++","-O2","-std=c++17","-fPIC","-shared","zipcert.cpp","-lz","-o","audit.so"],cwd=folder,check=True)
    return C.CDLL(str(folder/"audit.so"))


def reference(blob,n):
    sets=defaultdict(set)
    for d in range(3):
        for pair in combinations(range(8*len(blob)),d):
            out=inflate(flip(blob,pair),n)
            if out is not None: sets[crc(out)].add(out)
    return sets


def cases():
    yield "fixed-short",deflate(b"ABCD",strategy=zlib.Z_FIXED),4,True
    yield "fixed-copy",deflate(b"abcabcabcd",strategy=zlib.Z_FIXED),10,True
    yield "dynamic",deflate(bytes(range(8))*6,strategy=zlib.Z_HUFFMAN_ONLY),48,False
    yield "stored",deflate(b"WXYZ",0),4,False
    yield "multiblock",multi(b"ABABABA"),7,False
    yield "extended-hdist",unusual_distances(32),1,False
    yield "invalid",b"\x07",6,True
    yield "collision",AMBIGUOUS,105,False
    yield "seven-plaintexts",bytes.fromhex("63604000201b4ca288c16888382a098200"),65,False
    rng=random.Random(73161)
    for k in range(24):
        data=bytes(rng.randrange(65,70) for _ in range(3+k%9))
        raw=deflate(data,[0,1,6,9][k%4])
        yield f"seed-{k:02}",flip(raw,rng.sample(range(len(raw)*8),k%4)),len(data),False


def main():
    rows=[]; fingerprints=[]
    with tempfile.TemporaryDirectory() as td:
        lib=instrument(Path(td))
        cb=C.CFUNCTYPE(None,C.c_int,C.c_int,C.c_int,C.c_void_p,C.c_int)
        lib.configure.argtypes=[cb,C.c_int,C.c_int]
        fn=lib.certify_payload
        fn.argtypes=[C.c_char_p,C.c_int,C.c_int,C.c_uint32,C.c_int,C.c_double,C.c_int,C.POINTER(C.c_int),C.POINTER(C.c_uint64)]
        for name,raw,n,all_keys in cases():
            refs=reference(raw,n)
            keys=sorted(refs)
            if not all_keys and len(keys)>24: keys=random.Random(739).sample(keys,24)
            if name=="collision": keys.append(0xcfec2b9b)
            if name=="seven-plaintexts": keys.append(0x1dcdf777)
            keys=sorted(set(keys)|{0xabc12457})
            for policy in (0,1,2):
                mixed=Counter()
                mutations=set()
                example={}
                for target in keys:
                    def run(m):
                        actual=set(); routed=defaultdict(list)
                        @cb
                        def observe(i,j,r,buf,length):
                            actual.add(C.string_at(buf,length))
                            if r: routed[r].append([i,j])
                        lib.configure(observe,policy,m)
                        status=fn(raw,len(raw),n,target,2,60,0,(C.c_int*5)(),(C.c_uint64*12)())
                        assert status==0,(name,target,status)
                        return actual,routed
                    got,paths=run(0)
                    if got!=refs.get(target,set()):
                        raise AssertionError((name,raw.hex(),policy,target,got,refs.get(target)))
                    for side,witness in paths.items():
                        mixed[side]+=len(witness)
                        if side not in mutations and run(side)[0]!=got:
                            mutations.add(side); example[side]=[target,witness[0]]
                rows.append(dict(case=name,policy=policy,raw=raw.hex(),size=n,targets=len(keys),
                             reachable_targets=len(refs),tested_ambiguous=sum(len(refs.get(k,()))>1 for k in keys),
                             first_only=mixed[1],second_only=mixed[2],killed=sorted(mutations),examples=example))
            for target in keys:
                ordered=sorted(refs.get(target,()))
                fingerprint=hashlib.sha256()
                fingerprint.update(len(ordered).to_bytes(8,"little"))
                for plain in ordered:
                    fingerprint.update(len(plain).to_bytes(8,"little"))
                    fingerprint.update(plain)
                fingerprints.append(dict(case=name,target=f"{target:08x}",size=n,
                                         distinct=len(ordered),sha256=fingerprint.hexdigest()))
    assert all(any(i in r["killed"] and r["policy"]>0 for r in rows) for i in (1,2))
    (ROOT/"validation/set-digests.jsonl").write_text("".join(json.dumps(row)+"\n" for row in fingerprints))
    print(json.dumps(rows,indent=2))


if __name__=="__main__": main()
