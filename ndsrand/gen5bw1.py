"""Black / White (BW1) handler - STATIC RE ONLY, UNTESTED (no BW1 ROM available yet).

Source of truth: Project-Holon/aletheia (100% matched BW1 decomp). The wild-species roll is
FIELD_ENCOUNT_RollSlotMon (ov021 0x021A9B00 in Black US): same shape as B2W2's
FieldEncounter_SetupFromData except the level roll goes through FIELD_ENCOUNT_RandPercent() and the
random-form branch calls GFL_USE_GetRandomBelow(n) (= seed_hi * n >> 32, the same as B2's GFL_RandomLC).
Because the exact register allocation is not known without the ROM, the routine is located and decoded
structurally (prologue, MI_CpuFill8(mon,0,0x14), strb level -> [mon,#4], GetPersonalParam(sp,0,0x20),
cmp form,#0x1F, final pop {...,pc}) and the hook overwrites everything after the level store.
Data files located by our own scans of the US Black/White ROMs.
"""
import struct
from . import thumb, gen5text, species as SP
from .gen5 import (Gen5B2W2, TYPES, PERSONAL_FLEE_RATE, WILD_MARK, find_sig, SIG_GETPARAM, STARTER_TRIPLE,
                   find_text_file, is_species_names)

def _h(d, i): return struct.unpack_from('<H', d, i)[0]
def _is_bl(d, i): return i + 4 <= len(d) and (_h(d, i) & 0xF800) == 0xF000 and (_h(d, i + 2) & 0xE800) == 0xE800

def scan_rollslot(d, base):
    """Find the wild slot-roll routine structurally. Returns dict or None."""
    i = d.find(b'\x14\x22')
    while i >= 0:
        r = _decode(d, base, i) if i % 2 == 0 else None
        if r: return r
        i = d.find(b'\x14\x22', i + 1)
    return None

def _decode(d, base, i):
    # prologue push {..., lr} within 0x10 bytes before "movs r2,#0x14"
    fn = None
    for k in range(i - 2, max(i - 0x12, -1), -2):
        if (_h(d, k) & 0xFF00) == 0xB500: fn = k; break
    if fn is None: return None
    # MI_CpuFill8 call right after
    if not any(_is_bl(d, k) for k in range(i + 2, i + 0x14, 2)): return None
    # form count: GetPersonalParam(sp, 0, 0x20) -> the bl followed (within 0x10) by "cmp form,#0x1F",
    # with "movs r2,#0x20" somewhere between the fill call and it (the compiler may hoist it)
    gp = cmp = None
    for j in range(i + 8, min(i + 0x70, len(d) - 6), 2):
        if not _is_bl(d, j): continue
        c = next((k for k in range(j + 4, min(j + 0x14, len(d) - 2), 2) if (_h(d, k) & 0xF8FF) == 0x281F), None)
        if c is not None and any(_h(d, k) == 0x2220 for k in range(i, j, 2)):
            gp, cmp = (None, j), c; break
    if not gp: return None
    # strb rX,[rP,#4] (level) before the form-count call; species strh rY,[rP,#0] after it
    lv = None
    for k in range(i + 4, gp[1], 2):
        if _is_bl(d, k - 2): continue
        w = _h(d, k)
        if (w & 0xFFC0) == 0x7100: lv = (k, (w >> 3) & 7)
    if not lv: return None
    rP = lv[1]
    if not any((_h(d, k) & 0xFFC0) == 0x8000 and ((_h(d, k) >> 3) & 7) == rP for k in range(lv[0] + 2, gp[1] + 8, 2)):
        return None
    # function end: last pop {...,pc} before the next push {...,lr} (or 0x50 bytes)
    end = None
    for k in range(cmp + 2, min(cmp + 0x50, len(d) - 2), 2):
        w = _h(d, k)
        if (w & 0xFF00) == 0xB500: break
        if _is_bl(d, k - 2): continue
        if (w & 0xFF00) == 0xBD00: end = k
    if end is None: return None
    push = _h(d, fn) & 0xFF
    if not push & (1 << rP): return None
    # RNG: "movs r0,#100 ; bl X" (B2 style) else first bl after the cmp #0x1F (form roll, BW1 style)
    rng = None
    for k in range(i, lv[0], 2):
        if _h(d, k) == 0x2064 and _is_bl(d, k + 2): rng = k + 2; break
    if rng is None:
        for k in range(cmp + 2, end, 2):
            if _is_bl(d, k): rng = k; break
    if rng is None: return None
    tgt = lambda k: thumb.bl_target(base + k, bytes(d[k:k + 4]))
    return dict(fn=fn, hook=lv[0] + 2, end=end + 2, rP=rP, push=push, pop=bytes(d[end:end + 2]),
                getparam=tgt(gp[1]), rng=tgt(rng), rng_blx=(_h(d, rng + 2) & 0xF800) == 0xE800)

class Gen5BW1(Gen5B2W2):
    family = 'Black / White'
    untested = True
    unsupported = {'mart_candy_stones', 'start_money', 'battle_options'}
    NAMES_FILE = 70; SCRIPT_NARC = 'a/0/5/7'; STARTER_GFX = 'a/2/0/5'
    CAPTION_FILE = 430; TRDATA = 'a/0/9/2'; TRPOKE = 'a/0/9/3'; CLASS_NAMES_HINT = 191
    def __init__(self, rom, log):
        self.rom = rom; self.log = log
        self.already_patched = False; found = None; patched = None
        for e in rom.overlays():
            if e[2] < 0x1000: continue
            try: d = rom.overlay_data(e)
            except Exception: continue
            r = scan_rollslot(d, e[1])
            if r: found = (e, d, r); break
            if patched is None and self._looks_patched(d): patched = e
        if not found:
            if patched is not None:
                self.already_patched = True; self.ov_ent = patched; self.randlc = 0; self.fn_addr = 0
                self._load_species(); return
            raise RuntimeError('BW1 wild slot routine not found')
        self.ov_ent, self.ov_data, r = found
        self.fn_off = r['fn']; self.fn_addr = self.ov_ent[1] + r['fn']
        self.hook_off = r['hook']; self.hook_len = r['end'] - r['hook']
        self.rP = r['rP']; self.pop = r['pop']; self.push = r['push']
        self.randlc = r['rng']; self.rng_blx = r['rng_blx']; self.getparam = r['getparam']
        saved = [x for x in (4, 5, 6, 7) if self.push & (1 << x) and x != self.rP]
        self.SAVED_REG = saved[0] if saved else None
        self._load_species()

    def _load_species(self):
        nf = find_text_file(self.rom, 'a/0/0/2', self.NAMES_FILE, is_species_names)
        if nf is None: raise RuntimeError('species name text not found')
        names = gen5text.parse(self.rom.narc('a/0/0/2').files[nf])
        self.personal = self.rom.narc('a/0/1/6').files
        self.sp = SP.build(names, self.personal, TYPES, 649)
        self.is_boundless = False

    @staticmethod
    def _looks_patched(d):
        # our hook = "... strb level,[rP,#4]" followed directly by a load-constant + bl GFL random
        i = d.find(b'\x14\x22')
        while i >= 0:
            for k in range(i + 4, min(i + 0x40, len(d) - 10), 2):
                if (_h(d, k) & 0xFFC0) == 0x7100 and (_h(d, k + 2) & 0xF800) == 0x2000:
                    for j in range(k + 4, k + 10, 2):
                        if _is_bl(d, j) and (_h(d, j + 4) & 0xF8FF) == 0x3001: return True
            i = d.find(b'\x14\x22', i + 1)
        return False

    def describe(self):
        if self.already_patched: return 'Black/White wild routine already patched (already randomized)'
        return ('[UNTESTED] Black/White slot roll in overlay %d at 0x%08X, hook 0x%08X (%d bytes), RNG 0x%08X; %d valid species'
                % (self.ov_ent[0], self.fn_addr, self.ov_ent[1] + self.hook_off, self.hook_len, self.randlc, len(self.sp.ids)))

    def _rng_call(self, addr):
        b = bytearray(thumb.bl(addr, self.randlc))
        if self.rng_blx:   # ARM target: BLX form (target word aligned, bit 1 from H)
            off = (self.randlc - ((addr + 4) & ~3)) >> 1
            b = bytearray(struct.pack('<HH', 0xF000 | ((off >> 11) & 0x7FF), 0xE800 | (off & 0x7FE)))
        return bytes(b)

    def _tail(self, from_saved):
        if from_saved and self.SAVED_REG is None: raise RuntimeError('no free register for the wild filter')
        rs = self.SAVED_REG if from_saved else 0
        return thumb.strh_i(rs, self.rP, 0) + thumb.movs(1, 0) + thumb.strb_i(1, self.rP, 5) + self.pop

    # ---------- starters ----------
    # Script references found by our own scan of the BW1 scripts: "SetVar(0x80xx, species)" (opcode 0x0028) and the
    # species argument of opcode 0x0057 (u8, u16 species, ...), in every script file that mentions all three starters.
    @staticmethod
    def _bw1_starter_refs(f):
        out = []
        for k, sp in enumerate((495, 498, 501)):
            b = struct.pack('<H', sp); i = f.find(b, 3)
            while i >= 0:
                if (f[i - 4:i - 2] == b'\x28\x00' and f[i - 1] == 0x80) or (f[i - 3:i - 1] == b'\x57\x00'):
                    out.append((i, k))
                i = f.find(b, i + 1)
        return out

    def patch_starters(self, starters):
        sc = self.rom.narc(self.SCRIPT_NARC); files = [bytearray(f) for f in sc.files]; n = 0; nf = 0
        for f in files:
            refs = self._bw1_starter_refs(f)
            if {k for _, k in refs} != {0, 1, 2}: continue
            for i, k in refs: struct.pack_into('<H', f, i, starters[k]); n += 1
            nf += 1
        if n == 0: raise RuntimeError('starter script references not found')
        sc.files = [bytes(f) for f in files]; self.rom.put_path(self.SCRIPT_NARC, sc.save())
        self.log('Starters [untested]: %d script references replaced in %d scripts' % (n, nf))
        notes = self._starter_screen(starters)
        for x in notes: self.log('Note: ' + x)
        return notes

    def _starter_screen(self, starters):
        notes = []
        done = False
        for e in self.rom.overlays():
            if e[2] < 0x400 or e[2] > 0x40000: continue
            try: d = self.rom.overlay_data(e)
            except Exception: continue
            k = bytes(d).find(STARTER_TRIPLE)
            if k >= 0 and bytes(d).find(STARTER_TRIPLE, k + 1) < 0:
                struct.pack_into('<3H', d, k, *starters); self.rom.put_overlay(e, d); done = True; break
        if not done: notes.append('starter cry table not found')
        try:
            from .lz import lz11
            pg = self.rom.narc('a/0/0/4'); sg = self.rom.narc(self.STARTER_GFX)
            for k, sp in enumerate(starters):
                gi = sp * 20
                front = lz11(bytes(pg.files[gi]))
                sg.files[12 + k] = front; sg.files[2 * k] = bytes(pg.files[gi + 18])
            self.rom.put_path(self.STARTER_GFX, sg.save())
        except Exception as ex: notes.append('starter sprites not updated (%s)' % ex)
        try: self._patch_captions(starters)
        except Exception as ex: notes.append('starter captions not updated (%s)' % ex)
        return notes

    # ---------- shops ----------
    # Our own scan: the shop script-command overlay (it carries the "scrcmd_shop.c" assert string) holds a table of
    # >= 20 consecutive pointers to u16 item lists; each list runs up to the next address anything in the overlay
    # points at. Every value must be an item id, or nothing is changed.
    def _shop_lists(self):
        for e in self.rom.overlays():
            try: d = self.rom.overlay_data(e)
            except Exception: continue
            if b'scrcmd_shop.c' not in bytes(d): continue
            base, end = e[1], e[1] + len(d)
            words = [struct.unpack_from('<I', d, k)[0] for k in range(0, len(d) - 3, 4)]
            targets = sorted({w - base for w in words if base <= w < end and w % 2 == 0})
            import bisect
            def as_list(w):
                if not (base <= w < end and w % 2 == 0): return None
                o = w - base; t = bisect.bisect_right(targets, o)
                if t >= len(targets): return None
                n = (targets[t] - o) // 2
                if not 0 < n <= 40: return None
                return (o, n) if all(0 < x <= 638 for x in struct.unpack_from('<%dH' % n, d, o)) else None
            ok = [as_list(w) for w in words]; runs = []; k = 0
            while k < len(ok):
                if ok[k]:
                    j = k
                    while j < len(ok) and ok[j]: j += 1
                    if j - k >= 20: runs.append(ok[k:j])
                    k = j
                else: k += 1
            if len(runs) == 1: return e, d, sorted(set(runs[0]))
        raise RuntimeError('shop item lists not found')

    def randomize_shops(self, rng, opts):
        from .gen5 import B2_BANNED_ITEMS, B2_JUNK_ITEMS, B2_TM_ITEMS, MASTER_BALL, POKE_BALL, POTION
        e, d, lists = self._shop_lists()
        pool = [i for i in range(1, 627) if i not in B2_BANNED_ITEMS and i not in B2_JUNK_ITEMS]
        if not opts.shop_allow_tms: pool = [i for i in pool if i not in B2_TM_ITEMS]
        if not opts.shop_allow_master_ball: pool = [i for i in pool if i != MASTER_BALL]
        ch = kept = 0
        for o, n in lists:
            cur = list(struct.unpack_from('<%dH' % n, d, o))
            if opts.shop_keep_essentials and (POKE_BALL in cur or POTION in cur): kept += 1; continue
            if opts.shop_keep_tm_shops and all(i in B2_TM_ITEMS for i in cur): kept += 1; continue
            struct.pack_into('<%dH' % n, d, o, *rng.sample(pool, n)); ch += 1
        self.rom.put_overlay(e, d)
        self.log('Shops [untested]: %d randomized, %d kept, pool %d items' % (ch, kept, len(pool)))

    def patch_text(self):
        raise RuntimeError('fastest text is not available for Black/White yet')
