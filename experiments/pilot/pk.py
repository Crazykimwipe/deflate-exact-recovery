import sys, zlib, random
def ok(buf, N):
    d = zlib.decompressobj(-15)
    try: out = d.decompress(bytes(buf), N + 1)
    except zlib.error: return False
    return d.eof and len(out) == N and not d.unconsumed_tail and not d.unused_data
for path in sys.argv[1:]:
    data = open(path,'rb').read(); N=len(data)
    c=zlib.compressobj(6,zlib.DEFLATED,-15); r=bytearray(c.compress(data)+c.flush()); B=len(r)*8
    rng=random.Random(7); row=[]
    for k in (1,2,3,4,6,8):
        S=40000; h=0
        for _ in range(S):
            m=rng.sample(range(B),k)
            for i in m: r[i>>3]^=1<<(i&7)
            h+=ok(r,N)
            for i in m: r[i>>3]^=1<<(i&7)
        row.append(f"p{k}={h/S:.3f}")
    print(path.split('/')[-1], len(r), *row, flush=True)
