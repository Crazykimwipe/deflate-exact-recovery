"""Birthday join: for each single flip i of the TRUE stream that stays valid with length N,
record CRC delta and output digest. Pairs with equal delta and different output are
candidates for an UNDETECTABLE 2-bit error (x^e_i^e_j inflates to N bytes with the original CRC).
Each candidate is verified by a full inflate of the double flip."""
import sys, os, zlib, hashlib, time, json
from multiprocessing import Pool
R = None; N = 0; C0 = 0
def init(r, n, c0):
    global R, N, C0; R = bytearray(r); N = n; C0 = c0
def inflate(buf):
    d = zlib.decompressobj(-15)
    try: out = d.decompress(bytes(buf), N + 1)
    except zlib.error: return None
    if d.eof and len(out) == N and not d.unconsumed_tail and not d.unused_data: return out
    return None
def work(rng):
    res = []
    for i in range(*rng):
        R[i >> 3] ^= 1 << (i & 7)
        out = inflate(R)
        R[i >> 3] ^= 1 << (i & 7)
        if out is not None:
            res.append((i, zlib.crc32(out) ^ C0, hashlib.blake2b(out, digest_size=12).digest()))
    return res
def main(path, level):
    data = open(path, 'rb').read(); n = len(data)
    co = zlib.compressobj(level, zlib.DEFLATED, -15); r = co.compress(data) + co.flush()
    B = len(r) * 8; c0 = zlib.crc32(data); t = time.time()
    chunks = [(s, min(B, s + 4096)) for s in range(0, B, 4096)]
    with Pool(int(os.environ.get("NPROC", os.cpu_count())), init, (r, n, c0)) as p:
        rows = [x for part in p.imap_unordered(work, chunks) for x in part]
    by = {}
    for i, d, h in rows: by.setdefault(d, []).append((i, h))
    cand = [(g) for d, g in by.items() if d != 0 and len({h for _, h in g}) > 1]
    init(r, n, c0); verified = []
    for g in cand:
        for a in range(len(g)):
            for b in range(a + 1, len(g)):
                (i, hi), (j, hj) = g[a], g[b]
                if hi == hj: continue
                R[i>>3] ^= 1<<(i&7); R[j>>3] ^= 1<<(j&7)
                out = inflate(R)
                R[i>>3] ^= 1<<(i&7); R[j>>3] ^= 1<<(j&7)
                verified.append({"i": i, "j": j, "double_valid_crc_ok": out is not None and zlib.crc32(out) == c0 and out != data,
                                 "y_i_vs_y_j_same_crc": True})
    zero = sum(1 for _, d, h in rows if d == 0)
    print(json.dumps({"file": path, "N": n, "compressed": len(r), "B": B, "A1": len(rows), "A1_crc_zero": zero,
                      "candidate_groups": len(cand), "pairs": verified,
                      "expected_collisions": len(rows)**2 / 2 / 2**32, "seconds": round(time.time() - t, 1)}), flush=True)
if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6)
