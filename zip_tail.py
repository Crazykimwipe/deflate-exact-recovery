"""Read the unused final-byte bits of an intact raw DEFLATE stream via stock zlib."""
import ctypes as C
from ctypes.util import find_library


class Stream(C.Structure):
    _fields_ = [("next_in", C.c_void_p), ("avail_in", C.c_uint), ("total_in", C.c_ulong),
                ("next_out", C.c_void_p), ("avail_out", C.c_uint), ("total_out", C.c_ulong),
                ("msg", C.c_char_p), ("state", C.c_void_p), ("zalloc", C.c_void_p),
                ("zfree", C.c_void_p), ("opaque", C.c_void_p), ("data_type", C.c_int),
                ("adler", C.c_ulong), ("reserved", C.c_ulong)]


class TailReader:
    def __init__(self, library=None):
        name = library or find_library("z") or "zlib1.dll"
        self.lib = C.CDLL(name)
        self.lib.zlibVersion.restype = C.c_char_p
        self.version = self.lib.zlibVersion()
        self.lib.inflateInit2_.argtypes = [C.POINTER(Stream), C.c_int, C.c_char_p, C.c_int]
        self.lib.inflate.argtypes = [C.POINTER(Stream), C.c_int]
        self.lib.inflateEnd.argtypes = [C.POINTER(Stream)]

    def count(self, raw):
        if not 0 < len(raw) < 1 << 32:
            raise ValueError("Z_BLOCK reader requires a positive input below 4 GiB")
        stream = Stream()
        if self.lib.inflateInit2_(C.byref(stream), -15, self.version, C.sizeof(stream)):
            raise RuntimeError("zlib raw-inflate initialization failed")
        source = C.create_string_buffer(raw)
        output = C.create_string_buffer(65536)
        stream.next_in = C.addressof(source)
        stream.avail_in = len(raw)
        try:
            while True:
                stream.next_out, stream.avail_out = C.addressof(output), len(output)
                rc = self.lib.inflate(C.byref(stream), 5)  # Z_BLOCK
                if rc != 0:
                    raise ValueError(f"missing final end-of-block, zlib status {rc}")
                if (stream.data_type & 192) == 192:
                    unused = stream.data_type & 63
                    if stream.avail_in or unused > 7:
                        raise ValueError("extra bytes or invalid end-of-block count")
                    return unused
        finally:
            self.lib.inflateEnd(C.byref(stream))
