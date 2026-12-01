"""Independent polynomial, error-ball and inflater checks for the writing profile."""
from itertools import combinations
import json
from pathlib import Path
import sys
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from amplification import pack
from clean_collision import huff, match
from extra_distance import inflate
from protected_zip import enroll, switches
from representation_code import correct, field_for, flip_bits


def rem(polynomial, divisor):
    while polynomial.bit_length() >= divisor.bit_length():
        polynomial ^= divisor << (polynomial.bit_length() - divisor.bit_length())
    return polynomial


def reference_columns(n, modulus):
    m = modulus.bit_length() - 1
    first = third = 1
    result = []
    for _ in range(n):
        result.append(first | (third << m))
        first = rem(first << 1, modulus)
        third = rem(third << 3, modulus)
    return result


def ball(bits):
    for weight in range(3):
        yield from combinations(range(bits), weight)


def reference_value(data, columns):
    value = 0
    for i, col in enumerate(columns):
        if (data[i // 8] >> (i % 8)) & 1:
            value ^= col
    return value


def check_algebra():
    rows = []
    for size in (1, 2, 3, 5, 9, 17, 32):
        n = 8 * size
        data = bytes((j*71 + 193) % 256 for j in range(size))
        field = field_for(data)
        cols = reference_columns(n, field.modulus)
        assert field.syndrome(data) == reference_value(data, cols)
        expected = {}
        for positions in ball(n):
            value = 0
            for p in positions:
                value ^= cols[p]
            assert value not in expected
            expected[value] = positions
            assert field.locate(value, n) == positions
        all_syndromes = field.m <= 6
        if all_syndromes:
            for value in range(1 << (2*field.m)):
                assert field.locate(value, n) == expected.get(value)
        assert field.locate(field.column(n), n) is None
        rows.append(dict(bits=n, masks=len(expected), all_syndromes=all_syndromes))
    return rows


def check_cube(data):
    original = zlib.decompress(data, -15)
    choices = list(switches(data))
    positions = [i for _, change in choices for i in change]
    assert len(positions) == len(set(positions))
    assert len(choices) <= 16
    feasible = []
    cols = reference_columns(8*len(data), field_for(data).modulus)
    for mask in range(1 << len(choices)):
        word = flip_bits(data, (p for j, (_, changes) in enumerate(choices)
                                if mask >> j & 1 for p in changes))
        assert zlib.decompress(word, -15) == inflate(word, len(original)) == original
        if reference_value(word, cols) == 0:
            feasible.append(word)
    encoded, report = enroll([data])
    assert (encoded is not None) == bool(feasible)
    if feasible:
        assert encoded in feasible
    return dict(raw_hex=data.hex(), choices=choices, words=1 << len(choices), rank=report["rank"],
                feasible_words=len(feasible))


def stored(i, final):
    return bytes([int(final), 1, 0, 254, 255, i])


def run():
    # Copies of length ten at distances five and six both overlap their destinations.
    first = (0, 1, 0) + huff(65)*6 + match(10, 5) + match(10, 6) + huff(256)
    cross = pack(first + (1, 0, 0)) + bytes.fromhex("0100feff42")
    worlds = [check_cube(data) for data in (
        cross, stored(65, True), pack((1, 1, 0) + huff(65) + huff(256)),
        stored(65, False) + stored(66, True))]
    assert sum(k == "pointer" for k, _ in worlds[0]["choices"]) == 2
    # Demand full syndromic rank, then damage every physical pair of the resulting
    # legal word, including stored headers, LEN/NLEN, raw literals and ignored bits.
    for count in range(2, 20):
        data = b"".join(stored(i, i == count-1) for i in range(count))
        codeword, report = enroll([data])
        if codeword is not None and report["rank"] == 2*report["degree"]:
            break
    else:
        raise AssertionError("missing full-rank small fixture")
    assert inflate(codeword, count) == zlib.decompress(codeword, -15) == bytes(range(count))
    checked = 0
    for positions in ball(8*len(codeword)):
        received = flip_bits(codeword, positions)
        assert correct(received) == codeword
        checked += 1
    return dict(field_checks=check_algebra(), independent_inflater_cubes=worlds,
                enrolled_exhaustive=dict(raw_hex=data.hex(), encoded_hex=codeword.hex(),
                                         bits=8*len(codeword), masks=checked))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
