"""Build ZIP and gzip files that differ from the original in a few compressed
bits, decompress without any error, and pass every integrity check.

The archives are written by Python's own zipfile and gzip modules with their
default DEFLATE settings (zlib level 6), so the stream is exactly what a user
would get. Only the listed bits of the compressed payload are flipped
afterwards; sizes, CRC-32 and all headers are left as the tools wrote them.

usage: python3 examples/undetected/make.py NAME SOURCE BIT [BIT ...]
writes examples/undetected/NAME-original.zip, NAME-flipped.zip, NAME-flipped.gz
and NAME.json (bits, byte offsets in the archive, changed output bytes).
"""
import gzip
import hashlib
import io
import json
import os
import struct
import sys
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))


def payload_offset_zip(blob):
    assert blob[:4] == b"PK\x03\x04"
    n, m = struct.unpack_from("<HH", blob, 26)
    return 30 + n + m


def build(name, src, bits):
    data = open(src, "rb").read()
    member = os.path.basename(src)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        zi = zipfile.ZipInfo(member, date_time=(2026, 12, 11, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, data)
    original = buf.getvalue()
    off = payload_offset_zip(original)
    flipped = bytearray(original)
    for b in bits:
        flipped[off + b // 8] ^= 1 << (b % 8)
    flipped = bytes(flipped)
    # The same raw DEFLATE stream inside a gzip member.
    g = gzip.compress(data, compresslevel=6, mtime=0)
    graw = zlib.compressobj(6, zlib.DEFLATED, -15)
    raw = graw.compress(data) + graw.flush()
    goff = 10
    assert g[goff:goff + len(raw)] == raw, "gzip stream differs from zipfile stream"
    gf = bytearray(g)
    for b in bits:
        gf[goff + b // 8] ^= 1 << (b % 8)
    # What comes out.
    with zipfile.ZipFile(io.BytesIO(flipped)) as z:
        assert z.testzip() is None
        out = z.read(member)
    assert len(out) == len(data) and zlib.crc32(out) == zlib.crc32(data) and out != data
    diff = [i for i in range(len(data)) if out[i] != data[i]]
    for suffix, blob in (("original.zip", original), ("flipped.zip", flipped), ("flipped.gz", bytes(gf))):
        with open(os.path.join(HERE, f"{name}-{suffix}"), "wb") as f:
            f.write(blob)
    with open(os.path.join(HERE, f"{name}-decoded"), "wb") as f:
        f.write(out)
    info = {
        "source": src, "member": member, "size": len(data), "compressed": len(raw),
        "crc32": f"{zlib.crc32(data):08x}", "sha256_original": hashlib.sha256(data).hexdigest(),
        "sha256_decoded": hashlib.sha256(out).hexdigest(),
        "flipped_payload_bits": bits,
        "zip_byte_offsets": [off + b // 8 for b in bits], "zip_bit_in_byte": [b % 8 for b in bits],
        "changed_output_bytes": len(diff), "changed_ranges": ranges(diff),
        "excerpts": [{"offset": a, "original": data[max(0, a - 20):b + 21].decode("utf-8", "replace"),
                      "decoded": out[max(0, a - 20):b + 21].decode("utf-8", "replace")}
                     for a, b in ranges(diff)[:6]],
    }
    with open(os.path.join(HERE, f"{name}.json"), "w") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    print(json.dumps(info, indent=1, ensure_ascii=False)[:3000])


def ranges(idx):
    out = []
    for i in idx:
        if out and i <= out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]])
