"""Fixed workload and sound ablations. Linux; takes a built zip-repair script."""
import argparse
import hashlib
import json
import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import zlib
from mixed import ROOT, replace
from benchmark import measured, received_state
from certify import read_entry,replay
from fixtures import container,deflate,flip,multi

HERE=Path(__file__).resolve().parent
BUDGET=2.0
SEED=731620
ENGINES=("full","unpruned","zip-repair","frontier","forest","history-off","cross-replay")


def workload():
    rng=random.Random(SEED)
    for key in ("ranks","square","lean","python","paper","sensor"):
        orig=(ROOT/"bench/originals"/key).read_bytes()
        for setting in ("default1","default9","fixed","multi"):
            raw=multi(orig) if setting=="multi" else deflate(orig,1 if setting=="default1" else 9,
                                            zlib.Z_FIXED if setting=="fixed" else zlib.Z_DEFAULT_STRATEGY)
            for label,d in (("clean",0),("one",1),("two",2)):
                mask=sorted(rng.sample(range(8*len(raw)),d))
                if setting=="multi" and d==2: mask=[1,rng.randrange(8*len(raw)//2,8*len(raw))]
                yield key+"-"+setting+"-"+label,container(flip(raw,mask),len(orig),zlib.crc32(orig)),orig,mask
    for r in json.loads((ROOT/"packers/manifest.json").read_text()):
        yield r["id"],(ROOT/"packers/cases"/r["archive"]).read_bytes(),(ROOT/"packers/originals"/r["original"]).read_bytes(),r["bits"]
    for name in ("three-flips","ambiguity","clean-a","invalid","stored-block-uniform"):
        file={"three-flips":ROOT/"examples/three-flips.zip","ambiguity":ROOT/"bench/cases/ambiguity.zip",
              "stored-block-uniform":ROOT/"bench/cases/stored-block-uniform.zip"}.get(name,HERE/"witnesses"/(name+".zip"))
        orig=(ROOT/"bench/originals/stored-block").read_bytes() if name=="stored-block-uniform" else None
        yield name,file.read_bytes(),orig,None


def build(folder,mode):
    folder.mkdir()
    for f in ("zipcert.cpp","deflate_tokens.hpp","layout_crc.inc","literal_roots.hpp","single_edit.inc","certify.py","extra_distance.py"):
        shutil.copyfile(ROOT/f,folder/f)
    path=folder/"zipcert.cpp";s=path.read_text()
    s=replace(s,"void save(Mask mask) {",'''void save(Mask mask) {
        if (!found) { std::fprintf(stderr,"first=%.9f\\n",std::chrono::duration<double>(
            std::chrono::system_clock::now().time_since_epoch()).count()); std::fflush(stderr); }''')
    if mode=="frontier":
        s=replace(s,"if (bits>1024*1024)","if (true)")
    elif mode=="forest":
        s=replace(s,"if (group && expected_layout) group=layout.init","if (expected_layout) group=false;\n    if (group && expected_layout) group=layout.init")
    elif mode=="history-off":
        s=replace(s,"if (p>(*it)[2])","if (false && p>(*it)[2])")
    elif mode=="cross-replay":
        p=folder/"layout_crc.inc";p.write_text(replace(p.read_text(),"const auto& b=edits[j];","const auto& b=edits[j]; hit(a.bit,b.bit); continue;"))
    path.write_text("#include <cstdio>\n"+s)
    subprocess.run(["g++","-O3","-std=c++17","-shared","-fPIC","zipcert.cpp","-lz","-o","zipcert.so"],cwd=folder,check=True)


def main():
    ap=argparse.ArgumentParser();ap.add_argument("competitor",type=Path)
    ap.add_argument("--refresh-competitor",action="store_true",
                    help="Replace comparator rows only, preserving measured classifier runs")
    args=ap.parse_args()
    competitor=args.competitor.resolve()
    assert hashlib.sha256(competitor.read_bytes()).hexdigest()=="a78947ae0e26027d3233de2f369106027dce80efebf28ba68bd75623f6562fc3"
    rng=random.Random(SEED+1)
    with tempfile.TemporaryDirectory() as td:
        w=Path(td); runtimes={}
        for mode in (() if args.refresh_competitor else ("full","frontier","forest","history-off","cross-replay")):
            runtimes[mode]=w/mode; build(w/mode,mode)
        rows=list(workload()); manifest=[]
        for name,blob,orig,mask in rows:
            manifest.append(dict(case=name,mask=mask,sha256=hashlib.sha256(blob).hexdigest()))
        (HERE/"matrix-manifest.json").write_text(json.dumps(manifest,indent=2))
        current=HERE/"matrix.jsonl"
        prior=[json.loads(line) for line in current.read_text().splitlines()] if args.refresh_competitor else []
        if args.refresh_competitor:
            assert len(prior)==len(rows)*len(ENGINES)
        fresh=HERE/"matrix.pending"
        with fresh.open("w") as f:
            for name,blob,orig,mask in rows:
                zp=w/"damaged.zip";zp.write_bytes(blob)
                import zipfile
                with zipfile.ZipFile(zp) as z: member=z.namelist()[0]
                e=read_entry(zp,member,64<<20)
                modes=list(ENGINES);rng.shuffle(modes)
                completed=set()
                for mode in modes:
                    if args.refresh_competitor and mode!="zip-repair": continue
                    run_dir=w/(name+"_"+mode)
                    run_dir.mkdir()
                    dest=run_dir/"candidate"
                    if mode=="zip-repair": cmd=[sys.executable,str(competitor),str(zp),member,"-o",str(dest)]
                    else:
                        engine="brute" if mode=="unpruned" else "fast"
                        cmd=[sys.executable,str(runtimes.get(mode,runtimes["full"])/"certify.py"),str(zp),member,"--engine",engine,"--seconds",str(BUDGET)]
                    start=time.time()
                    wall,rss,rc,timeout=measured(cmd,BUDGET,w/"stdout",w/"stderr",run_dir)
                    log=(w/"stdout").read_text(errors="replace");err=(w/"stderr").read_text(errors="replace")
                    stamps=[float(x.split("=")[1])-start for x in err.splitlines() if x.startswith("first=")]
                    first=stamps[0] if stamps else None
                    match=None
                    if timeout: status="timeout"
                    elif mode=="zip-repair":
                        status={0:"candidate",1:"not-recovered",2:"partial"}.get(rc,"tool-error")
                        if status=="candidate":
                            if dest.exists(): b=dest.read_bytes()
                            else:
                                with zipfile.ZipFile(zp) as z:b=z.read(member)
                            assert len(b)==e.size and zlib.crc32(b)==e.crc
                            first=wall;match=b==orig if orig is not None else None
                    else:
                        assert rc==0,(name,mode,err)
                        info=json.loads(log);status=info["status"]
                        vals=[replay(e,m) for m in info["bit_masks"]]
                        if status=="unique" and orig is not None: assert vals==[orig]
                        if status=="ambiguous": assert len(set(vals))==2
                        if orig is not None: assert status!="none"; match=orig in vals
                        if status!="incomplete": completed.add(status)
                        if name=="three-flips": assert status in ("incomplete","none")
                        if name in ("ambiguity","clean-a","invalid"): assert status in ("incomplete","ambiguous")
                    assert len(completed)<=1,(name,completed)
                    rec=dict(case=name,mode=mode,status=status,wall=round(wall,5),peak_kib=rss,first_s=first,
                             match=match,bytes=len(e.data),size=e.size,received=received_state(e.data,e.size,e.crc),rc=rc)
                    f.write(json.dumps(rec)+"\n");f.flush()
        if args.refresh_competitor:
            replacements={r["case"]:r for r in map(json.loads,fresh.read_text().splitlines())}
            assert len(replacements)==len(rows)
            fresh.write_text("".join(json.dumps(replacements[r["case"]] if r["mode"]=="zip-repair" else r)+"\n" for r in prior))
        fresh.replace(current)
    (HERE/"matrix-env.json").write_text(json.dumps(dict(seed=SEED,budget=BUDGET,python=sys.version,zlib=zlib.ZLIB_RUNTIME_VERSION,
            platform=platform.platform(),compiler=subprocess.check_output(["g++","-dumpfullversion"],text=True).strip(),
            cpu=next(l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name"))),indent=2))


if __name__=="__main__":main()
