"""Whole-file profile, with independent polynomial remainder and dual-certificate checks."""
import argparse
from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path
from time import process_time
from zipfile import ZipFile

from representation_study import HERE, members, sha
from protected_zip import enroll, switches
from representation_code import correct, flip_bits
from representation_checks import rem, reference_columns
from zip_tail import TailReader


def carryless(a, b):
    out = 0
    while b:
        if b & 1:
            out ^= a
        b >>= 1
        a <<= 1
    return out


@lru_cache(maxsize=None)
def generator(p):
    # Conjugates of alpha and alpha^3 give the monic binary generator polynomial.
    roots = set()
    for start in (2, rem(8, p)):
        x = start
        while x not in roots:
            roots.add(x)
            x = rem(carryless(x, x), p)
    coeff = [1]
    for x in sorted(roots):
        expanded = [0] + coeff
        for j, c in enumerate(coeff):
            expanded[j] ^= rem(carryless(c, x), p)
        coeff = expanded
    assert set(coeff) <= {0, 1}
    g = sum(c << j for j, c in enumerate(coeff))
    return g, [rem(b << (len(coeff) - 1), g) for b in range(256)]


def oracle_syndrome(data, p):
    g, table = generator(p)
    degree = g.bit_length() - 1
    mask = (1 << degree) - 1
    state = 0
    for b in reversed(data):
        state = ((state << 8) & mask) ^ table[state >> (degree - 8)] ^ b
    output = 0
    for j, col in enumerate(reference_columns(degree, p)):
        if state >> j & 1:
            output ^= col
    return output


def unit_column(position, p):
    def monomial(exponent):
        base, result = 2, 1
        while exponent:
            if exponent & 1:
                result = rem(carryless(result, base), p)
            base = rem(carryless(base, base), p)
            exponent >>= 1
        return result
    return monomial(position) | monomial(3 * position) << (p.bit_length() - 1)


def run(blob, reader, extended=False):
    spans = members(blob)
    starts = [a for _, _, a, _ in spans]
    parts = [blob[a:b] for _, _, a, b in spans]
    if extended:
        fields = [tuple(8*a + p for p in local) for _, _, a, b in spans
                  for _, local in switches(blob[a:b])]
    else:
        fields = [(8*b - j - 1,) for _, _, a, b in spans for j in range(reader.count(blob[a:b]))]
    allowed = {pos for field in fields for pos in field}
    start_time = process_time()
    word, info = enroll(parts, inventory=True, tail_reader=None if extended else reader, physical=(blob, starts))
    info["encode_cpu_s"] = round(process_time() - start_time, 6)
    p = int(info["primitive"], 16)
    sy = oracle_syndrome(blob, p)
    assert sy == int(info["input_syndrome"], 16) and len(fields) == sum(info["switches"].values())
    info.update(archive_bytes=len(blob), members=len(parts), encoded=word is not None)
    if word is None:
        dual = int(info["dual_obstruction"], 16)
        assert (dual & sy).bit_count() % 2 == 1
        for group in fields:
            col = 0
            for i in group:
                col ^= unit_column(i, p)
            assert (dual & col).bit_count() % 2 == 0
        return info
    assert set(info["changed_bits"]) <= allowed and flip_bits(blob, info["changed_bits"]) == word
    assert len(word) == len(blob) and oracle_syndrome(word, p) == 0
    with ZipFile(BytesIO(blob)) as original, ZipFile(BytesIO(word)) as modified:
        for a, b in zip(original.infolist(), modified.infolist(), strict=True):
            assert original.read(a) == modified.read(b)
        local = original.infolist()[0].header_offset
        central = original.start_dir
    assert blob[central:central + 4] == b"PK\x01\x02" and blob[local:local + 4] == b"PK\x03\x04"
    masks = [(), (0,), (0, 8 * len(blob) - 1), (8*local, 8*central), (8*(local+14), 8*(central+16))]
    start_time = process_time()
    for positions in masks:
        assert correct(flip_bits(word, positions)) == word
    info.update(zip_sha256=sha(word), scorer_control_masks=masks,
                decode_controls_cpu_s=round(process_time() - start_time, 6))
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--zlib")
    ap.add_argument("--fallback", action="store_true", help="retry the two confirmed tail-only failures")
    args = ap.parse_args()
    reader = TailReader(args.zlib)
    with args.output.open("w", encoding="utf8") as f:
        for group, folder, manifest in (("pilot", args.cache, "representation-sources.json"),
                                        ("confirmation", args.cache/"confirm", "representation-releases.json")):
            for name, source in json.loads((HERE / manifest).read_text()).items():
                if args.fallback and name not in ("six-1.16.0-py2.py3-none-any.whl", "apiguardian-api-1.1.2.jar"):
                    continue
                blob = (folder / name).read_bytes()
                assert sha(blob) == source["sha256"]
                start = process_time()
                result = run(blob, reader, args.fallback)
                elapsed = process_time() - start
                assert elapsed < 600
                row = dict(cohort="targeted-fallback" if args.fallback else group, package=name,
                           cpu_s=round(elapsed, 6), **result)
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
                f.flush()
                print(name, row["encoded"], flush=True)


if __name__ == "__main__":
    main()
