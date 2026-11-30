"""Differential validation. Uses Python zlib without the native token decoder."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import random
import tempfile
from pathlib import Path
import zlib

from certify import Entry, classify, read_entry, replay
from fixtures import AMBIGUOUS, container, deflate, flip, multi, unusual_distances


def same(entry, radius, serial, counts):
    ref, expected = classify(entry, "oracle", radius, 40)
    fast, actual = classify(entry, "fast", radius, 40)
    assert ref["status"] == fast["status"] != "incomplete", (serial, entry, radius, ref, fast)
    if ref["status"] == "unique":
        assert actual == expected, (serial, ref, fast)
    if ref["status"] == "ambiguous":
        assert actual[0] != actual[1]
    counts[fast["status"]] += 1


def output_spectrum(raw, radius):
    """Enumerate without specifying target length/CRC; index all small decoded outputs."""
    groups = defaultdict(set)
    for d in range(radius+1):
        for mask in combinations(range(8*len(raw)),d):
            dec = zlib.decompressobj(-15)
            try:
                out = dec.decompress(flip(raw, mask), 4097)
            except zlib.error:
                continue
            if dec.eof and not dec.unused_data and len(out) <= 4096:
                groups[len(out),zlib.crc32(out)].add(out)
    return groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deep", action="store_true", help="Check every small-spectrum target")
    ap.add_argument("--fuzz",type=int,default=0,help="Additional seeded random received words")
    args = ap.parse_args()
    rng = random.Random(22021)
    counts = Counter()
    inputs = [
        (b"", deflate(b"")),
        (b"A", deflate(b"A")),
        (b"xyzxyzxy", deflate(b"xyzxyzxy", strategy=zlib.Z_FIXED)),
        (b"abc123", deflate(b"abc123",0)),
        (b"copy across block boundaries "*2, multi(b"copy across block boundaries "*2)),
        (b"abacabad"*16, deflate(b"abacabad"*16, strategy=zlib.Z_HUFFMAN_ONLY)),
    ]
    # Covers changed headers, two changes within one token, trailing bytes,
    # legal distance copies, and padding-only changes with identical plaintext.
    for idx,(plain,raw) in enumerate(inputs):
        for flips in [0,1,1,2,2,2,3]:
            mask = rng.sample(range(len(raw)*8),flips)
            e = Entry(flip(raw,mask),len(plain),zlib.crc32(plain))
            for radius in range(3):
                same(e,radius,(idx,mask),counts)
        for extra in (b"\0",b"\xff"):
            same(Entry(raw+extra,len(plain),zlib.crc32(plain)),2,(idx,extra),counts)
        same(Entry(raw,len(plain)+1,zlib.crc32(plain)^1),2,idx,counts)
    for idx in range(45):
        plain = bytes(rng.randrange(97,104) for _ in range(rng.randint(2,26)))
        raw = deflate(plain,rng.choice([0,1,6,9]))
        flips = rng.sample(range(8*len(raw)),rng.randrange(4))
        same(Entry(flip(raw,flips),len(plain),zlib.crc32(plain)),2,(idx,flips),counts)

    smoke = Entry(AMBIGUOUS,105,0xcfec2b9b)
    same(smoke,2,"174-byte ambiguous archive",counts)
    for method in ("oracle","fast","brute"):
        assert classify(smoke,method,2,0)[0]["status"] == "incomplete"
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)/"ambiguity.zip"
        p.write_bytes(container(smoke.data,smoke.size,smoke.crc,name=b"x"))
        assert p.stat().st_size == 174 and read_entry(p,"x",1024)==smoke
        assert replay(smoke,[2,10]) != replay(smoke,[2,34])
    for n in (31,32):
        for prefix,plain in [(b"",b"A"),(bytes.fromhex("000100feff58"),b"XA")]:
            raw=prefix+unusual_distances(n)
            assert replay(Entry(raw,len(plain),zlib.crc32(plain)),[])==plain
            for radius,mask in ((0,[]),(1,[1]),(2,[2,len(raw)*8-4])):
                e=Entry(flip(raw,mask),len(plain),zlib.crc32(plain))
                same(e,radius,("extended HDIST",n,mask),counts)
    spectra=0
    for raw in (deflate(b""),deflate(b"A"),deflate(b"AAA"),deflate(b"aaabaaaa"),
                deflate(b"xyz",0),multi(b"AAAAAA"),b"\x07\0",b"",b"\x03"):
        for received in [raw,flip(raw,[2]) if raw else raw]:
            groups = output_spectrum(received,2)
            targets = sorted(groups)
            if not args.deep and len(targets)>32: targets=rng.sample(targets,32)
            for length,crc in targets:
                expected = groups[length,crc]
                fast,outputs = classify(Entry(received,length,crc),"fast",2,30)
                assert fast["status"] == ("unique" if len(expected)==1 else "ambiguous"), (received,length,crc,expected,fast)
                assert set(outputs)<=expected
                spectra+=1
    print("Differential cases:",dict(counts),"plus 3 zero-budget checks")
    print("Reachable (length, CRC) targets checked against plaintext sets:",spectra)
    if args.fuzz:
        additional=0
        for idx in range(args.fuzz):
            plain=bytes(rng.randrange(97,101) for _ in range(rng.randrange(1,15)))
            strategy=rng.choice([zlib.Z_DEFAULT_STRATEGY,zlib.Z_FIXED,zlib.Z_HUFFMAN_ONLY])
            packed=deflate(plain,rng.choice([0,1,6,9]),strategy)
            raw=flip(packed,rng.sample(range(8*len(packed)),rng.randrange(4)))
            groups=output_spectrum(raw,2)
            targets=sorted(groups)
            for n,c in rng.sample(targets,min(8,len(targets))):
                info,values=classify(Entry(raw,n,c),"fast",2,10)
                assert info["status"]==("unique" if len(groups[n,c])==1 else "ambiguous"),(idx,raw,info)
                assert set(values)<=groups[n,c]
                additional+=1
            unused=rng.getrandbits(32)
            if (len(plain),unused) not in groups:
                assert classify(Entry(raw,len(plain),unused),"fast",2,10)[0]["status"]=="none"
                additional+=1
        print("Additional targets from",args.fuzz,"random received words:",additional)


if __name__=="__main__":
    main()
