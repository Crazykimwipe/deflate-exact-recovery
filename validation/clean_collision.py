"""Construct two legal CRC-equal DEFLATE streams at compressed distance one."""
import json
from pathlib import Path
import sys
import zlib
from itertools import combinations
from functools import lru_cache
from mixed import crc, ROOT
from fixtures import container, flip
from extra_distance import inflate

LBASE=(3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258)
DBASE=(1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577)


def dependency(stride):
    n=32*stride+1
    zero=crc(bytes(n))
    basis={}
    for j in range(33):
        v=bytearray(n);v[stride*j]=1
        col=crc(v)^zero; mask=1<<j
        while col and col.bit_length() in basis:
            x,m=basis[col.bit_length()]; col^=x; mask^=m
        if not col: return mask
        basis[col.bit_length()]=col,mask


def huff(sym):
    if sym<144: code,n=48+sym,8
    elif sym<256: code,n=400+sym-144,9
    elif sym<280: code,n=sym-256,7
    else: code,n=192+sym-280,8
    return tuple(int(x) for x in f"{code:0{n}b}")


def little(n,w): return tuple((n>>i)&1 for i in range(w))


@lru_cache(None)
def match(n,d):
    i=max(j for j,v in enumerate(LBASE) if v<=n)
    j=max(k for k,v in enumerate(DBASE) if v<=d)
    return huff(i+257)+little(n-LBASE[i],0 if i==28 else max(0,i//4-1))+tuple(reversed(little(j,5)))+little(d-DBASE[j],max(0,j//2-1))


def encode(pattern, literals=(0,1)):
    # Cheapest fixed-code parse of this influence string subject to a single
    # variable literal at its first one. A zero literal is always available.
    first=pattern.index(1)
    best={len(pattern):(0,())}
    for p in reversed(range(len(pattern))):
        options=[]
        if (pattern[p]==0 or p==first) and p+1 in best:
            options.append((8+best[p+1][0],(("lit",p==first),)+best[p+1][1]))
        for d in range(1,p+1):
            n=0
            while n<min(258,len(pattern)-p) and pattern[p+n]==pattern[p+n-d]:
                n+=1
                if n>=3 and p+n in best:
                    options.append((len(match(n,d))+best[p+n][0],((n,d),)+best[p+n][1]))
        if options: best[p]=min(options,key=lambda q:q[0])
    if 0 not in best: return None
    def pack(seed):
        bits=(1,1,0)
        for a,b in best[0][1]:
            bits+=huff(seed if b else 0) if a=="lit" else match(a,b)
        bits+=huff(256);out=bytearray((len(bits)+7)//8)
        for j,b in enumerate(bits):out[j//8]|=b<<(j%8)
        return bytes(out)
    return tuple(pack(seed) for seed in literals)


def main():
    candidates=[]
    for stride in (1,2,3,4):
        mask=dependency(stride)
        if mask is None: continue
        # Appending common zero bytes preserves a zero CRC difference.
        for trail in (0,1,2):
            word=bytearray((mask.bit_length()-1)*stride+1+trail)
            for j in range(mask.bit_length()): word[stride*j]=(mask>>j)&1
            pair=encode(word)
            if pair: candidates.append((len(pair[0]),len(word),stride,trail,pair,bytes(word)))
    size,n,stride,trail,(a,b),word=min(candidates,key=lambda t:t[:4])
    c=crc(word); assert c==crc(bytes(n))
    assert zlib.decompress(a,-15)==inflate(a,n)==bytes(n)
    assert zlib.decompress(b,-15)==inflate(b,n)==word and any(word)
    edits=[i for i in range(8*size) if (a[i//8]^b[i//8])&(1<<(i%8))]
    assert len(edits)==1
    outdir=Path(__file__).resolve().parent/"witnesses";outdir.mkdir(exist_ok=True)
    received=flip(a,[2]); results={}
    for name,raw,k in (("clean-a",a,1),("clean-b",b,1),("invalid",received,2)):
        arc=container(raw,n,c,b"x");(outdir/(name+".zip")).write_bytes(arc)
        accepted={};trials=0
        for d in range(k+1):
            for m in combinations(range(8*size),d):
                trials+=1; x=inflate(flip(raw,m),n)
                if x is not None and crc(x)==c: accepted[m]=x
        assert {bytes(n),word}<=set(accepted.values())
        results[name]=dict(zip_bytes=len(arc),trials=trials,distinct=len(set(accepted.values())),masks=list(accepted))
    fixed_counts={}
    variants=encode(word,range(256))
    for seed,raw in enumerate(variants):
        expected=bytes(seed*x for x in word)
        assert inflate(raw,n)==zlib.decompress(raw,-15)==expected and crc(expected)==c
        if seed<144:
            nearby={expected}
            for bit in range(8*len(raw)):
                output=inflate(flip(raw,[bit]),n)
                if output is not None and crc(output)==c:nearby.add(output)
            fixed_counts[len(nearby)]=fixed_counts.get(len(nearby),0)+1
    print(json.dumps(dict(payload_bytes=size,output_bytes=n,stride=stride,trailing_zeros=trail,
                          delta_bit=edits[0],crc=f"{c:08x}",a=a.hex(),b=b.hex(),results=results,
                          palette=dict(verified=len(variants),payload_sizes=sorted(set(map(len,variants))),
                                       radius_one_list_sizes=fixed_counts)),indent=2))


if __name__=="__main__":main()
