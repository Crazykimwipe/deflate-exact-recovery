"""Exact bit-error recovery and CRC audit for ZIP and gzip DEFLATE data.

For every entry it reports one of
  intact      the stream inflates and matches its CRC-32 and size;
  unique      exactly one plaintext is reachable within the certified radius;
  ambiguous   two or more different plaintexts are reachable (all are listed);
  none        no plaintext is reachable within the certified radius;
  incomplete  the search could not cover the radius (a reason is given).

Radius 1 is decided exhaustively for any size and any block layout by
flipscan. Radius 2 is decided exhaustively by the repository's indexed engine
(zipcert) when the payload is a single final Huffman block of at most 128 KiB.
For a larger payload whose received stream inflates to the right length but
has the wrong CRC, a join over all single-flip CRCs finds radius-2 witnesses;
it can prove ambiguity, never uniqueness.

Every candidate is replayed with zlib before it is reported. The tool also
reports how many wrong-but-CRC-valid candidates a k-bit error would produce on
average (the E_k law), because a CRC match is weaker evidence in large
streams. --audit lists undetectable two-bit errors of an intact entry.

usage: python recover.py FILE [--entry NAME] [--radius 1|2] [--extract DIR]
                         [--audit] [--json] [--seconds S]
"""
import argparse
import gzip  # noqa: F401  (documented format)
import json
import math
import os
import struct
import sys
import time
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "flipscan"))
import fsio  # noqa: E402


@dataclass
class Stream:
    name: str
    raw: bytes
    size: int
    crc: int
    container: str
    notes: list = field(default_factory=list)


# ---------------------------------------------------------------- containers
def zip_streams(path, only=None):
    out = []
    with open(path, "rb") as fh, zipfile.ZipFile(fh) as zf:
        infos = zf.infolist()
        for info in infos:
            if info.is_dir() or (only is not None and info.filename != only):
                continue
            if info.compress_type != 8:
                out.append(Stream(info.filename, b"", info.file_size, info.CRC, "zip",
                                  [f"method {info.compress_type} is not DEFLATE; skipped"]))
                continue
            if info.flag_bits & 1:
                out.append(Stream(info.filename, b"", info.file_size, info.CRC, "zip", ["encrypted; skipped"]))
                continue
            fh.seek(info.header_offset)
            h = fh.read(30)
            if len(h) != 30 or h[:4] != b"PK\x03\x04":
                out.append(Stream(info.filename, b"", info.file_size, info.CRC, "zip", ["bad local header"]))
                continue
            start = info.header_offset + 30 + sum(struct.unpack_from("<HH", h, 26))
            fh.seek(start)
            raw = fh.read(info.compress_size)
            out.append(Stream(info.filename, raw, info.file_size, info.CRC, "zip"))
    return out


def gzip_stream(path):
    b = open(path, "rb").read()
    if len(b) < 18 or b[:3] != b"\x1f\x8b\x08":
        raise ValueError("not a gzip file")
    flg = b[3]
    p = 10
    name = Path(path).stem
    if flg & 4:
        xlen = struct.unpack_from("<H", b, p)[0]
        p += 2 + xlen
    if flg & 8:
        e = b.index(b"\0", p)
        name = b[p:e].decode("latin-1")
        p = e + 1
    if flg & 16:
        p = b.index(b"\0", p) + 1
    if flg & 2:
        p += 2
    crc, isize = struct.unpack_from("<II", b, len(b) - 8)
    notes = ["gzip ISIZE gives the length modulo 2^32; single-member files only"]
    return [Stream(name, b[p:len(b) - 8], isize, crc, "gzip", notes)]


def streams_of(path, only):
    head = open(path, "rb").read(4)
    if head[:2] == b"\x1f\x8b":
        return gzip_stream(path)
    if head == b"PK\x03\x04" or zipfile.is_zipfile(path):
        return zip_streams(path, only)
    raise ValueError("unsupported container (ZIP and gzip are supported)")


# ---------------------------------------------------------------- engines
def replay(s, bits):
    cls, out = fsio.reference(fsio.flip(s.raw, *bits), s.size)
    if cls == "valid" and zlib.crc32(out) == s.crc:
        return out
    return None


def zipcert(s, seconds):
    import ctypes
    ext = ".dll" if os.name == "nt" else ".so"
    path = HERE / ("zipcert" + ext)
    if not path.exists():
        return None
    lib = ctypes.CDLL(str(path))
    f = lib.certify_payload
    f.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint32, ctypes.c_int,
                  ctypes.c_double, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_uint64)]
    f.restype = ctypes.c_int
    masks = (ctypes.c_int * 5)()
    counts = (ctypes.c_uint64 * 12)()
    st = f(s.raw, len(s.raw), s.size, s.crc, 2, seconds, 0, masks, counts)
    if st not in range(4):
        return None
    wit = [[b for b in masks[1 + 2 * j:3 + 2 * j] if b >= 0] for j in range(masks[0])]
    return ("none", "unique", "ambiguous", "incomplete")[st], wit


def first_block_final(raw):
    return bool(raw) and (raw[0] & 1) == 1 and (raw[0] >> 1 & 3) in (1, 2)


def expected_spurious(q, bits, k):
    """E_k = (q B)^k / k! / 2^32: mean number of wrong CRC-valid streams at
    exactly k flips from a stream, if CRCs of valid streams were uniform."""
    return (q * bits) ** k / math.factorial(k) / 2 ** 32


def describe(base, out, limit=60):
    n = min(len(base), len(out))
    diff = [i for i in range(n) if base[i] != out[i]]
    if not diff:
        return {"changed_bytes": 0}
    a, b = diff[0], diff[-1]
    ctx = lambda x: x[max(0, a - 16):min(len(x), a + 16 + min(limit, b - a + 1))]  # noqa: E731
    return {"changed_bytes": len(diff), "first": a, "last": b,
            "excerpt": ctx(out).decode("utf-8", "replace")}


def plausibility(out):
    """Heuristic only: smaller compressed size and valid UTF-8 score higher."""
    try:
        out.decode("utf-8")
        utf8 = True
    except UnicodeDecodeError:
        utf8 = False
    return {"deflate9_bytes": len(zlib.compress(out, 9)), "utf8": utf8}


def recover(s, radius, seconds, audit):
    t0 = time.time()
    rep = {"entry": s.name, "container": s.container, "compressed": len(s.raw), "size": s.size,
           "crc32": f"{s.crc:08x}", "notes": list(s.notes)}
    if not s.raw and s.notes:
        rep["status"] = "skipped"
        return rep, []
    bits = 8 * len(s.raw)
    cls, out = fsio.reference(s.raw, s.size)
    received = "valid-length" if cls == "valid" else cls
    if cls == "valid" and zlib.crc32(out) == s.crc:
        rep["status"] = "intact"
        summ, rec = fsio.run_np(s.raw, size=s.size)
        A1 = int((rec["cls"] == 0).sum())
        q = A1 / bits if bits else 0.0
        rep["valid_single_flips"] = A1
        rep["q"] = round(q, 4)
        rep["expected_undetected"] = {f"E{k}": expected_spurious(q, bits, k) for k in (1, 2, 3, 4)}
        if audit:
            sys.path.insert(0, str(HERE / "experiments" / "collide"))
            import join
            res = join.analyze(out, s.raw, s.crc)
            rep["undetectable_2bit_errors"] = [[p["i"], p["j"]] for p in res["pairs"]]
            rep["undetectable_2bit_detail"] = [{"bits": [p["i"], p["j"]], "changed_bytes": p.get("changed_bytes"),
                                                "first": p.get("first_changed"), "last": p.get("last_changed")}
                                               for p in res["pairs"]]
            rep["undetectable_note"] = ("verified non-interacting pairs from the single-flip join; "
                                        "each listed pair passes inflate, length and CRC-32 checks")
        rep["seconds"] = round(time.time() - t0, 3)
        return rep, [out]
    rep["received_state"] = received
    # Radius 1, exhaustive.
    summ, _, _ = fsio.run(s.raw, size=s.size, records=False, extra=["--crc", str(s.crc)])
    cands = {}
    for b in summ["crc_matches"]:
        o = replay(s, [b])
        if o is not None:
            cands.setdefault(o, [b])
    certified = 1
    complete = summ["crc_match_count"] <= len(summ["crc_matches"])
    method = {"1": "flipscan (exhaustive)"}
    if radius >= 2 and len(cands) < 2:
        if first_block_final(s.raw) and len(s.raw) <= 128 * 1024 and s.size <= 512 * 1024:
            r = zipcert(s, seconds)
            if r is not None:
                st, wit = r
                for w in wit:
                    o = replay(s, w)
                    if o is not None:
                        cands.setdefault(o, w)
                if st != "incomplete":
                    certified = 2
                    method["2"] = "zipcert indexed engine (exhaustive)"
                else:
                    method["2"] = "zipcert indexed engine (deadline reached)"
        if certified < 2 and received == "valid-length":
            import numpy as np
            summ2, rec = fsio.run_np(s.raw, size=s.size)
            v = rec[rec["cls"] <= 1]
            order = np.argsort(v["crc"], kind="stable")
            cs = v["crc"][order]
            want = v["crc"] ^ np.uint32(zlib.crc32(out) ^ s.crc)
            lo = np.searchsorted(cs, want, side="left")
            hi = np.searchsorted(cs, want, side="right")
            for a in np.nonzero(hi > lo)[0]:
                for p in range(int(lo[a]), int(hi[a])):
                    b, b2 = int(v["bit"][a]), int(v["bit"][order[p]])
                    if b2 > b:
                        o = replay(s, [b, b2])
                        if o is not None:
                            cands.setdefault(o, [b, b2])
            method["2"] = method.get("2", "") + "; single-flip CRC join (witnesses only)"
    if len(cands) >= 2:
        rep["status"] = "ambiguous"
    elif len(cands) == 1:
        rep["status"] = "unique" if (certified >= radius and complete) else "incomplete"
    else:
        rep["status"] = "none" if (certified >= radius and complete) else "incomplete"
    rep["certified_radius"] = certified
    rep["methods"] = method
    rep["candidates"] = []
    base = out if out is not None else b""
    for o, w in cands.items():
        c = {"flip_bits": w, "sha256_16": __import__("hashlib").sha256(o).hexdigest()[:16]}
        c.update({"diff_vs_received": describe(base, o) if base else None,
                  "heuristic": plausibility(o)})
        rep["candidates"].append(c)
    if len(cands) >= 2:
        outs = list(cands)
        rep["candidate_difference"] = describe(outs[0], outs[1])
        rep["heuristic_note"] = ("ranking by compressed size and UTF-8 validity is a heuristic, "
                                 "not a proof; the CRC cannot choose between these candidates")
    qq = 0.45
    rep["expected_spurious_if_error_weight_is"] = {
        f"{k}": expected_spurious(qq, bits, k) for k in (1, 2, 3)}
    rep["expected_note"] = ("E_k with q=0.45 (typical for zlib text); a unique answer at radius r "
                            "can still be wrong if the true error has more than r bits")
    rep["seconds"] = round(time.time() - t0, 3)
    return rep, list(cands)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--entry")
    ap.add_argument("--radius", type=int, choices=(1, 2), default=2)
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--extract", type=Path, help="directory for recovered files (unique results only)")
    ap.add_argument("--audit", action="store_true", help="list undetectable 2-bit errors of intact entries")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    reports = []
    for s in streams_of(a.file, a.entry):
        rep, outs = recover(s, a.radius, a.seconds, a.audit)
        reports.append(rep)
        if a.extract and rep["status"] in ("unique", "intact") and outs:
            a.extract.mkdir(parents=True, exist_ok=True)
            dest = a.extract / Path(s.name).name
            with open(dest, "xb") as f:
                f.write(outs[0])
            rep["extracted_to"] = str(dest)
        if not a.json:
            line = f"{rep['status']:10s} {s.name}  ({len(s.raw)} -> {s.size} bytes)"
            if rep["status"] == "intact":
                e = rep["expected_undetected"]
                line += f"  q={rep['q']}  E2={e['E2']:.3g} E3={e['E3']:.3g}"
                if "undetectable_2bit_errors" in rep:
                    line += f"  undetectable 2-bit errors found: {len(rep['undetectable_2bit_errors'])}"
                    for p in rep["undetectable_2bit_detail"][:5]:
                        line += (f"\n    flip payload bits {p['bits']}: still passes size and CRC-32, "
                                 f"{p['changed_bytes']} bytes differ (offsets {p['first']}..{p['last']})")
            elif rep["status"] != "skipped":
                line += f"  received={rep['received_state']} certified radius={rep['certified_radius']}"
                line += f"  candidates={len(rep['candidates'])}"
                for c in rep["candidates"][:5]:
                    d = c["diff_vs_received"] or {}
                    line += (f"\n    flip bits {c['flip_bits']}: {d.get('changed_bytes', '?')} bytes differ"
                             f" from the received output" + (f" (first at {d['first']}, last at {d['last']})"
                                                             if d.get("first") is not None else ""))
                if len(rep["candidates"]) > 5:
                    line += f"\n    ... {len(rep['candidates']) - 5} more (use --json)"
                if rep["status"] == "ambiguous":
                    line += "\n    the CRC cannot choose between these plaintexts"
            print(line)
    if a.json:
        print(json.dumps(reports, indent=1))


if __name__ == "__main__":
    main()
