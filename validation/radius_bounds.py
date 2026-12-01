"""Close source-specific bounds using complete searches independently of discovered joins."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import argparse
import json
import time
import zlib
from phase_inputs import sha
from extra_distance import inflate
from fixtures import flip
from certify import Entry, classify


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache",type=Path); args=ap.parse_args()
    here=Path(__file__).parent
    geo=list(map(json.loads,(here/"phase-geometry.jsonl").read_text().splitlines()))
    rows=[]
    for r in geo:
        if r["extent"]!="1k" and r["source"]!="grammar.lsp" and r["extent"]!="pilot160": continue
        key=r["key"]; w=args.cache/"entries"; raw=(w/(key+".raw")).read_bytes()
        plain=(w/(key+".plain")).read_bytes()
        info,outs=classify(Entry(raw,len(plain),zlib.crc32(plain)),radius=2,seconds=45)
        assert info["status"]!="none" and (info["status"]!="unique" or outs==[plain])
        rows.append(dict(key=key,radius=2,budget=45,status=info["status"],seconds=info["seconds"],
                         bit_masks=info["bit_masks"]))
        if r["source"]=="ptt5" and r["extent"]=="pilot160":
            start=time.monotonic(); by_shell=[]
            for k in range(5):
                count=changed=alias=0; other=[]
                for m in combinations(range(8*len(raw)),k):
                    x=inflate(flip(raw,m),len(plain)); count+=1
                    if x is not None:
                        if x==plain: alias+=1
                        else:
                            changed+=1
                            if zlib.crc32(x)==zlib.crc32(plain): other.append(m)
                by_shell.append(dict(k=k,masks=count,changed=changed,aliases=alias,
                                     other_matching_crc=other))
            rows.append(dict(key=key,radius=4,method="bit-serial exhaustive",shells=by_shell,
                             seconds=time.monotonic()-start))
    print(json.dumps(rows,indent=2))


if __name__=="__main__":main()
