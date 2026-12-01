"""Prepare the declared corpus rows in a scratch directory. No files are executed."""
import argparse
import bz2
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
from zipfile import ZipFile
import zlib
from standard_witness import archive, payload

CANTERBURY = ("alice29.txt", "asyoulik.txt", "cp.html", "fields.c", "grammar.lsp",
              "kennedy.xls", "lcet10.txt", "plrabn12.txt", "ptt5", "sum", "xargs.1")
PILOT = ("alice29.txt", "cp.html", "fields.c", "ptt5", "xargs.1")
SILESIA_MD5 = {"dickens": "88334708559f6db57d79096bc0aca07e",
               "sao": "79e95a22e18cd82b7e42bf91b380d30b"}
TARGETS = (1, 10, 30, 60, 120, 250, 500)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def choose_prefix(data, target):
    # Same input prefix for both producers. Compression length need not be
    # monotone; retain the closest of the evaluated lengths, and report it.
    lo, hi = 1, len(data)
    best = (float("inf"), hi)
    while lo <= hi:
        n = (lo+hi)//2
        size = len(zlib.compress(data[:n]))-6
        best = min(best, (abs(size-target), n))
        if size < target:
            lo = n+1
        else:
            hi = n-1
    return data[:best[1]]


def prepare(cache):
    archive_path = cache/"cantrbry.tar.gz"
    if sha(archive_path.read_bytes()) != "f140e8a5b73d3f53198555a63bfb827889394a42f20825df33c810c3d5e3f8fb":
        raise ValueError("unexpected Canterbury archive")
    with tarfile.open(archive_path) as t:
        for name in CANTERBURY:
            plain = t.extractfile(name).read()
            yield name, "whole", plain
            if name in PILOT:
                yield name, "pilot160", plain[:160]
    for name, checksum in SILESIA_MD5.items():
        plain = bz2.decompress((cache/(name+".bz2")).read_bytes())
        if hashlib.md5(plain).hexdigest() != checksum:
            raise ValueError("unexpected Silesia member: "+name)
        for kib in TARGETS:
            yield name, str(kib)+"k", choose_prefix(plain, kib*1024)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    args = ap.parse_args()
    cache = args.cache.resolve()
    work = cache/"entries"
    work.mkdir(exist_ok=True)
    seven = shutil.which("7z") or shutil.which("7zz")
    if seven is None:
        raise ValueError("7z or 7zz is required")
    rows = []
    for name, extent, plain in prepare(cache):
        path = work/"x"
        path.write_bytes(plain)
        os.utime(path, (1577836800,1577836800))
        for producer in (("zlib",) if extent=="pilot160" else ("zlib","7zip")):
            key = "-".join((name,extent,producer))
            arcfile = work/(key+".zip")
            if producer == "zlib":
                blob = archive(plain)
                arcfile.write_bytes(blob)
                raw = payload(blob)
            else:
                # Always start with a new archive so update mode cannot keep a
                # previous payload with the same date and size.
                import tempfile
                with tempfile.TemporaryDirectory(dir=work) as td:
                    temp = Path(td)/"new.zip"
                    subprocess.run([seven,"a","-tzip","-mm=Deflate","-mx=5","-mmt=1",
                                    str(temp),"x"], cwd=work, check=True, stdout=subprocess.DEVNULL)
                    blob = temp.read_bytes()
                arcfile.write_bytes(blob)
                with ZipFile(BytesIO(blob)) as z:
                    entry = z.getinfo("x")
                    if entry.compress_type != 8 or z.read("x") != plain:
                        raise ValueError("producer did not emit a method-8 copy of "+key)
                    h = entry.header_offset
                    off = h+30+int.from_bytes(blob[h+26:h+28],"little")+int.from_bytes(blob[h+28:h+30],"little")
                    raw = blob[off:off+entry.compress_size]
            (work/(key+".raw")).write_bytes(raw)
            (work/(key+".plain")).write_bytes(plain)
            rows.append(dict(key=key, source=name, extent=extent, producer=producer,
                             size=len(plain), compressed=len(raw), sha256=sha(plain),
                             raw_sha256=sha(raw), crc32=f"{zlib.crc32(plain):08x}"))
    meta = dict(zlib=zlib.ZLIB_RUNTIME_VERSION,
                sevenzip=subprocess.check_output([seven,"i"],text=True).split("Libs:")[0].strip(),
                rows=rows)
    (cache/"phase-inputs.json").write_text(json.dumps(meta,indent=2)+"\n")
    print(len(rows),"archives")


if __name__=="__main__":
    main()
