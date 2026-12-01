"""A paired, cumulative ablation on predetermined standard-corpus two-bit trials."""
import argparse
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
from mixed import ROOT, replace
from fixtures import flip
from benchmark import measured
from phase_verify import CheckEntry
from certify import read_entry, replay

MODES=("brute","prefix","suffix","history","crc-replay","interaction","multiblock")


def build(work,mode):
    dest=work/mode; dest.mkdir()
    for n in ("zipcert.cpp","layout_crc.inc","single_edit.inc","literal_roots.hpp",
              "deflate_tokens.hpp","certify.py","extra_distance.py"):
        shutil.copyfile(ROOT/n,dest/n)
    path=dest/"zipcert.cpp"; s=path.read_text()
    if mode!="multiblock":
        s="#define ZIPCERT_DISABLE_LITERAL_PROBE\n"+s
        s=replace(s,"else if (!(type&1) && left==1 && mask.first>=0 &&","else if (false && !(type&1) && left==1 && mask.first>=0 &&")
    if mode=="prefix":
        s=replace(s,"else s.fast(radius);","else s.generic(0,radius,{},true);")
    if mode in ("suffix","history"):
        s=replace(s,"if (group && expected_layout) group=layout.init",
                     "if (expected_layout) group=false;\n    if (group && expected_layout) group=layout.init")
    if mode=="suffix": s=replace(s,"if (p>(*it)[2])","if (false && p>(*it)[2])")
    if mode=="crc-replay":
        p=dest/"layout_crc.inc"
        p.write_text(replace(p.read_text(),"const auto& b=edits[j];","const auto& b=edits[j]; hit(a.bit,b.bit); continue;"))
    path.write_text(s)
    subprocess.run(["g++","-O3","-std=c++17","-fPIC","-shared","zipcert.cpp","-lz","-o","zipcert.so"],cwd=dest,check=True)
    return dest


def main():
    ap=argparse.ArgumentParser();ap.add_argument("cache",type=Path);ap.add_argument("output",type=Path)
    args=ap.parse_args(); src=args.cache.resolve()/"entries"; here=Path(__file__).parent
    rows=list(map(json.loads,(here/"phase-geometry.jsonl").read_text().splitlines()))
    rng=random.Random(122604)
    with tempfile.TemporaryDirectory() as td,args.output.open("w") as out:
        work=Path(td); dirs={m:build(work,m) for m in MODES}
        for r in rows:
            if not (r["extent"] in ("pilot160","1k","30k") or r["source"]=="grammar.lsp"):continue
            key=r["key"]; raw=(src/(key+".raw")).read_bytes(); orig=(src/(key+".plain")).read_bytes()
            p=sorted(random.Random("ablate/"+key).sample(range(len(raw)*8),2))
            arc=work/"observed.zip"; arc.write_bytes(CheckEntry((src/(key+".zip")).read_bytes(),orig).changed(p))
            entry=read_entry(arc,"x",64<<20)
            order=list(MODES);rng.shuffle(order)
            for mode in order:
                path=dirs[mode]; budget=1.0
                cmd=[sys.executable,str(path/"certify.py"),str(arc),"x","--seconds",str(budget),
                     "--engine","brute" if mode=="brute" else "fast"]
                wall,rss,rc,killed=measured(cmd,5,work/"stdout",work/"stderr",work)
                assert not killed and rc==0,(key,mode,(work/"stderr").read_text())
                info=json.loads((work/"stdout").read_text()); outs=[replay(entry,m) for m in info["bit_masks"]]
                assert info["status"]!="none" and (info["status"]!="unique" or outs==[orig])
                out.write(json.dumps(dict(key=key,mode=mode,damage=p,wall=wall,peak_kib=rss,
                                          budget=budget,**info),separators=(",",":"))+"\n");out.flush()


if __name__=="__main__":main()
