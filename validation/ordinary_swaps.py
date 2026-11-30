"""One-shot, default zipfile compression. Check every prespecified balanced pair swap."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json
import random
import zlib
from clean_collision import dependency
from standard_witness import archive,payload
from extra_distance import inflate


def run(m,seed):
    rng=random.Random(seed)
    backgrounds=list(range(2,256))
    rng.shuffle(backgrounds)
    pattern=bytearray(418)
    support=dependency(13)
    for pos in range(support.bit_length()):
        pattern[1+13*pos]=(support>>pos)&1
    variants=[[bytes(variable if bit else bg for bit in pattern) for variable in (0,1)]
              for bg in backgrounds[:m]]
    baseline=[v[j%2] for j,v in enumerate(variants)]
    original=b"".join(baseline)
    reference=archive(original)
    ref_raw=payload(reference); b=int.from_bytes(ref_raw,"little")
    ref_whole=int.from_bytes(reference,"little")
    crc=zlib.crc32(original)
    counts={}; examples=[]; successes=0; certificate=[]
    for even in range(0,m,2):
        for odd in range(1,m,2):
            changed=baseline.copy()
            changed[even]=variants[even][1]; changed[odd]=variants[odd][0]
            plain=b"".join(changed)
            arc=archive(plain);raw=payload(arc)
            assert zlib.crc32(plain)==crc
            if len(raw)!=len(ref_raw):
                key="different-length"
            else:
                diff=b^int.from_bytes(raw,"little")
                weight=diff.bit_count();key=str(weight)
                if weight==2:
                    # Disjoint coordinate pairs give distinct plaintexts by construction.
                    assert len(reference)==len(arc)
                    assert (ref_whole^int.from_bytes(arc,"little")).bit_count()==2
                    assert zlib.decompress(raw,-15)==plain
                    successes+=1
                    low=(diff&-diff).bit_length()-1
                    if m==254:
                        certificate.append((even,odd,low,diff.bit_length()-1))
                    if len(examples)<2:
                        assert inflate(raw,len(plain))==plain
                        examples.append(dict(records=[even,odd],bits=[low,diff.bit_length()-1]))
            counts[key]=counts.get(key,0)+1
    if m==254:
        assert successes>0 and inflate(ref_raw,len(original))==original
        with ZipFile(BytesIO(reference)) as z:assert z.testzip() is None
        (Path(__file__).parent/"witnesses"/"default-swaps.zip").write_bytes(reference)
        (Path(__file__).parent/"swap-certificate.csv").write_text(
            "even_record,odd_record,bit1,bit2\n"+"".join(
            ",".join(map(str,row))+"\n" for row in certificate))
    return dict(records=m,seed=seed,plaintext_bytes=len(original),payload_bytes=len(ref_raw),
                zip_bytes=len(reference),first_block_type=(ref_raw[0]>>1)&3,
                final_first=bool(ref_raw[0]&1),crc=f"{crc:08x}",pairs_tested=(m//2)**2,
                counts=counts,exactly_two_lower_bound=successes,examples=examples)


if __name__=="__main__":
    # Palette permutations selected by exploratory trials. Every swap is scored.
    print(json.dumps(dict(zlib=zlib.ZLIB_RUNTIME_VERSION,
                          results=[run(m,s) for m,s in [(8,0),(16,4),(32,2),(64,2),(128,1),(254,0)]]),indent=2))
