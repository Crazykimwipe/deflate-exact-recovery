"""Reference raw decoder for the HDIST=30/31 header values rejected by stock zlib.

Used only when zlib reports too many symbols. Reads canonical codes bit by bit,
independently of the native engine's lookup tables and fast search.
"""


class Invalid(Exception):
    pass


class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, n):
        if self.pos+n > len(self.data)*8:
            raise Invalid
        result = 0
        for j in range(n):
            result |= ((self.data[self.pos//8] >> (self.pos%8)) & 1) << j
            self.pos += 1
        return result


def tree(lengths, singleton=True, empty=False):
    codes = {}
    longest = max(lengths)
    if not longest and not empty:
        raise Invalid
    code = 0
    for n in range(1, longest+1):
        code <<= 1
        for symbol, width in enumerate(lengths):
            if width == n:
                codes[n,code] = symbol
                code += 1
        if code > 1 << n:
            raise Invalid
    if longest and code != 1 << longest and not (singleton and longest==1):
        raise Invalid
    return codes


def symbol(reader, codes):
    prefix = 0
    for n in range(1,16):
        prefix = 2*prefix + reader.take(1)
        if (n,prefix) in codes:
            return codes[n,prefix]
    raise Invalid


def dynamic(reader):
    nl, nd, nc = reader.take(5)+257, reader.take(5)+1, reader.take(4)+4
    if nl > 286:
        raise Invalid
    order = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]
    widths = [0]*19
    for index in order[:nc]:
        widths[index] = reader.take(3)
    header = tree(widths, singleton=False)
    lengths = []
    while len(lengths) < nl+nd:
        k = symbol(reader,header)
        if k < 16:
            lengths.append(k)
        elif k == 16 and lengths:
            lengths.extend([lengths[-1]] * (3+reader.take(2)))
        elif k in (17,18):
            lengths.extend([0] * ((3+reader.take(3)) if k==17 else (11+reader.take(7))))
        else:
            raise Invalid
    if len(lengths)!=nl+nd or not lengths[256]:
        raise Invalid
    return tree(lengths[:nl]), tree(lengths[nl:], empty=True)


DISTANCE_BASES = (1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577)
LENGTH_BASES = (3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258)


def inflate(data, size):
    r = Reader(data)
    out = bytearray()
    try:
        while True:
            final, kind = r.take(1), r.take(2)
            if kind == 0:
                r.pos = (r.pos+7)//8*8
                n, inv = r.take(16), r.take(16)
                if inv != 65535-n or n>size-len(out) or r.pos+8*n>8*len(data):
                    raise Invalid
                out.extend(data[r.pos//8:r.pos//8+n])
                r.pos += 8*n
            elif kind in (1,2):
                if kind == 1:
                    lit, dist = tree([8]*144+[9]*112+[7]*24+[8]*8), tree([5]*32)
                else:
                    lit, dist = dynamic(r)
                while True:
                    k = symbol(r,lit)
                    if k==256:
                        break
                    if k<256 and len(out)<size:
                        out.append(k)
                    elif 257<=k<=285:
                        i=k-257
                        n=LENGTH_BASES[i]+r.take(0 if i==28 else max(0,i//4-1))
                        j=symbol(r,dist)
                        if j>=30:
                            raise Invalid
                        d=DISTANCE_BASES[j]+r.take(max(0,j//2-1))
                        if d>len(out) or n>size-len(out):
                            raise Invalid
                        for _ in range(n):
                            out.append(out[-d])
                    else:
                        raise Invalid
            else:
                raise Invalid
            if final:
                return bytes(out) if len(out)==size and (r.pos+7)//8==len(data) else None
    except Invalid:
        return None
