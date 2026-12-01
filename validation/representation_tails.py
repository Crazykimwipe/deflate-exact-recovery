"""Check Z_BLOCK against the bit parser, then apply the frozen tail-only profile."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile
from time import process_time

from representation_study import HERE, members, replace_payloads, score, sha
from deflate_trace import token_trace
from zip_tail import TailReader


def batches(cache, reader):
    for group, folder, manifest in (("pilot", cache, "representation-sources.json"),
                                    ("confirmation", cache / "confirm", "representation-releases.json")):
        for name, record in json.loads((HERE / manifest).read_text()).items():
            start_time = process_time()
            blob = (folder / name).read_bytes()
            assert sha(blob) == record["sha256"]
            spans = members(blob)
            parts = [blob[a:b] for _, _, a, b in spans]
            if group == "pilot":
                for raw in parts:
                    last_end = token_trace(raw)[-1][0][2]
                    assert reader.count(raw) == 8 * len(raw) - last_end
            with ZipFile(BytesIO(blob)) as original:
                outputs = [original.read(entry) for _, entry, _, _ in spans]
                info, word = score(parts, outputs, True, tail_reader=reader)
                if word is not None:
                    new = replace_payloads(blob, spans, word)
                    assert len(new) == len(blob)
                    with ZipFile(BytesIO(new)) as modified:
                        assert modified.testzip() is None
                        for a, b in zip(original.infolist(), modified.infolist(), strict=True):
                            assert original.read(a) == modified.read(b)
                    info["zip_sha256"] = sha(new)
            seconds = process_time() - start_time
            row = dict(cohort=group, package=name, members=len(spans), compressed=sum(map(len, parts)),
                       archive_bytes=len(blob), zlib_version=reader.version.decode(), cpu_s=round(seconds, 6))
            if seconds > 600:
                yield dict(**row, encoded=None, status="incomplete_cpu_cap")
            else:
                yield dict(**row, **info)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--zlib")
    args = ap.parse_args()
    reader = TailReader(args.zlib)
    with args.output.open("w", encoding="utf8") as f:
        for row in batches(args.cache, reader):
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
            f.flush()
            print(row["package"], row["encoded"], flush=True)


if __name__ == "__main__":
    main()
