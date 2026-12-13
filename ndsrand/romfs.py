"""Minimal in-place NDS ROM editor: header, FAT, FNT lookup, overlays, arm9.
Files are rewritten in place when they fit; otherwise moved to free space at the end of the ROM."""
import struct
import ndspy.fnt, ndspy.narc, ndspy.codeCompression as cc
from . import blz

def crc16(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc

class Rom:
    def __init__(self, data):
        self.d = bytearray(data)
        h = self.d
        self.title = bytes(h[0:12]).rstrip(b'\0').decode('ascii', 'replace')
        self.code = bytes(h[0x0C:0x10]).decode('ascii', 'replace')
        self.version = h[0x1E]
        self.fnt_off, self.fnt_size, self.fat_off, self.fat_size = struct.unpack_from('<IIII', h, 0x40)
        self.ovt_off, self.ovt_size = struct.unpack_from('<II', h, 0x50)
        self.names = ndspy.fnt.load(bytes(h[self.fnt_off:self.fnt_off + self.fnt_size]))
        self.nfiles = self.fat_size // 8
        self.log = []

    # ---- FAT ----
    def fat(self, i): return struct.unpack_from('<II', self.d, self.fat_off + 8 * i)
    def set_fat(self, i, s, e): struct.pack_into('<II', self.d, self.fat_off + 8 * i, s, e)
    def fid(self, path):
        i = self.names.idOf(path)
        if i is None: raise KeyError(path)
        return i
    def has(self, path): return self.names.idOf(path) is not None
    def file(self, i):
        s, e = self.fat(i); return bytes(self.d[s:e])
    def get(self, path): return self.file(self.fid(path))
    def narc(self, path): return ndspy.narc.NARC(self.get(path))

    def _used_regions(self, skip=None):
        regs = []
        for k in range(self.nfiles):
            if k == skip: continue
            s, e = self.fat(k)
            if e > s: regs.append((s, e))
        h = self.d
        a9o, _, _, a9s = struct.unpack_from('<IIII', h, 0x20); regs.append((a9o, a9o + a9s + 12))
        a7o, _, _, a7s = struct.unpack_from('<IIII', h, 0x30); regs.append((a7o, a7o + a7s))
        for off, sz in ((self.fnt_off, self.fnt_size), (self.fat_off, self.fat_size), (self.ovt_off, self.ovt_size),
                        struct.unpack_from('<II', h, 0x58)):
            if sz: regs.append((off, off + sz))
        icon = struct.unpack_from('<I', h, 0x68)[0]
        if icon: regs.append((icon, icon + 0x2400))
        regs.append((0, 0x4000))
        return regs

    def put(self, i, data):
        """Replace file i with data (in place if it fits, else relocate to the end of the used ROM area)."""
        data = bytes(data)
        s, e = self.fat(i)
        nxt = min([a for a, b in self._used_regions(skip=i) if a >= s] + [len(self.d)])
        if s + len(data) <= nxt:
            self.d[s:s + len(data)] = data
            if e > s + len(data): self.d[s + len(data):e] = b'\xff' * (e - s - len(data))
            self.set_fat(i, s, s + len(data))
            return
        end = max(b for a, b in self._used_regions(skip=i))
        ns = (end + 0x1FF) & ~0x1FF
        need = ns + len(data)
        if need > len(self.d):
            self.d += b'\xff' * (((need + 0xFFFFF) & ~0xFFFFF) - len(self.d))
        self.d[s:e] = b'\xff' * (e - s)
        self.d[ns:need] = data
        self.set_fat(i, ns, need)
        self.log.append('relocated file %d (%d bytes) to 0x%X' % (i, len(data), ns))
        self._fix_header_size()

    def put_path(self, path, data): self.put(self.fid(path), data)

    def put_narc(self, path, files):
        """Write NARC member files; if every member keeps its size, patch the original NARC bytes in place
        (keeps the archive byte-identical apart from the changed members)."""
        orig = bytearray(self.get(path)); n = ndspy.narc.NARC(bytes(orig))
        if len(n.files) == len(files) and all(len(a) == len(b) for a, b in zip(n.files, files)):
            hdr = struct.unpack_from('<H', orig, 0x0C)[0]
            btaf = hdr; cnt = struct.unpack_from('<H', orig, btaf + 8)[0]
            btnf = btaf + struct.unpack_from('<I', orig, btaf + 4)[0]
            gmif = btnf + struct.unpack_from('<I', orig, btnf + 4)[0]
            base = gmif + 8
            for i in range(cnt):
                st, en = struct.unpack_from('<II', orig, btaf + 12 + 8 * i)
                if bytes(orig[base + st:base + en]) != bytes(files[i]): orig[base + st:base + en] = files[i]
            self.put_path(path, orig)
        else:
            n.files = [bytes(f) for f in files]; self.put_path(path, n.save())

    def _fix_header_size(self):
        end = max(b for a, b in self._used_regions())
        if end > struct.unpack_from('<I', self.d, 0x80)[0]:
            struct.pack_into('<I', self.d, 0x80, end)
        cap = 0
        while (0x20000 << cap) < len(self.d): cap += 1
        self.d[0x14] = max(self.d[0x14], cap)
        self.fix_crc()

    def fix_crc(self):
        struct.pack_into('<H', self.d, 0x15E, crc16(self.d[:0x15E]))

    # ---- overlays (arm9) ----
    def overlays(self):
        out = []
        for o in range(self.ovt_off, self.ovt_off + self.ovt_size, 32):
            out.append(list(struct.unpack_from('<8I', self.d, o)) + [o])
        return out
    def overlay_data(self, ent):
        raw = self.file(ent[6])
        if ent[7] & 0x01000000:
            return bytearray(blz.decompress(raw))
        return bytearray(raw)
    def put_overlay(self, ent, data):
        data = bytes(data)
        if ent[7] & 0x01000000:
            new = cc.compress(data, isArm9=False)
            assert blz.decompress(new) == data, 'BLZ round-trip failed'
        else:
            new = data
        self.put(ent[6], new)
        e = list(ent[:8])
        if e[7] & 0x01000000: e[7] = (e[7] & 0xFF000000) | len(new)
        struct.pack_into('<8I', self.d, ent[8], *e)

    # ---- arm9 ----
    def arm9(self):
        """Return (decompressed arm9, info dict)."""
        a9o, entry, ram, size = struct.unpack_from('<IIII', self.d, 0x20)
        raw = bytes(self.d[a9o:a9o + size])
        k = raw.find(b'\x21\x06\xC0\xDE\xDE\xC0\x06\x21', 0, 0x8000)
        cso = k - 0x1C if k >= 0 and k % 4 == 0 else None
        compressed = cso is not None and struct.unpack_from('<I', raw, cso + 0x14)[0] != 0
        data = bytearray(blz.decompress(raw) if compressed else raw)
        return data, dict(off=a9o, ram=ram, size=size, cso=cso, compressed=compressed)
    def put_arm9(self, data, info):
        data = bytearray(data)
        a9o, size = info['off'], info['size']
        post = bytes(self.d[a9o + size:a9o + size + 12])
        if info['compressed']:
            new = bytearray(cc.compress(bytes(data), True))
            struct.pack_into('<I', new, info['cso'] + 0x14, info['ram'] + len(new))
            chk = bytearray(blz.decompress(bytes(new))); struct.pack_into('<I', chk, info['cso'] + 0x14, 0)
            ref = bytearray(data); struct.pack_into('<I', ref, info['cso'] + 0x14, 0)
            assert chk == ref, 'arm9 BLZ round-trip failed'
        else:
            new = data
        hasfoot = post[:4] == b'\x21\x06\xc0\xde'
        total = len(new) + (12 if hasfoot else 0)
        regs = [a for a, b in self._used_regions() if a > a9o]
        nxt = min(regs + [len(self.d)])
        if a9o + total > nxt:
            raise RuntimeError('patched arm9 does not fit (%d > %d)' % (total, nxt - a9o))
        old_end = a9o + size + (12 if hasfoot else 0)
        self.d[a9o:old_end] = b'\xff' * (old_end - a9o)
        self.d[a9o:a9o + len(new)] = new
        if hasfoot: self.d[a9o + len(new):a9o + len(new) + 12] = post
        struct.pack_into('<I', self.d, 0x2C, len(new))
        self.fix_crc()
