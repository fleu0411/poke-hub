"""Gen 4 message archives (one NARC member = one message bank).

Layout (see pret pokeheartgold tools/msgenc): u16 count, u16 seed, then count x {u32 offset, u32 length} entries
XOR-ed with k_i = (765 * i * seed) & 0xFFFF (repeated in both halves, i = 1..count), then the strings: u16 codes,
each XOR-ed with a running key that starts at (i * 596947) & 0xFFFF and grows by 18749 per code.
A string starting with 0xF100 is a packed 9-bit trainer-name string.
Strings are handled as lists of u16 codes (0xFFFF terminator stripped)."""
import struct
from .gen4chars import CHARS

TO_CODE = {}
for _code, _c in CHARS.items():
    TO_CODE.setdefault(_c, _code)
NEWLINE, TERM, CMD = 0xE000, 0xFFFF, 0xFFFE

def _entry_key(seed, i):
    k = (765 * i * seed) & 0xFFFF
    return k | k << 16

def _crypt(codes, i):
    k = (i * 596947) & 0xFFFF; out = []
    for c in codes:
        out.append(c ^ k); k = (k + 18749) & 0xFFFF
    return out

def _unpack9(codes):
    """0xF100-prefixed trainer-name strings: 9-bit codes packed into 15-bit units."""
    out = []; acc = nbits = 0
    for w in codes[1:]:
        acc |= (w & 0x7FFF) << nbits; nbits += 15
        while nbits >= 9:
            c = acc & 0x1FF; acc >>= 9; nbits -= 9
            if c == 0x1FF: return out
            out.append(c)
    return out

def parse(data):
    """-> (list of code lists, seed)"""
    count, seed = struct.unpack_from('<HH', data, 0); out = []
    for i in range(1, count + 1):
        off, n = struct.unpack_from('<II', data, 4 + 8 * (i - 1)); k = _entry_key(seed, i)
        off ^= k; n ^= k
        codes = _crypt(struct.unpack_from('<%dH' % n, data, off), i)
        if codes and codes[0] == 0xF100: codes = _unpack9(codes)
        elif TERM in codes: codes = codes[:codes.index(TERM)]
        out.append(codes)
    return out, seed

def build(strings, seed):
    count = len(strings); table = bytearray(); body = bytearray(); pos = 4 + 8 * count
    for i, s in enumerate(strings, 1):
        codes = list(s) + [TERM]; k = _entry_key(seed, i)
        table += struct.pack('<II', (pos + len(body)) ^ k, len(codes) ^ k)
        body += struct.pack('<%dH' % len(codes), *_crypt(codes, i))
    return struct.pack('<HH', count, seed) + bytes(table) + bytes(body)

def to_text(codes):
    out = []; i = 0
    while i < len(codes):
        c = codes[i]
        if c == CMD and i + 2 < len(codes):
            n = codes[i + 2]
            out.append('{%04X:%s}' % (codes[i + 1], ','.join('%X' % x for x in codes[i + 3:i + 3 + n]))); i += 3 + n; continue
        out.append('\n' if c == NEWLINE else CHARS.get(c, '[%04X]' % c)); i += 1
    return ''.join(out)

def encode(text):
    out = []
    for c in text:
        if c == '\n': out.append(NEWLINE)
        elif c == "'": out.append(TO_CODE['’'])
        elif c in TO_CODE: out.append(TO_CODE[c])
        else: raise ValueError('no Gen 4 character code for %r' % c)
    return out

def replace(codes, old, new):
    out = []; i = 0
    while i < len(codes):
        if codes[i:i + len(old)] == old: out += new; i += len(old)
        else: out.append(codes[i]); i += 1
    return out
