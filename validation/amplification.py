"""Construct growing plaintext lists with one fixed table and separated CRC-neutral cells."""
from itertools import combinations
import json
import zlib
from clean_collision import dependency,huff,match
from mixed import ROOT,crc
from extra_distance import inflate
from fixtures import container,flip


def pack(bits):
    raw=bytearray((len(bits)+7)//8)
    for i,b in enumerate(bits):
        raw[i//8] |= b << (i%8)
    return bytes(raw)


def cell():
    support=dependency(3)
    chosen=[j for j in range(33) if support>>j&1]
    first=chosen[0]; tokens=[]; literal_bit=None
    for j in range(33):
        if j==first:
            literal_bit=len(tokens)+7
        if j in chosen and j!=first:
            tokens.extend(match(3,3*(j-first)))
        else:
            tokens.extend(huff(0)*3)
    alternate=bytearray(99)
    for j in chosen:alternate[3*j]=1
    assert literal_bit is not None and crc(bytes(99))==crc(alternate)
    return tuple(tokens),literal_bit,bytes(alternate)


def main():
    tokens,p,alternate=cell();rows=[]
    for m,k in [(1,1),(4,2),(16,3),(64,2)]:
        raw=pack((1,1,0)+tokens*m+huff(256))
        baseline=bytes(99*m);target=zlib.crc32(baseline)
        assert inflate(raw,len(baseline))==baseline
        positions=[3+len(tokens)*i+p for i in range(m)]
        if m==64:
            (ROOT/"validation/witnesses/large-list.zip").write_bytes(container(raw,len(baseline),target,b"x"))
        count=0;checked_ref=0;outputs=set()
        for d in range(k+1):
            for ids in combinations(range(m),d):
                edited=flip(raw,[positions[i] for i in ids])
                expected=b"".join(alternate if i in ids else bytes(99) for i in range(m))
                actual=zlib.decompress(edited,-15)
                assert actual==expected and zlib.crc32(actual)==target
                assert inflate(edited,len(expected))==expected and crc(expected)==target
                checked_ref+=1
                outputs.add(actual);count+=1
        assert count==len(outputs)
        rows.append(dict(cells=m,radius=k,compressed_bytes=len(raw),output_bytes=len(baseline),
                         distinct_constructed=count,bitserial_checks=checked_ref,crc=f"{target:08x}"))
    print(json.dumps(dict(cell_bits=len(tokens),variable_bit_in_cell=p,rows=rows),indent=2))


if __name__=="__main__":main()
