"""Verify the 74-byte ambiguous DEFLATE payload and both ZIP originals."""
import zlib,struct
from io import BytesIO
from zipfile import ZipFile,BadZipFile
n=105
def diff(pos):
 b=bytearray(n)
 for p in pos:b[p]=1
 return zlib.crc32(b)^zlib.crc32(bytes(n))
basis={}
for j in range(32):
 x=diff([9+3*j]); mask=1<<j
 while x and x.bit_length() in basis:
  a,b=basis[x.bit_length()]; x^=a; mask^=b
 if x:basis[x.bit_length()]=(x,mask)
x=diff([0,3]); mask=0
while x:
 a,b=basis[x.bit_length()]; x^=a; mask^=b
def stream(seed):
 bits=[]
 def put(x,k,rev=False):
  bits.extend((x>>i)&1 for i in (range(k-1,-1,-1) if rev else range(k)))
 put(1,1);put(1,2)
 for i in range(9):put(48+int(seed==i),8,True)
 for j in range(32):
  put(1,7,True)
  d=9+3*j-(0 if mask>>j&1 else 6)
  for code in range(30):
   ext=max(0,code//2-1);base=1+(code if code<4 else ((2+(code%2))<<ext))
   if base<=d<base+(1<<ext):
    put(code,5,True);put(d-base,ext);break
  else:raise AssertionError(d)
 put(0,7,True);bits.extend([0]*(-len(bits)%8))
 return bytes(sum(bits[i+k]<<k for k in range(8)) for i in range(0,len(bits),8))
s0=stream(-1);a=stream(0);b=stream(3);d=bytes([s0[0]^4])+s0[1:]
u,v=map(lambda s:zlib.decompress(s,-15),(a,b))
def hd(x,y):return sum((i^j).bit_count() for i,j in zip(x,y))
assert len(u)==len(v)==105 and u!=v and zlib.crc32(u)==zlib.crc32(v) and hd(a,d)==hd(b,d)==2
try:zlib.decompress(d,-15)
except zlib.error:pass
else:raise AssertionError
print(len(d),len(u),hex(zlib.crc32(u)),hex(mask),len(basis),hd(a,d),hd(b,d))
print(d.hex())
def zip_member(payload):
 name=b'x'
 checksum=zlib.crc32(u)
 fields=(0,8,0,33,checksum,len(payload),len(u),len(name),0)
 start=struct.pack('<I5H3I2H',0x04034b50,20,*fields)+name+payload
 central=struct.pack('<I6H3I5H2I',0x02014b50,20,20,*fields,0,0,0,0,0)+name
 return start+central+struct.pack('<I4H2IH',0x06054b50,0,0,1,1,len(central),len(start),0)
for candidate,expected in [(a,u),(b,v)]:
 with ZipFile(BytesIO(zip_member(candidate))) as archive:
  assert archive.read('x')==expected
 assert hd(zip_member(candidate),zip_member(d))==2
with ZipFile(BytesIO(zip_member(d))) as archive:
 try:archive.read('x')
 except (zlib.error,BadZipFile):pass
 else:raise AssertionError('Damaged ZIP decoded')
print('ZIP wrappers verified:',len(zip_member(d)),'bytes each')
