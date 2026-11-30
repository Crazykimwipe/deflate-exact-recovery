"""Mask census/sampling on six previously archived files, around clean default ZIPs."""
from itertools import combinations
from pathlib import Path
import json
import random
import zlib
from standard_witness import archive, payload


def sampled_pairs(bits,rng,count):
    selected=set()
    while len(selected)<count:
        a,b=sorted(rng.sample(range(bits),2))
        if (a,b) not in selected:
            selected.add((a,b))
            yield a,b


def evaluate(raw,plain,masks):
    target=zlib.crc32(plain); data=bytearray(raw)
    tested=same_length=unchanged=other=writer=0
    for mask in masks:
        tested+=1
        for i in mask:data[i//8]^=1<<(i%8)
        try:
            d=zlib.decompressobj(-15)
            x=d.decompress(data,len(plain)+1)
            if d.eof and not d.unused_data and len(x)==len(plain):
                same_length+=1
                if x==plain:unchanged+=1
                elif zlib.crc32(x)==target:
                    other+=1
                    writer+=payload(archive(x))==data
        except zlib.error:
            pass
        finally:
            for i in mask:data[i//8]^=1<<(i%8)
    assert bytes(data)==raw
    return dict(tested=tested,valid_same_length=same_length,same_plaintext=unchanged,
                changed_crc_match=other,changed_writer_match=writer)


def main():
    root=Path(__file__).resolve().parents[1];rng=random.Random(620514)
    rows=[]
    for name in ("ranks","square","lean","python","paper","sensor"):
        plain=(root/"bench/originals"/name).read_bytes()
        raw=payload(archive(plain));bits=8*len(raw);all_pairs=len(raw)<=512
        pair_masks=combinations(range(bits),2) if all_pairs else sampled_pairs(bits,rng,25000)
        rows.append(dict(file=name,payload_bytes=len(raw),all_pairs=all_pairs,
                         one=evaluate(raw,plain,combinations(range(bits),1)),
                         two=evaluate(raw,plain,pair_masks)))
    print(json.dumps(dict(seed=620514,zlib=zlib.ZLIB_RUNTIME_VERSION,rows=rows),indent=2))


if __name__=="__main__":main()
