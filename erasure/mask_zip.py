"""Build a redacted observation from a ZIP whose unreadable interval keeps its file position."""

import argparse
import json
from pathlib import Path
import struct
import zipfile

from recover import pack


def observation(path, member, offset, length, archive_relative):
    with zipfile.ZipFile(path) as z:
        matches = [m for m in z.infolist() if m.filename == member]
        if len(matches) != 1:
            raise ValueError("member name must identify exactly one central-directory entry")
        info = matches[0]
        if info.compress_type != 8 or info.flag_bits & 1:
            raise ValueError("requires an unencrypted DEFLATE entry")
        end_directory = z.start_dir
    with path.open("rb") as source:
        source.seek(info.header_offset)
        header = source.read(30)
        if len(header) != 30 or header[:4] != b"PK\x03\x04":
            raise ValueError("invalid local header")
        name_bytes, extra = struct.unpack_from("<HH", header, 26)
        start = info.header_offset + 30 + name_bytes + extra
        gap = offset - start if archive_relative else offset
        if length < 1 or gap < 0 or gap + length > info.compress_size or start + info.compress_size > end_directory:
            raise ValueError("erasure is outside the designated physical payload")
        source.seek(start)
        left = source.read(gap)
        source.seek(start + gap + length)
        right_length = info.compress_size - gap - length
        right = source.read(right_length)
        if len(left) != gap or len(right) != right_length:
            raise ValueError("truncated known interval")
    return pack(left, length, right, info.file_size, info.CRC)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("member")
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--archive-offset", type=int)
    g.add_argument("--payload-offset", type=int)
    parser.add_argument("--length", required=True, type=int)
    parser.add_argument("-o", type=Path, required=True)
    args = parser.parse_args()
    if args.o.resolve() == args.archive.resolve():
        parser.error("observation output must differ from the archive")
    archive_relative = args.archive_offset is not None
    req = observation(args.archive, args.member, args.archive_offset if archive_relative else args.payload_offset,
                      args.length, archive_relative)
    args.o.write_text(json.dumps(req, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
