"""Construct pair-dependent explanations of exactly one compressed bit for a plaintext clique."""
from itertools import combinations
import json
import zlib

from clean_collision import dependency, huff, match
from amplification import pack
from extra_distance import inflate
from fixtures import flip


def payload_length(m):
    # One nonfinal Huffman body, a stored block for alignment, a padding budget,
    # and one byte-aligned final stored block. Every pair uses the same length.
    return (13+25*m+7)//8 + 29


def padded_body(tokens, m):
    bits = (0, 1, 0) + tuple(tokens) + huff(256) + (0, 0, 0)
    aligned = pack(bits) + bytes.fromhex("0000ffff")
    gap = payload_length(m) - len(aligned) - 5
    six = gap % 5
    five = (gap-6*six)//5
    assert five >= 0
    return (aligned + bytes.fromhex("000000ffff")*five +
            bytes.fromhex("02000000ffff")*six + bytes.fromhex("010000ffff"))


def explanations(x, y, m):
    assert 0 <= x < 1<<m and 0 <= y < 1<<m and x != y and 3*(m-1)<=32768
    first = {}
    tokens = []
    flips = []
    for j in range(m):
        a, b = (x >> j)&1, (y >> j)&1
        orientation = (a,b)
        if a != b and orientation in first:
            tokens.extend(match(3,3*(j-first[orientation])))
        else:
            if a != b:
                first[orientation]=j
                flips.append(3+len(tokens)+7)
            tokens.extend(huff(a)+huff(0)*2)
    left=padded_body(tokens,m)
    if len(flips)==1:
        flips.append(8*(len(left)-5)+7)
    return left,flip(left,flips),flip(left,flips[:1]),flips


def plain(x,m):
    return b"".join(bytes(((x>>j)&1,0,0)) for j in range(m))


def syndrome(raw):
    result=0
    for i,byte in enumerate(raw):
        for b in range(8):
            if byte&(1<<b):
                result^=1+8*i+b
    return result


def check(x,y,m):
    a,b,r,positions=explanations(x,y,m)
    assert len(a)==len(b)==len(r)==payload_length(m)
    for raw,word,pos in zip((a,b),(x,y),positions):
        expected=plain(word,m)
        assert inflate(raw,3*m)==zlib.decompress(raw,-15)==expected
        assert (syndrome(raw)^syndrome(r))==pos+1 and flip(r,[pos])==raw
    return positions


def main():
    for x,y in combinations(range(64),2):
        check(x,y,6)
    m=10923
    check(0,(1<<(m-1))|1,m)
    check(1,(1<<(m-1)),m)
    # A common ZIP CRC as well as common byte lengths at the upper endpoint.
    support=dependency(3)
    x=1<<((support & -support).bit_length()-1)
    y=x^support
    assert zlib.crc32(plain(x,m))==zlib.crc32(plain(y,m))
    positions=check(x,y,m)
    print(json.dumps(dict(exhaustive_six_pairs=2016,max_coordinates=m,
                          output_bytes=3*m,compressed_bytes=payload_length(m),
                          compressed_syndrome_bits=(8*payload_length(m)).bit_length(),
                          endpoint_equal_crc_positions=positions),indent=2))


if __name__=="__main__":main()
