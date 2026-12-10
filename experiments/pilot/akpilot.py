"""Pilot: estimate A_k = #masks of weight exactly k (around the TRUE stream) whose
flipped stream inflates as a complete raw DEFLATE stream ending in the last byte
with exactly N output bytes (no CRC check). Expected spurious CRC matches ~ A_k/2^32."""
import sys, zlib, random, math, time
def ok(buf, N):
    d = zlib.decompressobj(-15)
    try:
        out = d.decompress(bytes(buf), N + 1)
    except zlib.error:
        return False
    return d.eof and len(out) == N and not d.unconsumed_tail and len(d.unused_data) == 0
def run(path, level, samples, seed=1):
    data = open(path, 'rb').read(); N = len(data)
    c = zlib.compressobj(level, zlib.DEFLATED, -15); r = bytearray(c.compress(data) + c.flush())
    B = len(r) * 8
    t = time.time(); a1 = 0
    for i in range(B):
        r[i >> 3] ^= 1 << (i & 7)
        a1 += ok(r, N)
        r[i >> 3] ^= 1 << (i & 7)
    rng = random.Random(seed); hit = 0
    for _ in range(samples):
        i, j = rng.sample(range(B), 2)
        r[i >> 3] ^= 1 << (i & 7); r[j >> 3] ^= 1 << (j & 7)
        hit += ok(r, N)
        r[i >> 3] ^= 1 << (i & 7); r[j >> 3] ^= 1 << (j & 7)
    pairs = B * (B - 1) // 2; a2 = hit / samples * pairs
    # crude A3 extrapolation: A3 ~ A2 * (A2/pairs) ... reported separately as ratio
    print(f"{path.split('/')[-1]:12s} N={N:7d} bytes={len(r):6d} A1={a1:6d} ({a1/B:.4f}) "
          f"A2~{a2:.3g} (hit {hit}/{samples}, p2={hit/samples:.2e}) "
          f"E[spurious@2]~{a2/2**32:.2e}  t={time.time()-t:.1f}s", flush=True)
if __name__ == '__main__':
    for p in sys.argv[1:]:
        run(p, 6, 200000)
