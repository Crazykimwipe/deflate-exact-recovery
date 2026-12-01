"""Replay the published SquashFS program and ZIP repair tool on recorded inputs."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
import zlib
from phase_inputs import sha
from phase_verify import CheckEntry
from fixtures import flip


def barral(program,work,row):
    key=row["key"]
    raw=(work/(key+".raw")).read_bytes(); plain=(work/(key+".plain")).read_bytes()
    # A syntactically valid RFC 1950 envelope over exactly the same payload.
    stream=bytes.fromhex("789c")+raw+zlib.adler32(plain).to_bytes(4,"big")
    assert zlib.decompress(stream)==plain
    rows=[]
    for radius in (1,2):
        p=[1] if radius==1 else [1,8*(len(raw)//2)+2]
        damaged=flip(stream,[16+b for b in p])
        native=[]
        with tempfile.TemporaryDirectory() as folder:
            tmp=Path(folder)
            (tmp/"test.in").write_bytes(damaged)
            for d in range(1,radius+1):
                argv=[str(program),folder,str(d),"test"]
                if d==2:
                    if not (tmp/"test.1fail").exists(): break
                    argv+=["0",str(len(damaged))]
                r=subprocess.run(argv,capture_output=True,check=True)
                if d==1:
                    fail=tmp/"test.1fail"
                    count=int(fail.read_text()) if fail.exists() else int((tmp/"test.out").exists())
                else:
                    count=sum(int(f.read_text()) for f in (tmp/"test_2b").glob("*.status"))
                native.append(count)
        # Replicate the published program's wrapper-inclusive, <=128 KiB
        # admission test, recording both masks and distinct byte strings.
        exact=[]
        for d in range(1,radius+1):
            hits=0; outputs=set()
            for m in combinations(range(len(stream)*8),d):
                try: x=zlib.decompress(flip(damaged,m))
                except zlib.error: continue
                if len(x)<=131072: hits+=1; outputs.add(x)
            exact.append(dict(masks=hits,plaintexts=len(outputs),original=plain in outputs))
        rows.append(dict(key=key,damage=p,published_exact_shell=native,
                         independent_adler_exact_shell=exact))
    return rows


def weinberg(program,work,row,skip=()):
    key=row["key"]; original=(work/(key+".plain")).read_bytes()
    chk=CheckEntry((work/(key+".zip")).read_bytes(),original)
    arms=[]
    if row["silent_masks"]:
        m=row["silent_masks"][0]
        arms.extend([("silent-endpoint",m),("one-bit-midpoint",m[:1])])
    if row["midpoints"]: arms.append(("two-bit-midpoint",row["midpoints"][0][0]))
    if row.get("spectrum_masks"):
        m=min(row["spectrum_masks"],key=lambda pair:(min(pair),max(pair)))
        if len(m)==2:
            arms.extend([("earlier-midpoint",[m[0]]),("later-midpoint",[m[1]])])
    results=[]
    for arm,p in arms:
        if arm in skip: continue
        with tempfile.TemporaryDirectory() as folder:
            tmp=Path(folder); arc=tmp/"test.zip"; out=tmp/"result.bin"
            arc.write_bytes(chk.changed(p))
            start=time.monotonic()
            try:
                done=subprocess.run([sys.executable,str(program),str(arc),"x","-o",str(out)],
                                    cwd=tmp,timeout=2,capture_output=True)
                rc=done.returncode
                log=(done.stdout+done.stderr).decode(errors="replace").replace("\r","\n")
            except subprocess.TimeoutExpired:
                rc=None; log=""
            wall=time.monotonic()-start
            recovered=out.read_bytes() if out.exists() else None
            results.append(dict(key=key,arm=arm,damage=p,budget=2,seconds=wall,rc=rc,
                output_bytes=len(recovered) if recovered is not None else None,
                equals_original=recovered==original if recovered is not None else None,
                other_crc_valid=recovered is not None and recovered!=original and
                    len(recovered)==len(original) and zlib.crc32(recovered)==chk.crc,
                crc_and_length=recovered is not None and len(recovered)==len(original)
                    and zlib.crc32(recovered)==chk.crc,
                message=[s.replace(str(tmp),"<run>") for s in log.strip().splitlines()[-1:]]
                    if rc is not None else []))
    return results


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache",type=Path);ap.add_argument("barral",type=Path)
    ap.add_argument("weinberg",type=Path);ap.add_argument("output",type=Path)
    ap.add_argument("--resume",action="store_true",help="Keep completed comparisons in this output file")
    args=ap.parse_args()
    work=args.cache.resolve()/"entries"; b=args.barral.resolve(); w=args.weinberg.resolve()
    assert sha(w.read_bytes())=="a78947ae0e26027d3233de2f369106027dce80efebf28ba68bd75623f6562fc3"
    rows=[json.loads(l) for l in (Path(__file__).parent/"phase-geometry.jsonl").read_text().splitlines()]
    spectra={r["key"]:r for r in map(json.loads,(Path(__file__).parent/"phase-spectrum.jsonl").read_text().splitlines())}
    prior={}
    if args.resume and args.output.exists():
        for line in args.output.read_text().splitlines():
            r=json.loads(line)
            prior.setdefault((r["key"],r["method"]),set()).add(r.get("arm",len(r["damage"])))
    with args.output.open("a" if args.resume else "w") as out:
        for r in rows:
            r["spectrum_masks"]=spectra[r["key"]]["silent_masks"]
            for name,fn in ([("repairchunk",barral)] if r["extent"]=="pilot160" else [])+[("zip-repair",weinberg)]:
                done=prior.get((r["key"],name),set())
                if name=="repairchunk" and done=={1,2}: continue
                results=barral(b,work,r) if name=="repairchunk" else weinberg(w,work,r,done)
                for result in results:
                    if result.get("arm",len(result["damage"])) in done: continue
                    out.write(json.dumps(dict(method=name,**result),separators=(",",":"))+"\n");out.flush()


if __name__=="__main__":main()
