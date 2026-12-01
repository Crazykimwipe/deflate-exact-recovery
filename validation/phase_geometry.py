"""Measure fixed-parse collisions and two-bit ambiguity on ordinary corpus ZIPs."""
import argparse
from collections import Counter
from itertools import combinations
import json
import math
from pathlib import Path
import random
import subprocess
import time
import zlib

import numpy as np
from phase_inputs import sha
from fixtures import flip

SEED = 122601
ROOT_CAP = 768


def trace(cache, raw, n):
    binary = subprocess.check_output([str(cache/"root_trace"),str(n)],input=raw)
    words = np.frombuffer(binary,dtype="<u4")
    blocks, cross = map(int,words[:2])
    return words[2:2+blocks], cross, words[2+blocks:].reshape(-1,3)


def equal_groups(keys):
    order = np.argsort(keys,kind="stable")
    s = keys[order]
    matches = np.flatnonzero(s[1:]==s[:-1])
    if len(matches):
        for run in np.split(matches,np.flatnonzero(np.diff(matches)!=1)+1):
            yield order[run[0]:run[-1]+2]


def single_collisions(edits):
    endpoints = [[int(e[0])] for e in edits[edits[:,2]==0]]
    for group in equal_groups(edits[:,2]):
        for i,j in combinations(group,2):
            if edits[i,1] != edits[j,1]:
                endpoints.append(sorted((int(edits[i,0]),int(edits[j,0]))))
    return endpoints


def midpoint_pairs(edits, rng):
    # One physical bit per root makes the family compatible under every subset.
    # First eligible bit per token, then a uniform subset of roots without replacement.
    _, first = np.unique(edits[:,1],return_index=True)
    chosen = sorted(rng.sample(list(map(int,first)),min(len(first),ROOT_CAP)))
    e = edits[chosen]
    a,b = np.triu_indices(len(e),1)
    keys = e[a,2]^e[b,2]
    witnesses = []
    for group in equal_groups(keys):
        # One verified alternative for every physical pair in the bucket.
        for i,p in enumerate(group):
            q = group[(i+1)%len(group)]
            witnesses.append([[int(e[a[p],0]),int(e[b[p],0])],
                              [int(e[a[q],0]),int(e[b[q],0])]])
    return len(chosen),witnesses


def strict(raw,n):
    d = zlib.decompressobj(-15)
    try:
        x = d.decompress(raw,n+1)
    except zlib.error:
        return None
    if len(x)==n and d.eof and not d.unused_data and not d.unconsumed_tail:
        return x
    return None


def census(raw,plain,masks):
    counts = Counter()
    target = zlib.crc32(plain)
    data = bytearray(raw)
    for mask in masks:
        counts["draws"] += 1
        for i in mask: data[i//8] ^= 1<<(i%8)
        x = strict(data,len(plain))
        for i in mask: data[i//8] ^= 1<<(i%8)
        if x is None: continue
        counts["same_length"] += 1
        if x == plain: counts["same_plaintext"] += 1
        elif zlib.crc32(x)==target: counts["other_crc_match"] += 1
    return dict(counts)


def measure(cache,row):
    name = row["key"]
    work = cache/"entries"
    raw = (work/(name+".raw")).read_bytes()
    plain = (work/(name+".plain")).read_bytes()
    assert sha(raw)==row["raw_sha256"] and strict(raw,len(plain))==plain
    bits = 8*len(raw)
    rng = random.Random(str(SEED)+"/"+name)
    start = time.monotonic()
    ends,cross,edits = trace(cache,raw,len(plain))
    trace_time = time.monotonic()-start
    silent = single_collisions(edits)
    vertices = {b for mask in silent for b in mask}
    used, mid = midpoint_pairs(edits,rng)
    # A weight-two observation hitting any vertex is within two of an
    # alternative endpoint at distance one or two. Other certified midpoints
    # come from the selected pair family and are counted once.
    lower = math.comb(bits,2)-math.comb(bits-len(vertices),2)
    lower += sum(vertices.isdisjoint(p) for p,_ in mid)
    n = len(edits)
    multiplicity = np.bincount(edits[:,1].astype(int)) if n else np.array([],dtype=int)
    compatible = math.comb(n,2) - int((multiplicity*(multiplicity-1)//2).sum())
    draws = 384
    sample = census(raw,plain,((rng.randrange(bits),) for _ in range(draws)))
    detail = dict(**row, block_ends=list(map(int,ends)), cross_block_bytes=cross,
                  literal_edits=n,literal_roots=len(multiplicity),compatible_pairs=compatible,
                  iid_poisson=-math.expm1(-compatible/(2**32)),
                  iid_requested=-math.expm1(-n*n/(2**33)),trace_seconds=trace_time,
                  silent_masks=silent, sampled_roots=used, midpoints=mid,
                  exact_two_ambiguous_lower=lower, all_two_masks=math.comb(bits,2),
                  single_sample=sample)
    for idx in rng.sample(range(n),min(n,16)):
        bit,_,sig = map(int,edits[idx])
        x = strict(flip(raw,[bit]),len(plain))
        assert x is not None and x!=plain and (zlib.crc32(x)^zlib.crc32(plain))==sig
    if row["extent"]=="pilot160":
        detail["shell2"] = census(raw,plain,combinations(range(bits),2))
        detail["shell3_sample"] = census(raw,plain,(rng.sample(range(bits),3) for _ in range(25000)))
    return detail


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache",type=Path)
    ap.add_argument("output",type=Path)
    args = ap.parse_args()
    cache = args.cache.resolve()
    rows = json.loads((cache/"phase-inputs.json").read_text())["rows"]
    with args.output.open("w") as out:
        for row in rows:
            result = measure(cache,row)
            out.write(json.dumps(result,separators=(",",":"))+"\n")
            out.flush()
            print(row["key"],result["literal_edits"],len(result["silent_masks"]),
                  len(result["midpoints"]),flush=True)


if __name__=="__main__":
    main()
