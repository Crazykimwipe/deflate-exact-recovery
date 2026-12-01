"""Measure exact writer consistency on previously disclosed ZIP repair candidates."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import csv
import ctypes
from itertools import islice
import json
import multiprocessing
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tempfile
import time
from zipfile import ZipFile
import zlib

from matched_trials import (
    HERE, ROOT, calgary_inputs, flip, inflate, input_rows, old_inputs, sha,
)
from certify import read_entry
from phase_verify import Libdeflate


SEVEN = "7zip-5"
LEVELS = tuple(f"zlib-{i}" for i in range(1, 10))
WRITERS = (*LEVELS, SEVEN)
prefix_check = None
seven = None


def zlib_payload(plain, level):
    encoder = zlib.compressobj(level, zlib.DEFLATED, -15)
    return encoder.compress(plain) + encoder.flush()


def seven_payload(plain):
    with tempfile.TemporaryDirectory(prefix="writer-zip-") as directory:
        folder = Path(directory)
        source = folder / "x"
        source.write_bytes(plain)
        archive = folder / "result.zip"
        subprocess.run([seven, "a", "-tzip", "-mm=Deflate", "-mx=5", "-mmt=1",
                        str(archive), "x"], cwd=folder, check=True, capture_output=True, timeout=90)
        blob = archive.read_bytes()
        with ZipFile(archive) as zipfile:
            info = zipfile.getinfo("x")
        header = info.header_offset
        assert blob[header:header + 4] == b"PK\x03\x04"
        start = header + 30 + sum(struct.unpack_from("<HH", blob, header + 26))
        return info.compress_type, blob[start:start + info.compress_size]


def configure(seven_path, helper):
    global prefix_check, seven
    seven = seven_path
    if helper is not None:
        library = ctypes.CDLL(str(helper))
        prefix_check = library.writer_prefix
        prefix_check.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.c_char_p, ctypes.c_uint,
                                 ctypes.c_int, ctypes.POINTER(ctypes.c_uint),
                                 ctypes.POINTER(ctypes.c_uint)]
        prefix_check.restype = ctypes.c_int


def compare(encoding, received):
    if len(encoding) != len(received):
        return dict(status="length", encoded_bytes=len(encoding))
    change = int.from_bytes(encoding, "little") ^ int.from_bytes(received, "little")
    distance = change.bit_count()
    if distance > 2:
        return dict(status="distance", encoded_bytes=len(encoding), distance=distance)
    mask = []
    while change:
        lowest = change & -change
        mask.append(lowest.bit_length() - 1)
        change ^= lowest
    return dict(status="pass", encoded_bytes=len(encoding), distance=distance, mask=mask)


def check_zlib(plain, received, level):
    if prefix_check is not None:
        cursor, distance = ctypes.c_uint(), ctypes.c_uint()
        code = prefix_check(plain, len(plain), received, len(received), level,
                            ctypes.byref(cursor), ctypes.byref(distance))
        if code == 1:
            return dict(status="prefix-distance", compared_bytes=cursor.value,
                        distance_lower_bound=distance.value)
        if code == 2:
            return dict(status="prefix-length", encoded_bytes_lower_bound=cursor.value)
        assert code == 0
        if cursor.value != len(received):
            return dict(status="length", encoded_bytes=cursor.value)
    return compare(zlib_payload(plain, level), received)


def verify_candidate(job):
    candidate, received, expanded_bytes, target = job
    assert len(candidate) == expanded_bytes and zlib.crc32(candidate) == target
    verdicts = {name: check_zlib(candidate, received, i)
                for i, name in enumerate(LEVELS, 1)}
    method, encoded = seven_payload(candidate)
    verdicts[SEVEN] = (compare(encoded, received) if method == 8 else
                       dict(status="method", method=method, encoded_bytes=len(encoded)))
    return verdicts


@lru_cache(maxsize=4)
def reference_levels(plain):
    return tuple(zlib_payload(plain, i) for i in range(1, 10))


def archive_jobs(cache):
    sources, _ = old_inputs(cache)
    geometry = json.loads((HERE / "matched-geometry.json").read_text(encoding="utf-8"))
    independent = Libdeflate()

    def saved(key, raw, original):
        method, encoded = (seven_payload(original) if key.endswith("-7zip") else
                           (8, zlib_payload(original, 6)))
        assert method == 8 and encoded == raw, f"historical writer did not reproduce {key}"
        return SEVEN if key.endswith("-7zip") else "zlib-6"

    exact = {key: saved(key, raw, original) for key, (raw, original) in sources.items()}
    try:
        for row in geometry["ambiguous_draws"]:
            key, trial, damage = row["key"], row["trial"], row["damage"]
            raw, original = sources[key]
            received = flip(raw, damage)
            yield "archive", key, trial, damage, original, received, original, exact[key], False
            for witness in row["alternative_endpoints"]:
                mask = witness["repair"]
                plain = independent(flip(received, mask), len(original))
                assert plain != original and zlib.crc32(plain) == zlib.crc32(original)
                yield "archive", key, trial, mask, plain, received, original, exact[key], False

        manifest = json.loads((ROOT / "packers/manifest.json").read_text(encoding="utf-8"))
        row = next(r for r in manifest if r["id"] == "zipfile-pdf")
        entry = read_entry(ROOT / "packers/cases" / row["archive"], row["entry"], 4 << 20)
        original = (ROOT / "packers/originals" / row["original"]).read_bytes()
        assert sha(original) == row["original_sha256"]
        assert zlib_payload(original, 6) == flip(entry.data, row["bits"])
        document = json.loads((HERE / "document-checks.json").read_text(encoding="utf-8"))
        clean = {r["sha256"] for r in document["pdf"]
                 if all(r[t + "_rc"] == 0 and not r[t + "_stderr"]
                        for t in ("pdfinfo", "qpdf", "pdftotext"))}
        with (HERE / "pdf-witnesses.csv").open(encoding="utf-8") as certificate:
            for j, item in enumerate(csv.DictReader(certificate), 1):
                mask = [int(item[bit]) for bit in ("bit1", "bit2")]
                value = independent(flip(entry.data, mask), len(original))
                digest = sha(value)
                assert digest == item["plaintext_sha256"] and zlib.crc32(value) == entry.crc
                yield "pdf", "zipfile-pdf", j, mask, value, entry.data, original, "zlib-6", digest in clean

        key = "dickens-30k-zlib"
        raw, original = sources[key]
        for j, name in enumerate(("source", "alternate"), 1):
            entry = read_entry(HERE / "witnesses/dickens-received.zip", "x", 1 << 20)
            endpoint = read_entry(HERE / f"witnesses/dickens-{name}.zip", "x", 1 << 20)
            mask = compare(endpoint.data, entry.data)["mask"]
            value = independent(endpoint.data, len(original))
            yield "dickens-midpoint", key, j, mask, value, entry.data, original, exact[key], False

        for row in input_rows(HERE / "phase-spectrum.jsonl"):
            key = row["key"]
            raw, original = sources[key]
            yield "clean", key, 0, [], original, raw, original, exact[key], False
            for j, mask in enumerate(row["silent_masks"], 1):
                value = independent(flip(raw, mask), len(original))
                assert value != original and zlib.crc32(value) == zlib.crc32(original)
                yield "clean", key, j, mask, value, raw, original, exact[key], False
    finally:
        independent.free(independent.ctx)


def calgary_jobs(cache, more):
    sources, _, manifest = calgary_inputs(cache)
    archived = json.loads((HERE / "calgary-matched.json").read_text(encoding="utf-8"))
    assert manifest == archived["scorer_manifest"]
    for row in [*input_rows(HERE / "calgary-matched.jsonl"), *more]:
        if row["status"] != "ambiguous":
            continue
        key, trial, damage = row["key"], row["trial"], row["damage"]
        raw, original = sources[key]
        assert zlib_payload(original, 6) == raw
        received = flip(raw, damage)
        yield "calgary", key, trial, damage, original, received, original, "zlib-6", False
        for mask in row["bit_masks"]:
            value = inflate(flip(received, mask), len(original))
            assert value is not None and zlib.crc32(value) == zlib.crc32(original)
            if value != original:
                yield "calgary", key, trial, mask, value, received, original, "zlib-6", False


def record_result(sample, verdicts, ordinal, decode):
    cohort, key, trial, mask, plain, received, original, exact, document_clean = sample
    historical = plain == original
    accepted = [name for name in WRITERS if verdicts[name]["status"] == "pass"]
    audit = historical or bool(accepted) or ordinal % 47 == 0
    if audit:
        for encoded, name in zip(reference_levels(plain), LEVELS, strict=True):
            assert (compare(encoded, received)["status"] == "pass") == (name in accepted)
    if historical:
        assert exact in accepted
    for mask in {tuple(verdicts[name]["mask"]) for name in accepted}:
        back = decode(flip(received, mask), len(plain))
        assert back == plain
    return dict(cohort=cohort, key=key, trial=trial, candidate_mask=mask,
                historical=historical, sha256=sha(plain), writer=exact, document_clean=document_clean,
                known_writer_accepts=exact in accepted, catalogue_accepts=bool(accepted),
                verified_against_full_zlib=audit, checks=verdicts)


def summarize(rows):
    tables = defaultdict(Counter)
    seen = set()
    for row in rows:
        cohort = row["cohort"]
        labels = [cohort + ("_historical" if row["historical"] else "_alternative")]
        if not row["historical"] and row["document_clean"]:
            labels.append("pdf_three_inspectors_alternative")
        if cohort == "clean" and not row["historical"]:
            identity = row["key"], row["sha256"]
            if identity not in seen:
                labels.append("clean_distinct_plaintext_per_encoding")
                seen.add(identity)
        for label in labels:
            target = tables[label]
            target["total"] += 1
            for name in ("known_writer_accepts", "catalogue_accepts", "verified_against_full_zlib"):
                target[name] += row[name]
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", choices=("archive", "calgary"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--helper", type=Path)
    parser.add_argument("--seven", default=shutil.which("7z") or shutil.which("7zz"))
    parser.add_argument("--additional", type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    assert args.seven
    helper = args.helper.resolve() if args.helper else None
    configure(args.seven, helper)
    if args.cohort == "archive":
        assert zlib.ZLIB_RUNTIME_VERSION == "1.2.11"
        samples, workers = archive_jobs(args.input), 6
    else:
        assert zlib.ZLIB_RUNTIME_VERSION == "1.3.1"
        samples = calgary_jobs(args.input, input_rows(args.additional) if args.additional else ())
        workers = 2
    version = subprocess.check_output([seven, "i"], text=True)
    version = next(line.strip() for line in version.splitlines() if "7-Zip" in line)
    start = time.monotonic()
    context = multiprocessing.get_context("spawn")
    previous = input_rows(args.output) if args.resume else []
    for row in previous:
        cohort, key, trial, mask, plain, _, original, exact, document_clean = next(samples)
        assert (cohort, key, trial, mask, sha(plain), plain == original, exact, document_clean) == (
            row["cohort"], row["key"], row["trial"], row["candidate_mask"], row["sha256"],
            row["historical"], row["writer"], row["document_clean"])
    independent = Libdeflate() if args.cohort == "archive" else None
    try:
        with args.output.open("a" if args.resume else "x", encoding="utf-8") as output:
            with ProcessPoolExecutor(workers, mp_context=context, initializer=configure,
                                     initargs=(args.seven, helper)) as pool:
                index = len(previous)
                while batch := list(islice(samples, 3 * workers)):
                    blind = ((candidate, received, len(original), zlib.crc32(original))
                             for _, _, _, _, candidate, received, original, _, _ in batch)
                    for sample, verdicts in zip(batch, pool.map(verify_candidate, blind), strict=True):
                        index += 1
                        row = record_result(sample, verdicts, index, independent or inflate)
                        output.write(json.dumps(row, separators=(",", ":")) + "\n")
                        output.flush()
    finally:
        if independent:
            independent.free(independent.ctx)
    rows = input_rows(args.output)
    summary = summarize(rows)
    if args.cohort == "archive":
        assert {k: summary[k]["total"] for k in ("archive_historical", "archive_alternative",
                                                   "pdf_historical", "pdf_alternative",
                                                   "pdf_three_inspectors_alternative",
                                                   "clean_historical", "clean_alternative",
                                                   "dickens-midpoint_historical", "dickens-midpoint_alternative")} == {
               "archive_historical": 175, "archive_alternative": 320, "pdf_historical": 1,
               "pdf_alternative": 719, "pdf_three_inspectors_alternative": 515,
               "clean_historical": 55, "clean_alternative": 4240,
               "dickens-midpoint_historical": 1, "dickens-midpoint_alternative": 1}
    metadata = dict(cohort=args.cohort, variants=WRITERS, summary=summary, rows=len(rows),
                    zlib=zlib.ZLIB_RUNTIME_VERSION, sevenzip=version, python=platform.python_version(),
                    plan_sha256=sha((HERE / "FOLLOWUP-PLAN.md").read_bytes()), workers=workers,
                    resumed_rows=len(previous),
                    prefix_helper=sha(helper.read_bytes()) if helper else None,
                    wall_seconds_this_process=time.monotonic() - start)
    args.output.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
