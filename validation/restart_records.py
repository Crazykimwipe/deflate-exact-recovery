"""Known-writer witnesses with independently restartable 514-byte records."""
from itertools import combinations,product
import json
import random
import zlib
from pathlib import Path
from clean_collision import dependency
from fixtures import container
from extra_distance import inflate


def records():
    pattern=bytearray(418)
    mask=dependency(13)
    for j in range(mask.bit_length()):
        pattern[1+13*j]=(mask>>j)&1
    rng=random.Random(18)
    tail=bytes(rng.randrange(8) for _ in range(96))
    return [bytes(a*x for x in pattern)+tail for a in (3,4,5,7)]


def encode(items):
    c=zlib.compressobj(6,zlib.DEFLATED,-15)
    blocks=[c.compress(item)+c.flush(zlib.Z_FULL_FLUSH) for item in items]
    return b"".join(blocks),c.flush()


def main():
    choices=records()
    forms=[encode([p])[0] for p in choices]
    base=int.from_bytes(forms[0],"little")
    bits=[(base^int.from_bytes(f,"little")).bit_length()-1 for f in forms[1:]]
    assert all(f[0]&7==4 for f in forms)
    assert len(set(map(len,forms)))==1 and len(set(bits))==3
    assert all((base^int.from_bytes(f,"little")).bit_count()==1 for f in forms[1:])
    assert len(set(map(zlib.crc32,choices)))==1 and len(set(choices))==4
    m=32
    received,end=encode([choices[0]]*m)
    assert end==b"\x03\x00" and received==forms[0]*m
    whole=received+end
    target=zlib.crc32(choices[0]*m)
    counts=[]
    plain_counts=[]
    def default_stream(data):
        writer=zlib.compressobj(6,zlib.DEFLATED,-15)
        return writer.compress(data)+writer.flush()
    ordinary=default_stream(choices[0]*m)
    ordinary_bits=int.from_bytes(ordinary,"little")
    for d in range(3):
        count=0
        ordinary_count=0
        for loc in combinations(range(m),d):
            for alternatives in product((1,2,3),repeat=d):
                ids=[0]*m
                for i,v in zip(loc,alternatives):ids[i]=v
                items=[choices[v] for v in ids]
                body,stop=encode(items)
                candidate=body+stop
                assert candidate==b"".join(forms[v] for v in ids)+end
                delta=int.from_bytes(candidate,"little")^int.from_bytes(whole,"little")
                assert delta.bit_count()==d and zlib.decompress(candidate,-15)==b"".join(items)
                assert zlib.crc32(b"".join(items))==target
                default=default_stream(b"".join(items))
                if len(default)==len(ordinary) and (int.from_bytes(default,"little")^ordinary_bits).bit_count()<=2:
                    ordinary_count+=1
                count+=1
        counts.append(count)
        plain_counts.append(ordinary_count)
    assert inflate(whole,514*m)==choices[0]*m
    arc=container(whole,514*m,target,b"x")
    (Path(__file__).parent/"witnesses"/"restart-list.zip").write_bytes(arc)
    print(json.dumps(dict(zlib=zlib.ZLIB_RUNTIME_VERSION,records=m,payload_bytes=len(whole),
                          zip_bytes=len(arc),plaintext_bytes=514*m,crc=f"{target:08x}",
                          segment_bytes=len(forms[0]),local_bits=bits,
                          lower_bounds_by_exact_weight=counts,default_bytes=len(ordinary),
                          no_flush_in_radius_two_by_changed_record_count=plain_counts),indent=2))


if __name__=="__main__":main()
