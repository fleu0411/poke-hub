"""Tiny Thumb (ARMv5) encoder for the few instructions the hooks need."""
import struct
def movs(rd, imm): assert 0 <= imm < 256; return struct.pack('<H', 0x2000 | rd << 8 | imm)
def adds_i8(rd, imm): assert 0 <= imm < 256; return struct.pack('<H', 0x3000 | rd << 8 | imm)
def lsls(rd, rm, sh): assert 0 <= sh < 32; return struct.pack('<H', 0x0000 | sh << 6 | rm << 3 | rd)
def cmp_r(rn, rm): return struct.pack('<H', 0x4280 | rm << 3 | rn)
def ble(addr, target):
    off = (target - (addr + 4)) // 2; assert -128 <= off < 128
    return struct.pack('<H', 0xDD00 | (off & 0xFF))
def bl(addr, target):
    off = (target - (addr + 4)) >> 1
    assert -(1 << 21) <= off < (1 << 21)
    return struct.pack('<HH', 0xF000 | ((off >> 11) & 0x7FF), 0xF800 | (off & 0x7FF))
def bl_target(addr, b):
    hi, lo = struct.unpack('<HH', b)
    if hi & 0xF800 != 0xF000 or lo & 0xE800 != 0xE800: return None
    off = ((hi & 0x7FF) << 11) | (lo & 0x7FF)
    if off & (1 << 21): off -= 1 << 22
    t = addr + 4 + (off << 1)
    return t if lo & 0xF800 == 0xF800 else t & ~3   # blx (0xE800) targets ARM code, word aligned
def strh_i(rt, rn, imm): return struct.pack('<H', 0x8000 | (imm // 2) << 6 | rn << 3 | rt)
def strb_i(rt, rn, imm): return struct.pack('<H', 0x7000 | imm << 6 | rn << 3 | rt)
def pop_r3_r7_pc(): return bytes.fromhex('f8bd')
def load_const(rd, v):
    """movs/lsls/adds sequence for 0 <= v < 65536 (shortest, smallest shift first)."""
    if v < 256: return movs(rd, v)
    for s in range(1, 16):
        a = v >> s; b = v - (a << s)
        if a < 256 and b < 256:
            return movs(rd, a) + lsls(rd, rd, s) + (adds_i8(rd, b) if b else b'')
    raise ValueError(v)
def adds_r(rd, rn, rm): return struct.pack('<H', 0x1800 | rm << 6 | rn << 3 | rd)
def cmp_i8(rn, imm): return struct.pack('<H', 0x2800 | rn << 8 | imm)
def beq(addr, target):
    off = (target - (addr + 4)) // 2; assert -128 <= off < 128
    return struct.pack('<H', 0xD000 | (off & 0xFF))
