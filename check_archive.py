"""Integration checks for archive layouts, output policy and LZ-copy interaction."""
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import warnings
import zipfile
import zlib

from certify import Entry, classify, read_entry, replay
from fixtures import AMBIGUOUS, container, deflate, flip

HERE=Path(__file__).resolve().parent


class NonSeekable(io.BytesIO):
    def seek(self, *args):
        raise io.UnsupportedOperation


def cli(path, *args):
    return subprocess.run([sys.executable,str(HERE/"certify.py"),str(path),*map(str,args)],
                          capture_output=True,text=True)


def main():
    raw=bytes.fromhex("4b4c4a56484c4a51487402d110b6a393339c4d2b7100")
    plain=b"abc abd aBc abc abd ABC "*5
    received=flip(raw,[70,166])
    four=[zlib.decompress(flip(received,bits),-15) for bits in ([],[70],[166],[70,166])]
    assert all(len(v)==120 for v in four) and four[-1]==plain
    c0,c1,c2,c12=map(zlib.crc32,four)
    assert c0^c1^c2^c12==0xca85eb3f
    entry=Entry(received,len(plain),c12)
    for engine in ("oracle","fast","brute"):
        result,outputs=classify(entry,engine)
        assert result["status"]=="unique" and outputs==[plain]
        if engine=="fast": assert result["counters"]["nonzero_cross_hits"]>=1
    # Multiple bit masks on end padding yield the same empty plaintext.
    empty=Entry(deflate(b""),0,0)
    assert replay(empty,[])==replay(empty,[15])==replay(empty,[14,15])==b""
    assert classify(empty)[0]["status"]=="unique"
    old=b"0123456789"
    packed=deflate(old,0)
    three=Entry(flip(packed,[40,51,62]),len(old),zlib.crc32(old))
    assert zlib.decompress(flip(three.data,[40,51,62]),-15)==old
    for engine in ("oracle","fast","brute"):
        assert classify(three,engine)[0]["status"]=="none"
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        path=root/"input.zip"
        output=root/"extracted.bin"
        buf=NonSeekable()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as archive:
            with archive.open("first","w",force_zip64=True) as f: f.write(plain)
            archive.writestr("second",b"B")
        path.write_bytes(buf.getvalue())
        assert read_entry(path,"first",1024).data==deflate(plain)
        assert struct.unpack_from("<H",buf.getvalue(),6)[0]&8
        assert cli(path).returncode!=0
        run=cli(path,"first","--extract",output)
        assert run.returncode==0 and json.loads(run.stdout)["status"]=="unique"
        assert output.read_bytes()==plain
        output.write_bytes(b"preserve")
        assert cli(path,"first","--extract",output).returncode!=0 and output.read_bytes()==b"preserve"
        # Overlapping packed bounds are malformed metadata, not a proof of no candidate.
        damaged=bytearray(buf.getvalue())
        central=damaged.index(b"PK\x01\x02")
        struct.pack_into("<I",damaged,central+20,len(damaged))
        path.write_bytes(damaged)
        assert "overlap" in cli(path,"first").stderr
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("same",b"A"); archive.writestr("same",b"B")
        assert cli(path,"same").returncode!=0
        path.write_bytes(container(AMBIGUOUS,105,0xcfec2b9b,b"x"))
        fresh=root/"fresh"
        for args,status in [((),"ambiguous"),(("--seconds","0"),"incomplete")]:
            run=cli(path,*args,"--extract",fresh)
            assert json.loads(run.stdout)["status"]==status and not fresh.exists()
        assert cli(path,"--replay","2","34","--extract",fresh).returncode==0
        assert fresh.read_bytes()==replay(read_entry(path,"x",1024),[2,34])
        path.write_bytes(container(b"\x07",19,0))
        assert json.loads(cli(path,"--extract",root/"no").stdout)["status"]=="none"
        assert not (root/"no").exists()
        plain=b"0"*(1024*1024+1)
        path.write_bytes(container(deflate(plain),len(plain),zlib.crc32(plain)))
        r=json.loads(cli(path,"--limit-mib","1").stdout)
        assert r["status"]=="incomplete" and r["reason"]=="size-limit"
    print("Passed CLI, data descriptor, forced local ZIP64, multiple entries, padding, budgets, planted three-flip rejection and nonzero CRC interaction.")
    print("Interaction witness: bits 70 and 166; four-way CRC XOR = ca85eb3f")


if __name__=="__main__":
    main()
