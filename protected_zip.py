"""Enroll or correct existing ZIP method-8 payloads under the documented BCH profile."""
import argparse
from bisect import bisect_right
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import zlib

from deflate_trace import token_trace
from extra_distance import DISTANCE_BASES
from representation_code import Basis, correct, field_for, flip_bits


def switches(raw, *, padding_only=False):
    stream = zlib.decompressobj(-15)
    plain = stream.decompress(raw) + stream.flush()
    if not stream.eof or stream.unused_data:
        raise ValueError("expected one complete raw DEFLATE payload")
    offset = 0
    for (start, _, end, kind), _, tokens in token_trace(raw):
        if kind == 0:
            for pos in range(start + 3, ((start + 10) // 8) * 8):
                yield "alignment", (pos,)
        for _, stop, token, count, distance in tokens:
            if token == "literal":
                offset += 1
            elif token == "stored":
                offset += count
            elif token == "copy":
                code = bisect_right(DISTANCE_BASES, distance) - 1
                width = max(0, code // 2 - 1)
                base = DISTANCE_BASES[code]
                if width and not padding_only:
                    low = max(0, offset - (base + (1 << width) - 1))
                    high = offset - base
                    match = plain[offset:offset + count]
                    candidate = plain.rfind(match, low, high + count)
                    if candidate == offset - distance:
                        candidate = plain.rfind(match, low, candidate - 1 + count)
                    if candidate >= 0:
                        diff = (distance - base) ^ (offset - candidate - base)
                        if not 0 < diff < (1 << width):
                            raise ValueError("alternative outside the traced field")
                        yield "pointer", tuple(stop - width + j for j in range(width) if diff >> j & 1)
                offset += count
    if offset != len(plain):
        raise ValueError("trace and inflater disagree on output length")
    for pos in range(end, 8 * len(raw)):
        yield "padding", (pos,)


def enroll(parts, *, inventory=True, padding_only=False, tail_reader=None, physical=None):
    """Encode a concatenation, or a physical container and its member byte offsets."""
    if physical is None:
        word = b"".join(parts)
        starts = []
        cursor = 0
        for part in parts:
            starts.append(cursor)
            cursor += len(part)
    else:
        word, starts = physical
        if len(starts) != len(parts) or any(word[s:s + len(p)] != p for s, p in zip(starts, parts)):
            raise ValueError("member ranges disagree with container bytes")
    field = field_for(word)
    syndrome = field.syndrome(word)
    basis = Basis()
    independent = []
    counts = dict(pointer=0, alignment=0, padding=0)
    visited = 0
    for start, part in zip(starts, parts, strict=True):
        if not inventory and len(independent) == 2 * field.m:
            break
        visited += 1
        if tail_reader is None:
            choices = switches(part, padding_only=padding_only)
        else:
            end = 8 * len(part)
            choices = (("padding", (p,)) for p in range(end - tail_reader.count(part), end))
        for kind, local in choices:
            counts[kind] += 1
            if len(independent) == 2 * field.m:
                if inventory:
                    continue
                break
            positions = tuple(8 * start + p for p in local)
            column = 0
            for p in positions:
                column ^= field.column(p)
            if basis.add(column):
                independent.append(positions)
    remainder, solution = basis.reduce(syndrome)
    report = dict(degree=field.m, primitive=hex(field.modulus), rank=len(independent),
                  input_syndrome=hex(syndrome), reduced_syndrome=hex(remainder),
                  switches=counts, complete_inventory=inventory, entries_visited=visited)
    if remainder:
        if physical is not None:
            report["dual_obstruction"] = hex(basis.obstruction(syndrome))
        return None, report
    changed = sorted(p for i, positions in enumerate(independent) if solution >> i & 1 for p in positions)
    result = flip_bits(word, changed)
    if field.syndrome(result):
        raise AssertionError("nonzero syndrome after enrollment")
    report["changed_bits"] = changed
    return result, report


def members(blob):
    """Physical spans in central-directory order; ZIP metadata and boundaries are trusted."""
    spans = []
    with ZipFile(BytesIO(blob)) as package:
        for i, entry in enumerate(package.infolist()):
            if entry.is_dir() or entry.compress_type != ZIP_DEFLATED or entry.flag_bits & 1:
                continue
            h = entry.header_offset
            if blob[h:h + 4] != b"PK\x03\x04":
                raise ValueError("invalid local header")
            name = int.from_bytes(blob[h + 26:h + 28], "little")
            extra = int.from_bytes(blob[h + 28:h + 30], "little")
            start = h + 30 + name + extra
            spans.append((i, entry, start, start + entry.compress_size))
    physical = sorted((start, end) for _, _, start, end in spans)
    if any(start >= end or end > len(blob) for start, end in physical) or any(
            right > left for (_, right), (left, _) in zip(physical, physical[1:])):
        raise ValueError("invalid or overlapping method-8 ranges")
    return spans


def replace_payloads(blob, spans, word):
    result = bytearray(blob)
    offset = 0
    for _, _, start, end in spans:
        length = end - start
        result[start:end] = word[offset:offset + length]
        offset += length
    if offset != len(word):
        raise ValueError("replacement word length mismatch")
    return bytes(result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("enroll", "correct"))
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--member", type=int, help="central-directory ordinal; default pools all method-8 entries")
    ap.add_argument("--padding-only", action="store_true", help="enroll using only ignored bits")
    ap.add_argument("--tails-only", action="store_true", help="enroll using final-byte padding via zlib")
    ap.add_argument("--zlib", help="shared zlib library path for --tails-only")
    ap.add_argument("--whole-file", action="store_true", help="protect every physical ZIP bit, including metadata")
    args = ap.parse_args()
    if (args.padding_only or args.tails_only) and args.action != "enroll":
        ap.error("switch selection applies to the writer")
    if args.zlib and not args.tails_only:
        ap.error("--zlib requires --tails-only")
    if args.whole_file and args.member is not None:
        ap.error("--whole-file and --member select different protection profiles")
    blob = args.input.read_bytes()
    if args.whole_file and args.action == "correct":
        result = correct(blob)
        if result is None:
            ap.exit(2, "No codeword within the two-bit radius.\n")
        with ZipFile(BytesIO(result)) as archive:
            if archive.testzip() is not None:
                ap.exit(2, "Corrected container failed ordinary ZIP validation.\n")
        with args.output.open("xb") as f:
            f.write(result)
        return
    spans = members(blob)
    if args.member is not None:
        spans = [item for item in spans if item[0] == args.member]
    if not spans and not args.whole_file:
        ap.exit(2, "No selected method-8 payloads.\n")
    parts = [blob[a:b] for _, _, a, b in spans]
    if args.action == "enroll":
        from zip_tail import TailReader
        reader = TailReader(args.zlib) if args.tails_only else None
        physical = (blob, [a for _, _, a, _ in spans]) if args.whole_file else None
        word, report = enroll(parts, inventory=False, padding_only=args.padding_only, tail_reader=reader,
                              physical=physical)
        print(json.dumps(report))
        if word is None:
            ap.exit(2, "Target syndrome unreachable in this switch family.\n")
    else:
        word = correct(b"".join(parts))
        if word is None:
            ap.exit(2, "No codeword within the two-bit radius.\n")
    result = word if args.whole_file else replace_payloads(blob, spans, word)
    with ZipFile(BytesIO(result)) as after, ZipFile(BytesIO(blob)) as before:
        if args.whole_file and after.testzip() is not None:
            ap.exit(2, "Container failed ordinary ZIP validation.\n")
        for i, _, _, _ in spans:
            plain = after.read(after.infolist()[i])
            if args.action == "enroll" and plain != before.read(before.infolist()[i]):
                raise ValueError("enrollment changed a member")
    with args.output.open("xb") as f:
        f.write(result)


if __name__ == "__main__":
    main()
