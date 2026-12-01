"""Exercise the mixed CRC derivative when the two compressed edits straddle a block."""
from itertools import product
import json
import struct
from mixed import crc
from clean_collision import huff
from extra_distance import inflate
from certify import Entry, classify
from fixtures import flip


def sample():
    plain=b"abcd"
    start=b"\x00"+struct.pack("<HH",4,65531)+plain
    bits=[]
    def number(v,n): bits.extend((v>>j)&1 for j in range(n))
    def code(v,n): bits.extend((v>>j)&1 for j in reversed(range(n)))
    number(1,1);number(1,2)
    bits.extend(huff(265)); number(0,1)  # copy length 11, distance four
    distance=8*len(start)+len(bits)
    code(3,5)
    bits.extend(huff(259));code(2,5)     # a following copy reads the changed region
    bits.extend(huff(256))
    bits.extend([0]*(-len(bits)%8))
    raw=start+bytes(sum(bits[j+k]<<k for k in range(8)) for j in range(0,len(bits),8))
    return raw,distance


def main():
    raw,distance=sample(); n=4+11+5
    base=inflate(raw,n); assert base is not None
    cases=nonzero=verified=0
    for a,b in product(range(40,72),[distance+3,distance+4]):
        x,y,z=[inflate(flip(raw,m),n) for m in ([a],[b],[a,b])]
        assert all(p is not None for p in (x,y,z))
        mixed=crc(base)^crc(x)^crc(y)^crc(z)
        info,outputs=classify(Entry(raw,n,crc(z)),radius=2,seconds=5)
        assert info["status"] in ("unique","ambiguous") and z in outputs
        cases+=1
        if mixed:
            nonzero+=1
            assert info["counters"]["nonzero_cross_hits"]>0,(a,b,mixed,info)
            verified+=1
    print(json.dumps(dict(cross_block_pairs=cases,nonzero=nonzero,
                          nonzero_pairs_recovered=verified,raw=raw.hex()),indent=2))


if __name__=="__main__":main()
