"""Per-process time and memory for the same one-bit error on both CPU engines."""
from pathlib import Path
import argparse
import json
import random
import sys
import tempfile
from mixed import ROOT
from benchmark import measured
from phase_verify import CheckEntry
from certify import read_entry,replay


def main():
    ap=argparse.ArgumentParser();ap.add_argument("cache",type=Path);ap.add_argument("output",type=Path)
    args=ap.parse_args();work=args.cache.resolve()/"entries"
    rows=list(map(json.loads,(ROOT/"validation/phase-geometry.jsonl").read_text().splitlines()))
    with tempfile.TemporaryDirectory() as td,args.output.open("w") as out:
        folder=Path(td)
        for r in rows:
            if r["source"] not in ("dickens","sao") or r["producer"]!="zlib":continue
            key=r["key"]; orig=(work/(key+".plain")).read_bytes()
            mask=random.Random("scaling/"+key).sample(range(8*r["compressed"]),1)
            arc=folder/"received.zip"
            arc.write_bytes(CheckEntry((work/(key+".zip")).read_bytes(),orig).changed(mask))
            e=read_entry(arc,"x",64<<20)
            for engine in ("fast","brute"):
                budget=5.0
                cmd=[sys.executable,str(ROOT/"certify.py"),str(arc),"x","--engine",engine,
                     "--radius","1","--seconds",str(budget)]
                wall,rss,rc,killed=measured(cmd,budget+4,folder/"stdout",folder/"stderr",folder)
                assert not killed and rc==0
                result=json.loads((folder/"stdout").read_text())
                if result["status"]=="unique": assert replay(e,result["bit_masks"][0])==orig
                out.write(json.dumps(dict(key=key,damage=mask,budget=budget,wall=wall,
                                          peak_kib=rss,**result),separators=(",",":"))+"\n");out.flush()


if __name__=="__main__":main()
