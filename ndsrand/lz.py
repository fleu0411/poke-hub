import struct
def lz11(d):
    """Decompress LZ10/LZ11 data (Nintendo)."""
    t = d[0]; out = bytearray(); size = d[1] | d[2] << 8 | d[3] << 16; i = 4
    if size == 0: size = struct.unpack_from('<I', d, 4)[0]; i = 8
    while len(out) < size:
        flags = d[i]; i += 1
        for b in range(8):
            if len(out) >= size: break
            if flags & (0x80 >> b):
                if t == 0x10:
                    ln = (d[i] >> 4) + 3; disp = ((d[i] & 0xF) << 8 | d[i + 1]) + 1; i += 2
                else:
                    k = d[i] >> 4
                    if k == 0: ln = ((d[i] & 0xF) << 4 | d[i + 1] >> 4) + 0x11; disp = ((d[i + 1] & 0xF) << 8 | d[i + 2]) + 1; i += 3
                    elif k == 1: ln = ((d[i] & 0xF) << 12 | d[i + 1] << 4 | d[i + 2] >> 4) + 0x111; disp = ((d[i + 2] & 0xF) << 8 | d[i + 3]) + 1; i += 4
                    else: ln = k + 1; disp = ((d[i] & 0xF) << 8 | d[i + 1]) + 1; i += 2
                for _ in range(ln): out.append(out[-disp])
            else:
                out.append(d[i]); i += 1
    return bytes(out)
