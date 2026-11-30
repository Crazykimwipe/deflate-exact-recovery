"""Classify the set of ZIP plaintexts reachable with at most two payload bit flips."""

import argparse
import ctypes
import json
import math
import os
import struct
import sys
import time
import zipfile
import zlib
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from extra_distance import inflate as extended_inflate


@dataclass(frozen=True)
class Entry:
    data: bytes
    size: int
    crc: int


class SizeBudgetExceeded(Exception):
    def __init__(self, info):
        super().__init__("Entry exceeds the configured size budget")
        self.info = info


def read_entry(path, name, limit):
    with open(path, "rb") as stream, zipfile.ZipFile(stream) as archive:
        entries = [i for i in archive.infolist() if not i.is_dir() and
                   (name is None or i.filename == name)]
        if len(entries) != 1:
            raise ValueError("Specify one uniquely named, non-directory entry")
        info = entries[0]
        if info.compress_type != 8 or info.flag_bits & (1 | 32 | 64 | 8192):
            raise ValueError("Requires an unencrypted, non-patched method-8 entry")
        stream.seek(info.header_offset)
        header = stream.read(30)
        if len(header) != 30 or header[:4] != b"PK\x03\x04":
            raise ValueError("Invalid local header")
        flags, method = struct.unpack_from("<HH", header, 6)
        if flags != info.flag_bits or method != 8:
            raise ValueError("Local and central directory flags/method disagree")
        offset = stream.tell() + sum(struct.unpack_from("<HH", header, 26))
        boundary = min((i.header_offset for i in archive.infolist()
                        if i.header_offset > info.header_offset), default=archive.start_dir)
        if offset + info.compress_size > min(boundary, archive.start_dir):
            raise ValueError("Entry overlaps another ZIP record")
        if max(info.compress_size, info.file_size) > limit:
            raise SizeBudgetExceeded(info)
        stream.seek(offset)
        data = stream.read(info.compress_size)
        if len(data) != info.compress_size:
            raise ValueError("Truncated compressed payload")
        return Entry(data, info.file_size, info.CRC)


def decode(blob, entry):
    decoder = zlib.decompressobj(-15)
    try:
        out = decoder.decompress(blob, entry.size + 1)
    except zlib.error as exc:
        if "too many length or distance symbols" in str(exc):
            out = extended_inflate(blob, entry.size)
            return out if out is not None and zlib.crc32(out)==entry.crc else None
        return None
    if (len(out) == entry.size and decoder.eof and not decoder.unused_data
            and not decoder.unconsumed_tail and zlib.crc32(out) == entry.crc):
        return out
    return None


def replay(entry, bits):
    if (len(bits) > 2 or len(set(bits)) != len(bits)
            or any(i < 0 or i >= 8 * len(entry.data) for i in bits)):
        raise ValueError("Witness must contain up to two distinct payload bit indices")
    blob = bytearray(entry.data)
    for i in bits:
        blob[i // 8] ^= 1 << (i % 8)
    out = decode(blob, entry)
    if out is None:
        raise ValueError("Witness did not pass strict DEFLATE, length and CRC checks")
    return out


def oracle(entry, radius, seconds):
    """Independent reference: direct enumeration, fresh zlib state for every mask."""
    start = time.monotonic()
    outputs, witnesses = [], []
    trials = 0
    blob = bytearray(entry.data)
    for distance in range(radius + 1):
        for mask in combinations(range(8 * len(blob)), distance):
            if time.monotonic() - start >= seconds:
                return "incomplete", witnesses, {"inflates": trials}
            for i in mask:
                blob[i // 8] ^= 1 << (i % 8)
            out = decode(blob, entry)
            trials += 1
            for i in mask:
                blob[i // 8] ^= 1 << (i % 8)
            if out is not None and out not in outputs:
                outputs.append(out)
                witnesses.append(list(mask))
                if len(outputs) == 2:
                    return "ambiguous", witnesses, {"inflates": trials}
    return ("unique" if outputs else "none"), witnesses, {"inflates": trials}


def library():
    extension = ".dll" if os.name == "nt" else ".dylib" if sys.platform == "darwin" else ".so"
    path = Path(__file__).resolve().parent / ("zipcert" + extension)
    if not path.exists():
        raise ValueError(f"Build {path.name} with the instructions in README.md, or use --engine oracle")
    lib = ctypes.CDLL(str(path))
    function = lib.certify_payload
    function.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint32,
                         ctypes.c_int, ctypes.c_double, ctypes.c_int,
                         ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_uint64)]
    function.restype = ctypes.c_int
    return function


def native(entry, radius, seconds, brute=False):
    masks = (ctypes.c_int * 5)()
    counts = (ctypes.c_uint64 * 12)()
    status = library()(entry.data, len(entry.data), entry.size, entry.crc, radius, seconds,
                       int(brute), masks, counts)
    if status not in range(4):
        raise RuntimeError(f"Native engine failed (code {status})")
    witnesses = [[bit for bit in masks[1+2*j:3+2*j] if bit >= 0] for j in range(masks[0])]
    names = ["inflates", "headers", "indexed_layouts", "token_reads", "length_matches",
             "frontier_probes", "layout_crc_hits", "layout_edits", "interaction_pairs",
             "layout_pairs_covered", "nonzero_cross_hits", "history_rejects"]
    return ("none", "unique", "ambiguous", "incomplete")[status], witnesses, dict(zip(names, counts))


def classify(entry, engine="fast", radius=2, seconds=30.0):
    if radius not in (0, 1, 2) or not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Radius must be 0..2 and time must be finite and nonnegative")
    if max(len(entry.data), entry.size) > 64 * 1024**2:
        return dict(status="incomplete", engine=engine, radius=radius, compressed=len(entry.data),
                    uncompressed=entry.size, crc32=f"{entry.crc:08x}", bit_masks=[],
                    seconds=0.0, counters={}, coverage="partial", reason="size-limit"), []
    start = time.monotonic()
    try:
        if engine == "oracle":
            status, witnesses, counts = oracle(entry, radius, seconds)
        elif engine in ("brute", "fast"):
            status, witnesses, counts = native(entry, radius, seconds, brute=engine == "brute")
        else:
            raise ValueError("Unknown engine")
        recovered = [replay(entry, mask) for mask in witnesses]
    except MemoryError:
        status, witnesses, counts, recovered = "incomplete", [], {}, []
    if status == "ambiguous" and not (len(recovered) == 2 and recovered[0] != recovered[1]):
        raise RuntimeError("Ambiguity witnesses do not give two different plaintexts")
    if status == "unique" and len(recovered) != 1:
        raise RuntimeError("Unique result without a witness")
    coverage = {"ambiguous":"two-distinct-witnesses", "incomplete":"partial"}.get(status, "all-plaintexts")
    result = dict(status=status, coverage=coverage, engine=engine, radius=radius, compressed=len(entry.data),
                  uncompressed=entry.size, crc32=f"{entry.crc:08x}", bit_masks=witnesses,
                  seconds=time.monotonic()-start, counters=counts)
    return result, recovered


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive")
    ap.add_argument("entry", nargs="?", help="May be omitted for a single file")
    ap.add_argument("--engine", choices=("fast", "brute", "oracle"), default="fast")
    ap.add_argument("--radius", type=int, choices=(0, 1, 2), default=2)
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--limit-mib", type=int, default=16, choices=range(1, 65), metavar="1..64")
    ap.add_argument("--extract", type=Path, help="New path for a unique result or a replayed witness")
    ap.add_argument("--replay", nargs="*", type=int, help="Verify a listed mask without a native library")
    args = ap.parse_args()
    try:
        entry = read_entry(args.archive, args.entry, args.limit_mib * 1024**2)
    except SizeBudgetExceeded as exc:
        if args.replay is not None:
            raise ValueError(str(exc)) from exc
        i = exc.info
        print(json.dumps(dict(status="incomplete", engine=args.engine, radius=args.radius,
                              compressed=i.compress_size, uncompressed=i.file_size,
                              crc32=f"{i.CRC:08x}", bit_masks=[], seconds=0.0, counters={},
                              coverage="partial", reason="size-limit"), separators=(",", ":")))
        return
    if args.replay is not None:
        outputs = [replay(entry, args.replay)]
        result = {"status": "witness-verified", "bit_masks": [args.replay]}
    else:
        result, outputs = classify(entry, args.engine, args.radius, args.seconds)
    if args.extract and result["status"] in ("unique", "witness-verified"):
        with args.extract.open("xb") as file:
            file.write(outputs[0])
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
