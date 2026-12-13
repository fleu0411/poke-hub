"""Black 2 / White 2 (and hacks built on them): true-random wild hook, trainers, starters, fastest text."""
import struct, random
from . import thumb, gen5text, species as SP
from .lz import lz11

TYPES = ['Normal', 'Fighting', 'Flying', 'Poison', 'Ground', 'Rock', 'Bug', 'Ghost', 'Steel', 'Fire', 'Water',
         'Grass', 'Electric', 'Psychic', 'Ice', 'Dragon', 'Dark', 'Fairy']

# FieldEncounter_SetupFromData prologue up to the hook point (pokebw2: ov36 0x021A12DC in B2 US, 0x021A131C in W2 US).
# '..' = wildcard byte (BL/BLX displacement).
SIG_SETUP = ('f8b5051c0c1ce978a8781422002781a0004061420 1c0021........002e00da3e1c6420........711c........'
             'a8782022002640182071')
SIG_SETUP = ('f8b5 051c 0c1c e978 a878 1422 0027 081a 0004 0614 201c 0021 ........ 002e 00da 3e1c 6420 ........ '
             '711c ........ a878 2022 0026 4018 2071').replace(' ', '')
HOOK_OFF = 0x38           # hook starts at the "ldrh r0,[r5]" after strb level
HOOK_LEN = 0x30           # to the end of the function (pop {r3-r7,pc})
ORIG_AT_HOOK = bytes.fromhex('288800214005400d2080')   # ldrh/movs/lsl/lsr/strh species  (then BL PersonalGetParam)
GETPARAM_OFF = 0x42      # bl PML_PersonalGetParamSingle(species, 0, PERSONAL_FORM_COUNT)
SIG_GETPARAM = '10b5141c........211c........10bd'
PERSONAL_FLEE_RATE = 0x1D  # unused by B2W2 code (verified by scan); we use it as the 'excluded from wild' marker
WILD_MARK = 0xFF
RANDLC_OFF = 0x24         # "bl GFL_RandomLC" (movs r0,#100 just before)

# Text printer task (arm9). Per frame it: returns early while the wait counter [r5+0x1E] is non-zero, else loads the
# characters-per-frame count into r4 ([r5+0x1D] or [r5+0x1B]) and prints that many glyphs, re-arming the wait counter
# from [r5+0x1C] / [r5+0x1A] after each one. Our fastest text: r4 = 255 glyphs per frame and a wait of 0 frames.
SIG_TEXT_FULL = 'a87f 0028 00d0 .... 0807 c00f 01d0 6c7f 00e0 ec7e'.replace(' ', '')
SIG_TEXT_DELAY = '0007 c00f 01d0 287f 00e0 a87e a877'.replace(' ', '')   # select delay, strb r0,[r5,#0x1E]
TEXT_EDITS = [(0x0E, '6c7f', 'ff24'), (0x12, 'ec7e', 'ff24')]           # ldrb r4,[r5,#0x1D/0x1B] -> movs r4,#255
TEXT_DELAY_EDITS = [(0x06, '287f', '0020'), (0x0A, 'a87e', '0020')]     # ldrb r0,[r5,#0x1C/0x1A] -> movs r0,#0

def find_sig(data, sig_hex, start=0):
    pat = bytes.fromhex(sig_hex.replace('..', '00'))
    mask = [h != '..' for h in (sig_hex[i:i + 2] for i in range(0, len(sig_hex), 2))]
    first = pat[:4]
    i = data.find(first, start)
    while i >= 0:
        if all(not m or data[i + k] == pat[k] for k, m in enumerate(mask)): return i
        i = data.find(first, i + 1)
    return -1

def find_text_file(rom, narc, hint, test):
    """Index of the message file in narc whose strings pass test (tries the usual index first, then scans)."""
    files = rom.narc(narc).files
    def ok(i):
        try: return test(gen5text.parse(files[i]))
        except Exception: return False
    if hint is not None and hint < len(files) and ok(hint): return hint
    for i in range(len(files)):
        if ok(i): return i
    return None

def is_species_names(s): return len(s) > 493 and s[1].upper() == 'BULBASAUR' and s[25].upper() == 'PIKACHU'
def is_starter_captions(s):
    return all(any(x.find('The %s-type Pok' % t) >= 0 for x in s) for t in ('Grass', 'Fire', 'Water'))
STARTER_TRIPLE = struct.pack('<3H', 495, 498, 501)
TM01_04 = struct.pack('<4H', 468, 337, 473, 347)    # Hone Claws, Dragon Claw, Psyshock, Calm Mind

def find_encounter_overlay(rom):
    """Return (overlay entry, overlay data, offset of function) or None."""
    for e in rom.overlays():
        if e[2] < 0x1000: continue
        try: d = rom.overlay_data(e)
        except Exception: continue
        i = find_sig(d, SIG_SETUP)
        if i >= 0: return e, d, i
    return None

class Gen5B2W2:
    unsupported = {'battle_options', 'start_money'}
    family = 'Black 2 / White 2'
    NAMES_FILE = 90; SCRIPT_NARC = 'a/0/5/6'; STARTER_GFX = 'a/2/0/2'
    CAPTION_FILE = 169; TRDATA = 'a/0/9/1'; TRPOKE = 'a/0/9/2'
    def __init__(self, rom, log):
        self.rom = rom; self.log = log
        enc = find_encounter_overlay(rom)
        if not enc: raise RuntimeError('encounter routine signature not found')
        self.ov_ent, self.ov_data, self.fn_off = enc
        self.fn_addr = self.ov_ent[1] + self.fn_off
        self.hook_off = self.fn_off + HOOK_OFF; self.hook_len = HOOK_LEN
        self.randlc = thumb.bl_target(self.fn_addr + RANDLC_OFF, bytes(self.ov_data[self.fn_off + RANDLC_OFF:self.fn_off + RANDLC_OFF + 4]))
        h = self.ov_data[self.fn_off + HOOK_OFF:self.fn_off + HOOK_OFF + 10]
        self.already_patched = bytes(h) != ORIG_AT_HOOK
        self.getparam = None
        if not self.already_patched:
            o = self.fn_off + GETPARAM_OFF
            self.getparam = thumb.bl_target(self.fn_addr + GETPARAM_OFF, bytes(self.ov_data[o:o + 4]))
        else:
            a9, info = rom.arm9(); k = find_sig(a9, SIG_GETPARAM)
            if k >= 0: self.getparam = info['ram'] + k
        nf = find_text_file(rom, 'a/0/0/2', self.NAMES_FILE, is_species_names)
        if nf is None: raise RuntimeError('species name text not found')
        names = gen5text.parse(rom.narc('a/0/0/2').files[nf])
        self.personal = rom.narc('a/0/1/6').files
        self.sp = SP.build(names, self.personal, TYPES, 649)
        self.is_boundless = rom.code == 'IMWE'

    def describe(self):
        return ('encounter routine in overlay %d at 0x%08X, GFL_RandomLC at 0x%08X%s; %d valid species'
                % (self.ov_ent[0], self.fn_addr, self.randlc, ' (already randomized before)' if self.already_patched else '',
                   len(self.sp.ids)))

    # ---------------- pools ----------------
    def pool(self, allow_legendary=True, max_gen=9):
        return [i for i in self.sp.ids if self.sp.gen(i) <= max_gen and (allow_legendary or not self.sp.legendary(i))]

    # ---------------- wild ----------------
    def hook_bytes(self, ids, reject_marked=False):
        """Thumb code for the in-place hook: species = uniform pick over ids (contiguous runs mapped by adds);
        with reject_marked, re-roll while PersonalGetParam(species, 0, FLEE_RATE) == WILD_MARK (true rejection
        sampling, so the result stays uniform over the remaining species)."""
        rs = SP.runs(ids); total = len(ids)
        hook = self.ov_ent[1] + self.hook_off
        def assemble(done_addr, end_addr):
            c = bytearray(thumb.load_const(0, total))
            c += self._rng_call(hook + len(c))
            c += thumb.adds_i8(0, 1)
            def add(v):
                nonlocal c
                if v < 256: c += thumb.adds_i8(0, v)
                else: c += thumb.load_const(1, v) + thumb.adds_r(0, 0, 1)
            if rs[0][0] != 1: add(rs[0][0] - 1)
            for k in range(len(rs) - 1):
                c += thumb.load_const(1, rs[k][1]) + thumb.cmp_r(0, 1)
                c += thumb.ble(hook + len(c), done_addr or hook + len(c) + 4)
                add(rs[k + 1][0] - rs[k][1] - 1)
            done = hook + len(c)
            if reject_marked:
                c += thumb.lsls(self.SAVED_REG, 0, 0) + thumb.movs(1, 0) + thumb.movs(2, PERSONAL_FLEE_RATE)
                c += thumb.bl(hook + len(c), self.getparam)
                c += thumb.cmp_i8(0, WILD_MARK) + thumb.beq(hook + len(c) + 2, hook)
                c += self._tail(True)
            else:
                c += self._tail(False)
            return c, done
        c, done = assemble(None, None); c, _ = assemble(done, None)
        if len(c) > self.hook_len:
            raise ValueError('the chosen wild species filters leave too many gaps (%d ranges) to fit the in-place hook' % len(rs))
        return bytes(c)

    def _tail(self, from_saved):
        # B2W2: r4 = encounter mon, r5 = free callee-saved reg, r6 == 0 (set earlier in the function)
        return thumb.strh_i(5 if from_saved else 0, 4, 0) + thumb.strb_i(6, 4, 5) + thumb.pop_r3_r7_pc()
    SAVED_REG = 5
    def _rng_call(self, addr):
        return thumb.bl(addr, self.randlc)

    def flee_rate_used(self):
        """True if any code calls PersonalGetParam with PERSONAL_FLEE_RATE (then the wild filter marker is unsafe)."""
        targets = {self.getparam}
        blobs = []
        a9, info = self.rom.arm9(); blobs.append((info['ram'], a9))
        for e in self.rom.overlays():
            try: blobs.append((e[1], self.rom.overlay_data(e)))
            except Exception: pass
        for base, d in blobs:
            i = d.find(b'\x1d\x22')            # movs r2,#0x1d
            while i >= 0:
                for k in range(i + 2, min(i + 14, len(d) - 3), 2):
                    if thumb.bl_target(base + k, bytes(d[k:k + 4])) in targets: return True
                i = d.find(b'\x1d\x22', i + 1)
        return False

    def patch_wild(self, ids, exclude=()):
        """ids: the pool (contiguous filters like generation). exclude: species to reject at roll time."""
        exclude = set(exclude) & set(ids)
        if exclude:
            if self.getparam is None: raise RuntimeError('PersonalGetParam not found; cannot filter wild species')
            if self.flee_rate_used(): raise RuntimeError('this ROM uses the flee-rate field; wild filter unavailable')
            pn = self.rom.narc('a/0/1/6'); files = list(pn.files)
            for i in range(len(files)):
                if len(files[i]) > 0x1B and files[i][0x1B] == WILD_MARK and i not in exclude:
                    f = bytearray(files[i]); f[0x1B] = 0; files[i] = bytes(f)
            for i in exclude:
                f = bytearray(files[i]); f[0x1B] = WILD_MARK; files[i] = bytes(f)
            self.rom.put_narc('a/0/1/6', files); self.personal = files
        code = self.hook_bytes(ids, bool(exclude))
        d = self.ov_data; o = self.hook_off
        d[o:o + len(code)] = code
        self.rom.put_overlay(self.ov_ent, d)
        self.log('Wild hook (always on): %d bytes at 0x%08X -> uniform random species from %d%s'
                 % (len(code), self.ov_ent[1] + self.hook_off, len(ids) - len(exclude),
                    ' (%d excluded by re-roll)' % len(exclude) if exclude else ''))
        return code

    # ---------------- fastest text ----------------
    def patch_text(self):
        d, info = self.rom.arm9()
        i = find_sig(bytes(d), SIG_TEXT_FULL)
        if i < 0: raise RuntimeError('text routine signature not found')
        j = find_sig(bytes(d[i:i + 0x140]), SIG_TEXT_DELAY)
        if j < 0: raise RuntimeError('text delay code not found')
        edits = [(i + o, a, b) for o, a, b in TEXT_EDITS] + [(i + j + o, a, b) for o, a, b in TEXT_DELAY_EDITS]
        for off, old, new in edits:
            cur = bytes(d[off:off + 2]).hex()
            if cur not in (old, new): raise RuntimeError('unexpected bytes in text routine')
        for off, old, new in edits: d[off:off + 2] = bytes.fromhex(new)
        self.rom.put_arm9(d, info)
        self.log('Fastest text: text printer at 0x%08X prints a whole box per frame, no per-letter delay' % (info['ram'] + i))

    # ---------------- starters ----------------
    STARTER_LINES = {495: 0, 496: 0, 497: 0, 498: 1, 499: 1, 500: 1, 501: 2, 502: 2, 503: 2}
    def find_starter_script(self):
        sc = self.rom.narc(self.SCRIPT_NARC)
        best = None
        for idx, s in enumerate(sc.files):
            refs = self._starter_refs(s)
            if len(refs) >= 3 and {struct.unpack_from('<H', s, i)[0] for i in refs} == {495, 498, 501}:
                if best is None or len(refs) > best[1]: best = (idx, len(refs))
        return sc, best
    @staticmethod
    def _starter_refs(s):
        out = []
        for orig in (495, 498, 501):
            b = struct.pack('<H', orig); i = s.find(b, 3)
            while i >= 0:
                if bytes(s[i - 2:i]) == bytes.fromhex('2580') or s[i - 3] == 0x57: out.append(i)
                i = s.find(b, i + 1)
        return out

    GIFT_IV_ORIG = struct.pack('<10H', 0x2100, 0x43C9, 0x9100, 0x2100, 0x9001, 0x9102, 0x8828, 0x1C22, 0x2300, 0x9003)
    GIFT_IV_NEW = struct.pack('<10H', 0x2300, 0x43D9, 0x0889, 0x9100, 0x9001, 0x9302, 0x8828, 0x1C22, 0x9003, 0x46C0)
    def patch_perfect_ivs(self):
        """Script gift Pokemon (the starter included): the gift builder passes IVs = -1 (random) to the create routine;
        pass 0x3FFFFFFF (six IVs of 31, packed 5 bits each) instead. Same 20 bytes in B2W2 (ov12) and BW (ov10)."""
        hits = []
        for e in self.rom.overlays():
            if not (e[1] < 0x02180000 and e[1] + e[2] > 0x02140000): continue
            d = self.rom.overlay_data(e); k = bytes(d).find(self.GIFT_IV_ORIG)
            while k >= 0: hits.append((e, d, k)); k = bytes(d).find(self.GIFT_IV_ORIG, k + 1)
        if len(hits) != 1: raise RuntimeError('gift Pokemon routine not found (%d matches)' % len(hits))
        e, d, k = hits[0]; d[k:k + 20] = self.GIFT_IV_NEW; self.rom.put_overlay(e, d)
        self.log('Perfect IVs: starter and other script gifts get 31 IVs (overlay %d, 0x%08X)' % (e[0], e[1] + k))

    def patch_starters(self, starters):
        sc, best = self.find_starter_script()
        if not best: raise RuntimeError('starter script not found')
        idx = best[0]; s = bytearray(sc.files[idx])
        for i in self._starter_refs(s):
            struct.pack_into('<H', s, i, starters[(495, 498, 501).index(struct.unpack_from('<H', s, i)[0])])
        sc.files[idx] = bytes(s); self.rom.put_path(self.SCRIPT_NARC, sc.save())
        self.log('Starters: script %d, %d references replaced' % (idx, best[1]))
        notes = []
        # starter screen: species table (name + cry) in the starter-select overlay
        done = False
        for e in self.rom.overlays():
            if e[2] < 0x400 or e[2] > 0x40000: continue
            try: d = self.rom.overlay_data(e)
            except Exception: continue
            k = bytes(d).find(STARTER_TRIPLE)
            if k >= 0 and bytes(d).find(STARTER_TRIPLE, k + 1) < 0:
                struct.pack_into('<3H', d, k, *starters); self.rom.put_overlay(e, d); done = True
                self.log('Starter screen names/cries: overlay %d' % e[0]); break
        if not done: notes.append('starter-screen names/cries table not found (names may show the originals)')
        # sprites + palettes
        try:
            pg = self.rom.narc('a/0/0/4'); sg = self.rom.narc(self.STARTER_GFX)
            new_first = min([i for i in self.sp.ids if i >= 650], default=None)
            def gfx(sp):
                if sp < 650: return sp * 20
                if new_first is not None and len(pg.files) > 15065: return 15065 + 20 * (sp - new_first)
                return None
            for k, sp in enumerate(starters):
                gi = gfx(sp)
                if gi is None or gi + 18 >= len(pg.files): notes.append('no sprite for %s' % self.sp.name[sp]); continue
                front = lz11(bytes(pg.files[gi]))
                if len(front) != len(sg.files[12 + k]): notes.append('sprite size mismatch for %s' % self.sp.name[sp]); continue
                sg.files[12 + k] = front; sg.files[2 * k] = bytes(pg.files[gi + 18])
            self.rom.put_path(self.STARTER_GFX, sg.save())
        except Exception as ex:
            notes.append('starter sprites not updated (%s)' % ex)
        # type captions
        try: self._patch_captions(starters)
        except Exception as ex: notes.append('type captions not updated (%s)' % ex)
        for n in notes: self.log('Note: ' + n)
        return notes

    def _patch_captions(self, starters):
        cf = find_text_file(self.rom, 'a/0/0/3', self.CAPTION_FILE, is_starter_captions)
        if cf is None: raise RuntimeError('starter caption text not found')
        st = self.rom.narc('a/0/0/3'); t = bytes(st.files[cf])
        nsec, nent, secsize, unk, secoff = struct.unpack_from('<HHIII', t, 0); assert nsec == 1
        ents = []
        for i in range(nent):
            off, cnt, u = struct.unpack_from('<IHH', t, secoff + 4 + 8 * i)
            ents.append([list(struct.unpack_from('<%dH' % cnt, t, secoff + off)), u])
        def dec(e):
            key = e[-1] ^ 0xFFFF; out = [0] * len(e)
            for j in range(len(e) - 1, -1, -1): out[j] = e[j] ^ key; key = ((key >> 3) | (key << 13)) & 0xFFFF
            return out
        def key0(e):
            key = e[-1] ^ 0xFFFF
            for j in range(len(e) - 1, 0, -1): key = ((key >> 3) | (key << 13)) & 0xFFFF
            return key
        def enc(d, k):
            out = []
            for c in d: out.append(c ^ k); k = ((k << 3) | (k >> 13)) & 0xFFFF
            return out
        n = 0
        for line in range(nent):
            e = ents[line][0]
            if not e: continue
            d0 = dec(e); s = ''.join(chr(c) for c in d0)
            for k, old in enumerate(('Grass', 'Fire', 'Water')):
                tag = 'The %s-type' % old
                if tag in s:
                    i0 = s.index(tag) + 4; new = TYPES[self.personal[starters[k]][6]]
                    d1 = d0[:i0] + [ord(c) for c in new] + d0[i0 + len(old):]
                    on, nn = self.sp.name.get((495, 498, 501)[k]), self.sp.name.get(starters[k])
                    s1 = ''.join(chr(c) for c in d1)
                    if on and nn and on in s1[i0:]:            # BW1 captions also carry the name
                        j = s1.index(on, i0); d1 = d1[:j] + [ord(c) for c in nn] + d1[j + len(on):]
                    ents[line][0] = enc(d1, key0(e)); n += 1
                    break
        if n == 0: raise RuntimeError('captions not found')
        body = bytearray(); table = bytearray(); base = 4 + 8 * nent
        for words, u in ents:
            table += struct.pack('<IHH', base + len(body), len(words), u); body += struct.pack('<%dH' % len(words), *words)
        sec = struct.pack('<I', 4 + len(table) + len(body)) + table + body
        st.files[cf] = struct.pack('<HHIII', 1, nent, len(sec), unk, secoff) + bytes(t[16:secoff]) + sec
        self.rom.put_path('a/0/0/3', st.save())

    # ---------------- trainers ----------------
    CLASS_NAMES_HINT = 383
    def randomize_trainers(self, rng, opts, starters):
        from . import trainers as TR, gen5text
        names = TR.find_class_names(self.rom, 'a/0/0/2', self.CLASS_NAMES_HINT, gen5text.parse)
        personal = self.rom.narc('a/0/1/6').files
        return TR.randomize_trainers(self, rng, opts, starters, TR.Fmt(5, 8, False), names, personal)

    # ---------------- Pokemon data tweaks ----------------
    EVO_NARC = 'a/0/1/9'
    def evolution_targets(self):
        t = set()
        for f in self.rom.narc(self.EVO_NARC).files:
            for k in range(0, len(f) - 5, 6):
                m, prm, tgt = struct.unpack_from('<3H', f, k)
                if m: t.add(tgt)
        return t

    def trade_evos_to_level(self, level=37):
        en = self.rom.narc(self.EVO_NARC); files = [bytearray(f) for f in en.files]; n = 0
        for f in files:
            for k in range(0, len(f) - 5, 6):
                m, prm, tgt = struct.unpack_from('<3H', f, k)
                if m in (5, 7): struct.pack_into('<3H', f, k, 4, level, tgt); n += 1      # trade -> level up
                elif m == 6: struct.pack_into('<3H', f, k, 19, prm, tgt); n += 1           # trade holding item -> level up holding it (day)
        self.rom.put_narc(self.EVO_NARC, [bytes(f) for f in files])
        self.log('Evolutions: %d trade evolutions changed (trade -> Lv %d, trade with item -> level up holding item, daytime)' % (n, level))

    def full_tm_compat(self):
        pn = self.rom.narc('a/0/1/6'); files = list(pn.files); n = 0
        for i in range(1, len(files)):
            f = bytearray(files[i])
            if len(f) < 0x38 or sum(f[:6]) == 0: continue
            for b in range(101): f[0x28 + b // 8] |= 1 << (b % 8)       # TM01-95 + HM01-06
            files[i] = bytes(f); n += 1
        self.rom.put_narc('a/0/1/6', files); self.personal = files
        self.log('TM/HM: every Pokemon can learn every TM and HM (%d entries)' % n)

    BANNED_ABILITIES = {25}      # Wonder Guard
    def randomize_abilities(self, rng, max_ability=164):
        pn = self.rom.narc('a/0/1/6'); files = list(pn.files)
        pool = [a for a in range(1, max_ability + 1) if a not in self.BANNED_ABILITIES]
        n = 0
        for i in self.sp.ids:
            f = bytearray(files[i]); a1, a2, ah = f[0x18], f[0x19], f[0x1A]
            if a1 == 0: continue
            na = rng.sample(pool, 3)
            f[0x18] = na[0]
            f[0x19] = na[0] if a2 in (0, a1) else na[1]
            f[0x1A] = 0 if ah == 0 else (na[0] if ah == a1 else na[2])
            files[i] = bytes(f); n += 1
        self.rom.put_narc('a/0/1/6', files); self.personal = files
        self.log('Abilities: randomized for %d species (from the %d Black 2/White 2 abilities, Wonder Guard banned)' % (n, len(pool)))

# ---------------- shops (B2W2: a/2/8/2, one file per shop, u16 item ids; hacks may end a list with 0xFFFF) ----------------
def _rng(a, n): return set(range(a, a + n))
B2_MAX_ITEM = 638
B2_BANNED_ITEMS = (_rng(428, 76) | _rng(505, 32) | _rng(621, 18) | {574, 578, 579, 616, 617} | _rng(113, 3) | _rng(120, 14)
                   | _rng(592, 24) | {0})
B2_TM_ITEMS = _rng(328, 100) | _rng(618, 3)
B2_JUNK_ITEMS = ({111, 112, 225, 236, 155, 274, 575} | _rng(95, 4) | _rng(135, 2) | _rng(137, 12) | _rng(159, 25)
                 | _rng(256, 4) | _rng(260, 5))
POKE_BALL, POTION, MASTER_BALL = 4, 17, 1

def _shop_items(f):
    n = len(f) // 2; items = list(struct.unpack('<%dH' % n, f))
    k = items.index(0xFFFF) if 0xFFFF in items else n
    return items, k

def randomize_shops(self, rng, opts):
    sn = self.rom.narc('a/2/8/2'); files = list(sn.files)
    pool = [i for i in range(1, B2_MAX_ITEM + 1) if i not in B2_BANNED_ITEMS and i not in B2_JUNK_ITEMS]
    if not opts.shop_allow_tms: pool = [i for i in pool if i not in B2_TM_ITEMS]
    if not opts.shop_allow_master_ball: pool = [i for i in pool if i != MASTER_BALL]
    changed = kept = 0
    for idx, f in enumerate(files):
        items, k = _shop_items(f)
        cur = items[:k]
        if not cur: continue
        if opts.shop_keep_essentials and (POKE_BALL in cur or POTION in cur): kept += 1; continue
        if opts.shop_keep_tm_shops and all(i in B2_TM_ITEMS for i in cur): kept += 1; continue
        if any(i > B2_MAX_ITEM for i in cur): kept += 1; continue      # ROM-hack-only items (e.g. Mega Stones): leave the hack's shop alone
        new = rng.sample(pool, min(len(cur), len(pool)))
        items[:k] = new
        files[idx] = struct.pack('<%dH' % len(items), *items) + bytes(f[2 * len(items):]); changed += 1
    self.rom.put_narc('a/2/8/2', files)
    self.log('Shops: %d shops randomized, %d kept (Poke Ball/Potion marts%s, hack-item shops), pool %d items'
             % (changed, kept, ' and TM shops' if opts.shop_keep_tm_shops else '', len(pool)))
Gen5B2W2.randomize_shops = randomize_shops

# ---------------- random moves (Gen 5: learnsets a/0/1/8, move data a/0/2/1, TM list in arm9) ----------------
GAMEBREAKING_MOVES = {49, 82}          # Sonic Boom, Dragon Rage (fixed damage, trivialises the early game)
ALWAYS_BANNED_MOVES = {0, 165, 0xFFFF}  # none, Struggle
LEARNSET_NARC = 'a/0/1/8'; MOVE_NARC = 'a/0/2/1'

def _move_table(self):
    mv = self.rom.narc(MOVE_NARC).files
    info = {}
    for i, f in enumerate(mv):
        if len(f) >= 6: info[i] = dict(type=f[0], cat=f[2], power=f[3])
    return info

def _learnsets(self):
    out = []
    for f in self.rom.narc(LEARNSET_NARC).files:
        ent = []
        for k in range(0, len(f) - 3, 4):
            m, lv = struct.unpack_from('<HH', f, k)
            if m == 0xFFFF: break
            ent.append([m, lv])
        out.append(ent)
    return out

def move_pool(self, ban_gamebreaking=True):
    """Moves that the game itself teaches by level-up somewhere (keeps hack-only Max/Z moves and unused slots out)."""
    info = _move_table(self); used = set()
    for ent in _learnsets(self):
        for m, lv in ent: used.add(m)
    pool = {m for m in used if m in info} - ALWAYS_BANNED_MOVES
    if ban_gamebreaking: pool -= GAMEBREAKING_MOVES
    return sorted(pool), info

def randomize_moves(self, rng, opts, starters):
    pool, info = move_pool(self, opts.moves_ban_gamebreaking)
    damaging = [m for m in pool if info[m]['cat'] in (1, 2) and info[m]['power'] > 1]
    stab = opts.moves_stab_pct / 100.0
    def pick(types, exclude, need_damage=False, pmin=0, pmax=999):
        base = damaging if need_damage else pool
        base = [m for m in base if pmin <= info[m]['power'] <= pmax] if (pmin or pmax < 999) else base
        cand = [m for m in base if m not in exclude] or base
        if stab and rng.random() < stab:
            same = [m for m in cand if info[m]['type'] in types]
            if same: return rng.choice(same)
        return rng.choice(cand)
    ls_narc = self.rom.narc(LEARNSET_NARC); sets = _learnsets(self); n = 0
    if opts.moves_levelup:
        for i, ent in enumerate(sets):
            if not ent or i >= len(self.personal) or len(self.personal[i]) < 8: continue
            types = {self.personal[i][6], self.personal[i][7]}; used = set()
            for k, e in enumerate(ent):
                e[0] = pick(types, used, need_damage=(k == 0)); used.add(e[0])
            n += 1
    if opts.moves_4_start:
        for i, ent in enumerate(sets):
            if not ent or i >= len(self.personal) or len(self.personal[i]) < 8: continue
            types = {self.personal[i][6], self.personal[i][7]}; used = {e[0] for e in ent}
            while len(ent) < 4:
                m = pick(types, used); used.add(m); ent.insert(0, [m, 1])
            for e in ent[:4]: e[1] = 1
            ent.sort(key=lambda e: e[1])
    if opts.moves_starter_good:
        thr = opts.moves_starter_power
        for sp in starters:
            ent = sets[sp]; types = {self.personal[sp][6], self.personal[sp][7]}
            early = [e for e in ent if e[1] <= 5]
            if any(info.get(e[0], {}).get('cat') in (1, 2) and info[e[0]]['power'] >= thr for e in early): continue
            m = pick(types, {e[0] for e in ent}, need_damage=True, pmin=thr, pmax=max(thr + 30, 80))
            if early: early[-1][0] = m          # the last move learned by Lv 5 is always in the starter's moveset
            else: ent.insert(0, [m, 1])
    if opts.moves_levelup or opts.moves_4_start or opts.moves_starter_good:
        files = []
        for ent, orig in zip(sets, ls_narc.files):
            if not ent and len(orig) <= 4: files.append(bytes(orig)); continue
            files.append(b''.join(struct.pack('<HH', m, lv) for m, lv in ent) + b'\xff\xff\xff\xff')
        ls_narc.files = files; self.rom.put_path(LEARNSET_NARC, ls_narc.save())
        self.log('Moves: %s%s%s (pool %d moves, same-type bias %d%%)' % (
            'level-up movesets randomized for %d entries; ' % n if opts.moves_levelup else '',
            '4 moves from Lv 1; ' if opts.moves_4_start else '',
            'starters get a damaging move with power >= %d by Lv 5; ' % opts.moves_starter_power if opts.moves_starter_good else '',
            len(pool), opts.moves_stab_pct))
    if opts.moves_tms:
        a9, ainfo = self.rom.arm9(); k = bytes(a9).find(TM01_04)
        if k < 0: raise RuntimeError('TM table not found')
        hms = set(struct.unpack_from('<6H', a9, k + 92 * 2))
        cand = [m for m in pool if m not in hms]
        new = rng.sample(cand, 95)
        struct.pack_into('<92H', a9, k, *new[:92]); struct.pack_into('<3H', a9, k + 98 * 2, *new[92:])
        self.rom.put_arm9(a9, ainfo)
        self.log('Moves: TM01-95 now teach random moves (HMs unchanged; TM compatibility unchanged; the bag text still shows the old description)')

Gen5B2W2.move_pool = move_pool
Gen5B2W2.randomize_moves = randomize_moves

# ---------------- QoL: run without Running Shoes ----------------
# Field overlay helper "player has Running Shoes": push {r3,lr}; 3x bl (get event work); ldr r1,=FLAG; bl CheckFlag;
# cmp r0,#0; beq; movs r0,#1; pop; movs r0,#0; pop; .word FLAG. We make it return 1 (movs r0,#1; bx lr).
RUN_FLAG_TAIL = bytes.fromhex('0028 01d0 0120 08bd 0020 08bd'.replace(' ', ''))
def _find_run_check(d):
    k = d.find(RUN_FLAG_TAIL)
    while k >= 0:
        st = k - 0x14
        if st >= 0 and d[st:st + 2] == b'\x08\xb5' and d[k - 6] == 0x04 and d[k - 5] == 0x49 and k % 2 == 0:
            lit = (k - 6 + 4 & ~3) + 4 * 4
            if lit + 4 <= len(d) and 0 < int.from_bytes(d[lit:lit + 4], 'little') < 0x1000: return st
        k = d.find(RUN_FLAG_TAIL, k + 1)
    return -1
def patch_always_run(self):
    for e in self.rom.overlays():
        try: d = self.rom.overlay_data(e)
        except Exception: continue
        st = _find_run_check(bytes(d))
        if st >= 0:
            d[st:st + 4] = bytes.fromhex('01207047'); self.rom.put_overlay(e, d)
            self.log('QoL: running without the Running Shoes (overlay %d, 0x%08X)' % (e[0], e[1] + st)); return
    raise RuntimeError('running-shoes check not found')
Gen5B2W2.patch_always_run = patch_always_run
