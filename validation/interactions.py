"""Pair-level predictions versus independent expansions, with three perturbations."""
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import zlib
from mixed import ROOT,crc,replace
from extra_distance import inflate
from fixtures import flip,deflate
from certify import read_entry


def samples():
    e=read_entry(ROOT/"examples/copy-interaction.zip",None,4096)
    yield "fixed",e.data,e.size
    for key,p in (("skew",b"abacabad"*16),("balanced",bytes(range(8))*8)):
        yield key,deflate(p,strategy=zlib.Z_HUFFMAN_ONLY),len(p)
    for seed in (413,921):
        rng=random.Random(seed)
        for n in range(7,100):
            words=[rng.choice((b"abababa",b"cabba",b"acacac",b"babb",b"aaaaaaa",b"abc")) for _ in range(n)]
            raw=deflate(b"".join(words)); size=sum(map(len,words))
            if raw[0]&7==5:
                yield str(seed),raw,size
                break
        else: raise ValueError("no dynamic block")


def main():
    result={}; truth={}
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        for name in ("certify.py","extra_distance.py","deflate_tokens.hpp","literal_roots.hpp","single_edit.inc","zipcert.cpp"):
            shutil.copyfile(ROOT/name,w/name)
        p=w/"zipcert.cpp";p.write_text("#include <cstdio>\n"+p.read_text())
        code=(ROOT/"layout_crc.inc").read_text()
        at="auto row=by_crc.find(wanted^a.syndrome);"
        code=replace(code,at,'''for (int k=i+1;k<int(edits.size());++k) {
            const auto& b=edits[k]; if(b.begin>=a.join && marked[k]!=i)
                std::fprintf(stderr,"%d %d %u %u\\n",a.bit,b.bit,a.syndrome^b.syndrome,0u);
        }
        '''+at)
        at="uint32_t cross=effect(b,trace.parent,weights,delta.data());"
        code=replace(code,at,at+' std::fprintf(stderr,"%d %d %u %u\\n",a.bit,b.bit,a.syndrome^b.syndrome,cross);')
        for mode in ("full","parent-off","child-guard-off"):
            s=code
            if mode=="parent-off": s=replace(s,"if (pred>=e.start)","if (false && pred>=e.start)")
            if mode=="child-guard-off": s=replace(s,"if (c>=a.start+int(a.after.size()))","if (true)")
            (w/"layout_crc.inc").write_text(s)
            subprocess.run(["g++","-std=c++17","-O2","-fPIC","-shared","zipcert.cpp","-lz","-o","zipcert.so"],cwd=w,check=True)
            for name,raw,n in samples():
                cmd="from certify import *; e=Entry(bytes.fromhex(sys.argv[1]),int(sys.argv[2]),0xabc12457); print(json.dumps(classify(e,seconds=60)[0]))"
                r=subprocess.run([sys.executable,"-c",cmd,raw.hex(),str(n)],cwd=w,capture_output=True,text=True,check=True)
                info=json.loads(r.stdout); assert info["status"] in ("none","unique")
                base=crc(inflate(raw,n));seen=set();wrong=0;linear_wrong=0
                for line in r.stderr.splitlines():
                    i,j,syn,cross=map(int,line.split());key=(name,i,j)
                    assert i<j and key not in seen;seen.add(key)
                    if mode=="full":
                        y=inflate(flip(raw,[i,j]),n);assert y is not None
                        truth[key]=crc(y)^base
                    actual=truth[key];wrong+=actual!=(syn^cross);linear_wrong+=actual!=syn
                if mode=="full": assert not wrong and len(seen)==info["counters"]["layout_pairs_covered"]
                assert len(seen)==sum(k[0]==name for k in truth)
                result.setdefault(name,dict(raw=raw.hex(),size=n,pairs=len(seen)))[mode]=wrong
                if mode=="full":result[name]["cross-off"]=linear_wrong
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
