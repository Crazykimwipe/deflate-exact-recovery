"""Replay the certified-byte count for a published package case using its exact archive."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from mask_zip import observation
from recover import as_values, solve


HERE = Path(__file__).resolve().parent


def replay(case, archive):
    with (HERE / "data/entries.csv").open(encoding="utf-8", newline="") as stream:
        rows = {row["key"]: row for row in csv.DictReader(stream)}
    if case not in rows:
        raise ValueError("case ID is absent from data/entries.csv")
    row = rows[case]
    releases = json.loads((HERE / "data/releases.json").read_bytes())
    source = next(r for r in releases if (r["split"], r["archive"]) == (row["split"], row["archive"]))
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != source["sha256"]:
            raise ValueError("archive differs from the pinned source bytes")
    request = observation(archive, row["member"], int(row["archive_sector"]) * 512, 512, True)
    proof = solve(request)
    if (proof["request_sha256"], proof["route"], proof["status"]) != (row["request_sha256"], row["route"], row["status"]):
        raise ValueError("observation or recovery route differs from the study")
    known = as_values(proof["spans"], request["size"])
    with ZipFile(archive) as zipped:
        original = zipped.read(zipped.infolist()[int(row["index"])])
    if any(v >= 0 and v != real for v, real in zip(known, original, strict=True)):
        raise ValueError("a certified byte differs from the reference archive")
    after = known[int(row["eval_start"]):]
    count = sum(v >= 0 for v in after)
    if (count, len(after)) != (int(row["certified"]), int(row["post"])):
        raise ValueError("certified count differs from the study")
    return row["member"], count, len(after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", help="case ID from data/entries.csv")
    parser.add_argument("archive", type=Path, help="original ZIP, wheel or JAR for this case")
    args = parser.parse_args()
    member, count, total = replay(args.case, args.archive)
    print(f"{member}  {count:,} / {total:,} post-gap bytes certified")


if __name__ == "__main__":
    main()
