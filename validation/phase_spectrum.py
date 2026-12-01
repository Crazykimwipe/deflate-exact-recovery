"""Measure the full one-bit spectrum; replay CRC joins before counting a collision."""
import argparse
import json
from itertools import combinations
from pathlib import Path
import random
import subprocess
import time
import zlib
import numpy as np
from phase_geometry import equal_groups, strict
from fixtures import flip
from phase_verify import CheckEntry, Libdeflate


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    cache=args.cache.resolve(); work=cache/"entries"
    rows=[json.loads(l) for l in (Path(__file__).parent/"phase-geometry.jsonl").read_text().splitlines()]
    independent=Libdeflate()
    with args.output.open("w") as out:
        for row in rows:
            key=row["key"]; n=row["size"]
            raw=(work/(key+".raw")).read_bytes(); plain=(work/(key+".plain")).read_bytes()
            archive=CheckEntry((work/(key+".zip")).read_bytes(),plain)
            start=time.monotonic()
            binary=subprocess.check_output([str(cache/"single_spectrum"),str(n)],input=raw)
            elapsed=time.monotonic()-start
            edits=np.frombuffer(binary,dtype="<u4").reshape(-1,2)
            if len(edits):
                assert np.all(edits[1:,0]>edits[:-1,0])
            crc=zlib.crc32(plain)
            rng=random.Random("spectrum-"+key)
            checks=0
            for i in rng.sample(range(len(edits)),min(len(edits),32)):
                bit,s=int(edits[i,0]),int(edits[i,1])
                decoded=strict(flip(raw,[bit]),n)
                assert decoded is not None and decoded!=plain and zlib.crc32(decoded)^crc==s
                checks+=1
            silent=[[int(bit)] for bit in edits[edits[:,1]==0,0]]
            invalid=unchanged=bad_crc=pairs=0
            for group in equal_groups(edits[:,1]):
                for i,j in combinations(group,2):
                    bits=sorted([int(edits[i,0]),int(edits[j,0])])
                    pairs+=1
                    decoded=strict(flip(raw,bits),n)
                    if decoded is None: invalid+=1
                    elif decoded==plain: unchanged+=1
                    elif zlib.crc32(decoded)!=crc: bad_crc+=1
                    else: silent.append(bits)
            for mask in silent: assert archive.read(mask,independent)!=plain
            # The literal family is included in this independently replayed list.
            assert set(map(tuple,row["silent_masks"]))<=set(map(tuple,silent))
            result=dict(key=key,B=len(raw)*8,L_eff=len(edits),p_eff=len(edits)/(len(raw)*8),
                        clean_size=n,seconds=elapsed,sample_replays=checks,joined=pairs,
                        invalid_or_wrong_size=invalid,unchanged=unchanged,wrong_crc=bad_crc,
                        silent_masks=silent)
            out.write(json.dumps(result,separators=(",",":"))+"\n");out.flush()
            print(key,len(edits),pairs,len(silent),round(elapsed,2),flush=True)
    independent.free(independent.ctx)


if __name__=="__main__":main()
