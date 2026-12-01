"""Compare every parser-clean alternative with the historical PDF at 96 dpi."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops
from mixed import ROOT
from certify import read_entry, replay
from document_followup import digest


def pages(pdf, folder):
    result = subprocess.run(["pdftoppm", "-gray", "-r", "96", str(pdf), str(folder / "page")],
                            capture_output=True, timeout=60)
    rendered = []
    for path in sorted(folder.glob("page-*.pgm")):
        with Image.open(path) as im:
            rendered.append(im.copy())
    return rendered, result.returncode, bool(result.stderr.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    val = ROOT / "validation"
    doc = json.loads((val / "document-checks.json").read_text())
    alternatives = [r for r in doc["pdf"] if r["sha256"] != doc["original_sha256"]
                    and all(r[t + "_rc"] == 0 and not r[t + "_stderr"] for t in ("pdfinfo", "qpdf", "pdftotext"))]
    rec = next(r for r in json.loads((ROOT / "packers/manifest.json").read_text()) if r["id"] == "zipfile-pdf")
    entry = read_entry(ROOT / "packers/cases" / rec["archive"], rec["entry"], 4 << 20)
    original = ROOT / "packers/originals" / rec["original"]
    assert digest(original.read_bytes()) == doc["original_sha256"]
    rows = []
    with TemporaryDirectory() as temp:
        reference, rc, diagnostic = pages(original, Path(temp))
        assert rc == 0 and not diagnostic and len(reference) == doc["original"]["pages"]
        for row in alternatives:
            with TemporaryDirectory() as dest:
                folder = Path(dest)
                pdf = folder / "candidate.pdf"
                data = replay(entry, row["bits"])
                assert digest(data) == row["sha256"]
                pdf.write_bytes(data)
                imgs, rc, diagnostic = pages(pdf, folder)
                comparable = len(imgs) == len(reference) and all(
                    a.size == b.size for a, b in zip(imgs, reference))
                counts = [sum(ImageChops.difference(a, b).histogram()[1:])
                          for a, b in zip(imgs, reference)] if comparable else None
                rows.append(dict(bits=row["bits"], sha256=row["sha256"], returncode=rc,
                                 stderr=diagnostic, pages=len(imgs), changed_pixels=counts))
    version = subprocess.run(["pdftoppm", "-v"], check=True, capture_output=True, text=True).stderr.splitlines()[0]
    args.output.write_text(json.dumps(dict(dpi=96, renderer=version, pool=len(alternatives),
                                          page_sizes=[im.size for im in reference], rows=rows), indent=2) + "\n")


if __name__ == "__main__":
    main()
