"""Blind per-received-entry classifications. The original is retained by the scorer."""
import argparse
import json
from pathlib import Path
import random
import time
import zlib
from phase_inputs import sha
from certify import classify, Entry
from fixtures import flip

SEED = 122602
SHELL_DRAWS = 16


def state(raw, n):
    dec = zlib.decompressobj(-15)
    cap = max(8<<20, n*4)
    try:
        x = dec.decompress(raw,cap+1)
    except zlib.error:
        return "syntax-error"
    if len(x)>cap: return "output-cap"
    if not dec.eof or dec.unused_data: return "framing-error"
    return "size-preserving" if len(x)==n else "wrong-length"


def workloads(row,raw,rng,part):
    bits = 8*len(raw)
    if part=="one":
        yield "clean",[],1,12.0
        yield "uniform",sorted(rng.sample(range(bits),1)),1,12.0
        return
    yield "clean",[],2,2.0
    for _ in range(SHELL_DRAWS):
        yield "uniform",sorted(rng.sample(range(bits),2)),2,0.5
    if row["midpoints"]:
        yield "selected-midpoint",row["midpoints"][0][0],2,2.0
    hdr = raw[0]>>1 & 3
    if hdr in (1,2) and row["silent_masks"]:
        # A reserved BTYPE and one endpoint bit. Both candidate repairs give
        # the original metadata even when the observation cannot be inflated.
        yield "reserved-with-alternative",sorted([2 if hdr==1 else 1,row["silent_masks"][0][0]]),2,2.0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache",type=Path)
    ap.add_argument("part",choices=("one","two"))
    ap.add_argument("output",type=Path)
    ap.add_argument("--resume",action="store_true",help="Keep completed trials in this output file")
    args = ap.parse_args()
    here = Path(__file__).parent
    prior={}
    if args.resume and args.output.exists():
        for line in args.output.read_text().splitlines():
            r=json.loads(line); prior[r["key"],r["trial"]]=r
    with args.output.open("a" if args.resume else "w") as out:
        for line in (here/"phase-geometry.jsonl").read_text().splitlines():
            row=json.loads(line); key=row["key"]; work=args.cache/"entries"
            raw=(work/(key+".raw")).read_bytes()
            plain=(work/(key+".plain")).read_bytes()
            assert sha(raw)==row["raw_sha256"]
            rng=random.Random(str(SEED)+"/"+key+"/"+args.part)
            for j,(arm,p,radius,budget) in enumerate(workloads(row,raw,rng,args.part)):
                if (key,j) in prior:
                    r=prior[key,j]
                    assert (r["arm"],r["damage"],r["radius"],r["budget"])==(arm,p,radius,budget)
                    continue
                received=flip(raw,p)
                entry=Entry(received,len(plain),zlib.crc32(plain))
                info,outputs=classify(entry,radius=radius,seconds=budget)
                assert info["status"]!="none" and (info["status"]!="unique" or outputs==[plain])
                record=dict(key=key,arm=arm,trial=j,damage=p,state=state(received,len(plain)),
                            budget=budget,source_among_returned=plain in outputs,**info)
                out.write(json.dumps(record,separators=(",",":"))+"\n")
                out.flush()
            print(key,flush=True)


if __name__=="__main__":
    main()
