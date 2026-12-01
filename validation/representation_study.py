"""Run the two fixed cohorts and the pooled-archive experiment."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from time import process_time
from zipfile import ZipFile
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from protected_zip import enroll, members, replace_payloads
from representation_code import correct, flip_bits


def sha(data):
    return sha256(data).hexdigest()


def score(parts, original_outputs, inventory, padding_only=False, tail_reader=None):
    started = process_time()
    encoded, info = enroll(parts, inventory=inventory, padding_only=padding_only, tail_reader=tail_reader)
    info["encode_cpu_s"] = round(process_time() - started, 6)
    info["encoded"] = encoded is not None
    if encoded is None:
        return info, None
    info["codeword_sha256"] = sha(encoded)
    offset = 0
    for part, expected in zip(parts, original_outputs, strict=True):
        checked = encoded[offset:offset + len(part)]
        assert zlib.decompress(checked, -15) == expected
        offset += len(part)
    assert len(encoded) == offset
    first, last = 0, 8 * len(encoded) - 1
    masks = [(), (first,), (first, last)]
    if len(parts) > 1:
        masks.append((8 * len(parts[0]) - 1, 8 * len(parts[0])))
    started = process_time()
    for mask in masks:
        assert correct(flip_bits(encoded, mask)) == encoded
    info["decode_controls_cpu_s"] = round(process_time() - started, 6)
    info["scorer_control_masks"] = masks
    return info, encoded


def measure(corpus, packages, sink, padding_only=False):
    archived = json.loads((HERE / "phase-inputs.json").read_text())["rows"]
    for row in ([] if padding_only else archived):
        prefix = corpus / "entries" / row["key"]
        raw = Path(str(prefix) + ".raw").read_bytes()
        plain = Path(str(prefix) + ".plain").read_bytes()
        assert sha(raw) == row["raw_sha256"] and sha(plain) == row["sha256"]
        info, _ = score([raw], [plain], True)
        sink(dict(cohort="archived", name=row["key"], compressed=len(raw), raw_sha256=sha(raw), **info))
    sources = json.loads((HERE / "representation-sources.json").read_text())
    for name, source in sources.items():
        blob = (packages / name).read_bytes()
        assert sha(blob) == source["sha256"]
        spans = members(blob)
        eligible = [s for s in spans if 0 < s[1].compress_size <= 131072 and s[1].file_size <= 1048576]
        eligible.sort(key=lambda s: (sha(s[1].filename.encode("utf8")), s[0]))
        with ZipFile(BytesIO(blob)) as original:
            for i, entry, a, b in ([] if padding_only else eligible[:64]):
                raw = blob[a:b]
                info, _ = score([raw], [original.read(entry)], True)
                sink(dict(cohort="entry", package=name, ordinal=i, name=entry.filename,
                          compressed=len(raw), expanded=entry.file_size, raw_sha256=sha(raw), **info))
            parts = [blob[a:b] for _, _, a, b in spans]
            outputs = [original.read(e) for _, e, _, _ in spans]
            info, encoded = score(parts, outputs, False, padding_only)
            if encoded is not None:
                new = replace_payloads(blob, spans, encoded)
                assert len(new) == len(blob)
                with ZipFile(BytesIO(new)) as modified:
                    assert modified.testzip() is None
                    for old, updated in zip(original.infolist(), modified.infolist(), strict=True):
                        assert original.read(old) == modified.read(updated)
                info["zip_sha256"] = sha(new)
            sink(dict(cohort="pooled-padding" if padding_only else "pooled",
                      package=name, members=len(spans), eligible=len(eligible),
                      archive_bytes=len(blob), compressed=sum(map(len, parts)), **info))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("packages", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--padding-only", action="store_true")
    args = ap.parse_args()
    tally = Counter()
    with args.output.open("w", encoding="utf8") as f:
        def sink(row):
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
            f.flush()
            tally[row["cohort"], row["encoded"]] += 1
            if row["cohort"] == "pooled":
                print(row["package"], row["encoded"], flush=True)
        measure(args.corpus, args.packages, sink, args.padding_only)
    print(tally)


if __name__ == "__main__":
    main()
