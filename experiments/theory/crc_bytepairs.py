"""When can two single-byte changes cancel in CRC-32?

A plaintext error that changes byte a by u and byte b = a + s by w (u, w
nonzero) leaves the CRC-32 unchanged iff  U(x) x^(8s) = W(x)  (mod P),
P = 0x104C11DB7, where U, W are the byte-change polynomials (bit 0 of a byte
is the highest power in zlib's reflected convention). P is primitive, so with
discrete logs this is  8s = log W - log U  (mod 2^32 - 1): for each ordered
pair (u, w) there is exactly one distance s* in [1, 2^32 - 1), or none when
u = w. This script computes all 65,025 values with Pohlig-Hellman (2^32 - 1 =
3 * 5 * 17 * 257 * 65537), checks primitivity, and replays the shortest
cancellations with zlib.crc32.

Output: experiments/theory/crc_bytepairs.json
"""
import json
import os
import zlib

P = 0x104C11DB7
ORDER = 2 ** 32 - 1
FACTORS = [3, 5, 17, 257, 65537]


def mulmod(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        b >>= 1
        a <<= 1
        if a >> 32:
            a ^= P
    return r


def powmod(a, e):
    r = 1
    while e:
        if e & 1:
            r = mulmod(r, a)
        a = mulmod(a, a)
        e >>= 1
    return r


def dlog_prime(h, g, p):
    """log of h base g where g has order p (baby-step giant-step)."""
    m = int(p ** 0.5) + 1
    table = {}
    e = 1
    for j in range(m):
        table.setdefault(e, j)
        e = mulmod(e, g)
    factor = powmod(g, p - m)  # g^-m
    y = h
    for i in range(m + 1):
        if y in table:
            return (i * m + table[y]) % p
        y = mulmod(y, factor)
    raise ValueError("no log")


def dlog(h):
    """log of h base x modulo 2^32-1 via Pohlig-Hellman and CRT."""
    x = 2
    residues = []
    for p in FACTORS:
        e = ORDER // p
        residues.append((dlog_prime(powmod(h, e), powmod(x, e), p), p))
    r, m = 0, 1
    for a, p in residues:
        # solve r + m*t = a (mod p)
        t = ((a - r) * pow(m, -1, p)) % p
        r += m * t
        m *= p
    return r % m


def byte_poly(v):
    """zlib's reflected convention: bit k of a byte has power x^(7-k)."""
    return sum(1 << (7 - k) for k in range(8) if v >> k & 1)


def main():
    for p in FACTORS:
        assert powmod(2, ORDER // p) != 1, "not primitive"
    assert powmod(2, ORDER) == 1
    logs = {v: dlog(byte_poly(v)) for v in range(1, 256)}
    for v, l in list(logs.items())[:20]:
        assert powmod(2, l) == byte_poly(v)
    inv8 = pow(8, -1, ORDER)
    rows = []
    for u in range(1, 256):
        for w in range(1, 256):
            if u == w:
                continue
            s = ((logs[w] - logs[u]) * inv8) % ORDER
            rows.append((s, u, w))
    rows.sort()
    # replay the shortest ones with zlib
    checks = []
    for s, u, w in rows[:10]:
        n = s + 64
        y = bytearray(os.urandom(n))
        z = bytearray(y)
        z[16] ^= u
        z[16 + s] ^= w
        checks.append(zlib.crc32(bytes(y)) == zlib.crc32(bytes(z)))
    assert all(checks), checks
    # weights of the combined error
    shortest = [{"distance_bytes": s, "u": u, "w": w, "weight": bin(u).count("1") + bin(w).count("1")}
                for s, u, w in rows[:40]]
    single_bits = [r for r in rows if bin(r[1]).count("1") == 1 and bin(r[2]).count("1") == 1]
    import bisect
    svals = [r[0] for r in rows]
    counts = {str(L): bisect.bisect_right(svals, L) for L in (1000, 11454, 65536, 10 ** 6, 10 ** 7, 10 ** 8, 10 ** 9)}
    out = {
        "polynomial": hex(P), "primitive": True,
        "pairs": len(rows), "min_distance": rows[0][0],
        "shortest": shortest,
        "ordered_pairs_with_distance_at_most": counts,
        "single_bit_pairs_min_distance": single_bits[0][0] if single_bits else None,
        "note": "distance s means byte b = a + s; (u, w) are the XOR changes of bytes a and b",
    }
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "crc_bytepairs.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "shortest"}, indent=1))
    print("shortest:", shortest[:8])


if __name__ == "__main__":
    main()
