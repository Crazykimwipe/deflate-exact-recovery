"""Check document-level evidence for the archived Dickens and PDF witnesses."""
import argparse
import csv
import hashlib
from itertools import groupby
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from mixed import ROOT
from certify import read_entry, replay


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_pdf(path):
    result = {}
    for name, args in (("pdfinfo", [str(path)]), ("qpdf", ["--check", str(path)]),
                       ("pdftotext", ["-enc", "UTF-8", str(path), "-"])):
        p = subprocess.run([name, *args], capture_output=True, timeout=30)
        result[name + "_rc"] = p.returncode
        result[name + "_stderr"] = bool(p.stderr.strip())
        if name == "pdfinfo":
            pages = re.search(rb"^Pages:\s+(\d+)", p.stdout, re.M)
            result["pages"] = int(pages[1]) if pages else None
        elif name == "pdftotext":
            result["text_bytes"] = len(p.stdout)
            result["text_sha256"] = digest(p.stdout)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    val = ROOT / "validation"
    texts = []
    for name in ("source", "alternate"):
        with ZipFile(val / "witnesses" / ("dickens-" + name + ".zip")) as z:
            texts.append(z.read("x"))
    a, b = texts
    assert len(a) == len(b)
    spans = []
    offsets = (i for i, (x, y) in enumerate(zip(a, b)) if x != y)
    for _, group in groupby(enumerate(offsets), lambda pair: pair[1] - pair[0]):
        positions = [p for _, p in group]
        lo, hi = positions[0], positions[-1] + 1
        spans.append(dict(offset=lo, original=a[lo:hi].decode("ascii"),
                          alternative=b[lo:hi].decode("ascii")))
    record = next(r for r in json.loads((ROOT / "packers/manifest.json").read_text()) if r["id"] == "zipfile-pdf")
    entry = read_entry(ROOT / "packers/cases" / record["archive"], record["entry"], 4 << 20)
    original = ROOT / "packers/originals" / record["original"]
    assert digest(original.read_bytes()) == record["original_sha256"]
    baseline = check_pdf(original)
    rows = []
    with TemporaryDirectory() as temp, (val / "pdf-witnesses.csv").open() as f:
        path = Path(temp) / "candidate.pdf"
        for candidate in csv.DictReader(f):
            mask = [int(candidate[k]) for k in ("bit1", "bit2")]
            data = replay(entry, mask)
            assert digest(data) == candidate["plaintext_sha256"]
            path.write_bytes(data)
            rows.append(dict(bits=mask, sha256=digest(data), **check_pdf(path)))
    assert len({r["sha256"] for r in rows}) == len(rows) == 720
    assert any(r["sha256"] == record["original_sha256"] and all(r[k] == v for k, v in baseline.items()) for r in rows)
    versions = {}
    for tool in ("pdfinfo", "qpdf", "pdftotext"):
        run = subprocess.run([tool, "--version" if tool == "qpdf" else "-v"], capture_output=True, text=True, check=True)
        versions[tool] = (run.stdout + run.stderr).splitlines()[0]
    payload = dict(versions=versions, original_sha256=record["original_sha256"],
                   original=baseline, dickens=spans, pdf=rows)
    args.output.write_text(json.dumps(payload, indent=2) + "\n")


if __name__ == "__main__":
    main()
