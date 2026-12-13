import struct
def decompress(d):
    d=bytes(d)
    top,extra=struct.unpack_from('<II',d,len(d)-8)
    clen=top&0xffffff; hlen=top>>24
    out=bytearray(d)+bytearray(extra)
    src=len(d)-hlen; dst=len(out); start=len(d)-clen
    while src>start:
        flags=out[src-1]; src-=1
        for b in range(8):
            if src<=start: break
            if flags&0x80:
                hi=out[src-1]; lo=out[src-2]; src-=2
                n=(hi>>4)+3; disp=(((hi&0xf)<<8)|lo)+3
                for _ in range(n):
                    out[dst-1]=out[dst-1+disp-0]; dst-=1
            else:
                out[dst-1]=out[src-1]; src-=1; dst-=1
            flags=(flags<<1)&0xff
    return bytes(out)
