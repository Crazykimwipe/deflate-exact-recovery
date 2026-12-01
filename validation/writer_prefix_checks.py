"""Compare the zlib prefix verifier with full one-shot output."""

import argparse
from collections import Counter
import json
from pathlib import Path
import random

from writer_consistency import check_zlib, compare, configure, flip, zlib_payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("helper", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    configure(None, args.helper.resolve())
    rng = random.Random(122703)
    verdicts = Counter()
    for size in (0, 1, 17, 258, 2048, 16383, 16384, 16385, 32768, 131072):
        for content in (rng.randbytes(size), bytes(rng.randrange(7) for _ in range(size)), b"x" * size):
            for level in range(1, 10):
                raw = zlib_payload(content, level)
                words = [raw[:-1], raw + b"\0"]
                words.extend(flip(raw, rng.sample(range(8 * len(raw)), bits)) for bits in range(4))
                for received in words:
                    expected = compare(raw, received)
                    tested = check_zlib(content, received, level)
                    assert (expected["status"] == "pass") == (tested["status"] == "pass")
                    if expected["status"] == "pass":
                        assert expected == tested
                    elif tested["status"] == "prefix-distance":
                        prefix = tested["compared_bytes"]
                        first_difference = int.from_bytes(raw[:prefix], "little") ^ int.from_bytes(received[:prefix], "little")
                        assert first_difference.bit_count() == tested["distance_lower_bound"] > 2
                    elif tested["status"] == "prefix-length":
                        assert len(raw) >= tested["encoded_bytes_lower_bound"] > len(received)
                    else:
                        assert expected == tested
                    verdicts[tested["status"]] += 1
    args.output.write_text(json.dumps(dict(seed=122703, checks=sum(verdicts.values()), verdicts=verdicts),
                                      indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
