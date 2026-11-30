"""Verify the distributed list solely from the ZIP, bit masks and named writer."""
import csv
import ctypes as C
from ctypes.util import find_library
import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import zlib
from standard_witness import archive


def main():
    home=Path(__file__).parent
    received=(home/"witnesses/default-swaps.zip").read_bytes()
    with ZipFile(BytesIO(received)) as z:
        entry=z.getinfo("x")
        assert z.testzip() is None and entry.header_offset==0 and received[26:30]==b"\x01\x00\x00\x00"
    n=entry.file_size; length=entry.compress_size
    base=received[31:31+length]
    lib=C.CDLL(find_library("deflate"))
    lib.libdeflate_alloc_decompressor.restype=C.c_void_p
    ctx=lib.libdeflate_alloc_decompressor()
    if not ctx: raise MemoryError()
    decode=lib.libdeflate_deflate_decompress_ex
    decode.argtypes=[C.c_void_p,C.c_char_p,C.c_size_t,C.c_void_p,C.c_size_t,
                     C.POINTER(C.c_size_t),C.POINTER(C.c_size_t)]
    lib.libdeflate_free_decompressor.argtypes=[C.c_void_p]
    out=C.create_string_buffer(n+1);used=C.c_size_t();size=C.c_size_t()
    digests=set()
    try:
        with (home/"swap-certificate.csv").open() as f:
            for row in csv.DictReader(f):
                i,j=int(row["bit1"]),int(row["bit2"])
                assert 0<=i<j<8*length
                candidate=bytearray(base)
                for k in (i,j):candidate[k//8]^=1<<(k%8)
                raw=bytes(candidate)
                assert decode(ctx,raw,length,out,n+1,C.byref(used),C.byref(size))==0
                assert used.value==length and size.value==n
                plain=out.raw[:n]
                assert zlib.crc32(plain)==entry.CRC
                assert archive(plain)==received[:31]+raw+received[31+length:]
                digest=hashlib.sha256(plain).digest()
                assert digest not in digests
                digests.add(digest)
    finally:
        lib.libdeflate_free_decompressor(ctx)
    print(json.dumps(dict(zip_bytes=len(received),output_bytes=n,crc=f"{entry.CRC:08x}",
                          verified_distinct=len(digests),all_full_archives_reencoded=True),indent=2))


if __name__=="__main__":main()
