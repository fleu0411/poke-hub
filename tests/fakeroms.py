"""Synthetic test ROMs (no Nintendo data): an NDS file with a banner icon and Gen-3-shaped GBA files."""
import struct
from pokehub import gba as G


def nds(path, code=b"CPUE"):
    data = bytearray(0x1000); data[0x0C:0x10] = code; struct.pack_into("<I", data, 0x68, 0x400)
    b = 0x400
    for t in range(16):
        for i in range(32): data[b + 0x20 + t * 32 + i] = ((t % 15) + 1) | (((t + 3) % 15 + 1) << 4) if (i // 4 + t) % 3 else 0
    for i in range(16): struct.pack_into("<H", data, b + 0x220 + i * 2, (i * 2) | ((31 - i * 2) << 5) | ((i * 7 % 31) << 10))
    open(path, "wb").write(data); return path


def gba_rom(code="BPRE", title="POKEMON FIRE", wild_tables=40):
    rom = bytearray(0x200000)
    rom[0xA0:0xAC] = title.encode().ljust(12, b"\0"); rom[0xAC:0xB0] = code.encode(); rom[0xB2] = 0x96
    G.fix_header_checksum(rom)
    st = 0x10000
    for s in range(1, G.MAX_SPECIES + 1):
        if s in G.UNUSED: continue
        b = st + s * G.STAT_SIZE; base = 30 + s % 70
        rom[b:b + 10] = bytes([base, base + 1, base + 2, base + 3, base + 4, base + 5, s % 17, (s + 1) % 17, 45, 64])
        rom[b + 22] = 1 + s % 70
    rom[st + 28:st + 38] = G.BULBASAUR; rom[st + 56:st + 64] = G.IVYSAUR
    ev = 0x30000
    for s in range(1, G.MAX_SPECIES + 1):
        struct.pack_into("<HHH", rom, ev + s * 40, 4, 10 + s % 40, (s % 400) + 1)
    struct.pack_into("<HHH", rom, ev + 1 * 40, 4, 16, 2); struct.pack_into("<HHH", rom, ev + 2 * 40, 4, 32, 3)
    for s in (64, 67, 75, 93): struct.pack_into("<HHH", rom, ev + s * 40, 5, 0, s + 1)
    hdr, data = 0x40000, 0x50000
    for i in range(wild_tables):
        slots = data + i * 0x100; info = data + 0x8000 + i * 8
        for k in range(12): struct.pack_into("<BBH", rom, slots + 4 * k, 3, 5, 10 + (i + k) % 20)
        struct.pack_into("<BxxxI", rom, info, 20, 0x08000000 + slots)
        struct.pack_into("<BBHIIII", rom, hdr + i * 20, 0, i, 0, 0x08000000 + info, 0, 0, 0)
    rom[hdr + wild_tables * 20] = 0xFF
    return rom, st, ev, data
