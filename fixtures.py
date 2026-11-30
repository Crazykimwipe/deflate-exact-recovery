"""Archive construction for controlled tests. Never imported by the recovery tool."""
import random
import struct
import zlib


def deflate(data, level=6, strategy=zlib.Z_DEFAULT_STRATEGY):
    obj = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strategy)
    return obj.compress(data) + obj.flush()


def multi(data):
    obj = zlib.compressobj(6, zlib.DEFLATED, -15)
    middle = len(data) // 2
    return obj.compress(data[:middle]) + obj.flush(zlib.Z_SYNC_FLUSH) + obj.compress(data[middle:]) + obj.flush()


def flip(raw, positions):
    result = bytearray(raw)
    for i in positions:
        result[i//8] ^= 1 << (i%8)
    return bytes(result)


def container(raw, length, crc, name=b"member"):
    fields = (0, 8, 0, 33, crc, len(raw), length, len(name), 0)
    local = struct.pack("<I5H3I2H", 0x04034b50, 20, *fields) + name + raw
    central = struct.pack("<I6H3I5H2I", 0x02014b50, 20, 20, *fields, 0, 0, 0, 0, 0) + name
    return local + central + struct.pack("<I4H2IH", 0x06054b50, 0, 0, 1, 1, len(central), len(local), 0)


def archive(original, raw, positions):
    return container(flip(raw, positions), len(original), zlib.crc32(original))


# Immutable received payload from ../ambiguity/verify_small_pair.py.
AMBIGUOUS = bytes.fromhex("6760606060606060600022201bc8008a00b94011a0205016280594052a00aa042a06aa072a06ea026a01ea026a049a0034046802d010a06940038166028d059a0c3416683ed00aa02d00")


def sensor():
    generator = random.Random(941)
    return "".join(f"{i:04d},sensor-{i%7},{generator.randint(180,350)}\n" for i in range(180)).encode()


def unusual_distances(count=32):
    """A final dynamic block encoding A and EOB, with 31/32 declared distances."""
    bits = []
    def little(value, width):
        bits.extend((value >> j) & 1 for j in range(width))
    for value,width in ((5,3),(0,5),(count-1,5),(14,4)):
        little(value,width)
    for symbol in (16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1):
        little({18:1,0:2,1:2}.get(symbol,0),3)
    # Code-length alphabet: 18 is 0, 0 is 10 and 1 is 11 (canonical MSB order).
    for n in (65,1,138,52,1,1,count-1):
        if n==1: bits.extend((1,1))
        else:
            bits.append(0)
            little(n-11,7)
    bits.extend((0,1))  # literal A, end of block
    out = bytearray((len(bits)+7)//8)
    for i,b in enumerate(bits):
        out[i//8] |= b << (i%8)
    return bytes(out)


if __name__=="__main__":
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description="Write the compact repair and regression examples.")
    parser.add_argument("directory",type=Path)
    directory=parser.parse_args().directory
    directory.mkdir(parents=True,exist_ok=True)
    for name,mask in (("ambiguity-a.zip",[2,10]),("ambiguity-b.zip",[2,34])):
        (directory/name).write_bytes(container(flip(AMBIGUOUS,mask),105,0xcfec2b9b,b"x"))
    raw=bytes.fromhex("4b4c4a56484c4a51487402d110b6a393339c4d2b7100")
    (directory/"copy-interaction.zip").write_bytes(container(flip(raw,[70,166]),120,0x2d8a2a55))
    plain=b"0123456789"
    (directory/"three-flips.zip").write_bytes(archive(plain,deflate(plain,0),[40,51,62]))
