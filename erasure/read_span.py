"""Read an exact byte range only when a replayed certificate covers every position."""

import argparse
import base64
import json
from pathlib import Path
import sys

from recover import solve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("certificate", type=Path)
    parser.add_argument("--offset", type=int)
    parser.add_argument("--length", type=int)
    parser.add_argument("-o", type=Path, help="save only the requested certified range")
    args = parser.parse_args()
    req, cert = [json.loads(x.read_text(encoding="utf-8")) for x in (args.request, args.certificate)]
    if cert != solve(req, controls="cold" in cert):
        raise SystemExit("certificate differs from replay")
    if cert["status"] == "empty":
        raise SystemExit("observation has no legal completion")
    runs = [(s, base64.b64decode(raw, validate=True)) for s, raw in cert["spans"]]
    if args.offset is None and args.length is None and args.o is None:
        for s, raw in runs:
            print(s, s + len(raw))
        return
    if args.offset is None or args.length is None or args.offset < 0 or args.length <= 0:
        parser.error("specify a nonnegative offset and a positive length")
    end = args.offset + args.length
    for start, buf in runs:
        if start <= args.offset and end <= start + len(buf):
            part = buf[args.offset - start:end - start]
            if args.o:
                if args.o.resolve() in (args.request.resolve(), args.certificate.resolve()):
                    parser.error("output must differ from observation and certificate")
                args.o.write_bytes(part)
            else:
                sys.stdout.buffer.write(part)
            return
    raise SystemExit("requested range includes an uncertified or out-of-bounds byte")


if __name__ == "__main__":
    main()
