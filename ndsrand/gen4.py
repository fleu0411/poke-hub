"""Gen 4 (HeartGold/SoulSilver, Platinum, Diamond/Pearl): true-random wild hook.
The hook replaces the tail of the regular wild-encounter routine (land/surf/fishing/rock smash/headbutt):
species = exactly-uniform pick over the pool (LCRandom u16, Lemire rejection), Unown re-rolled unless the
game allows it there; repel/ability checks and mon creation are kept. Located by byte signature."""
import struct
from . import thumb, species as SP
from . import gen4text as T
from .species_data import SPECIES

def h(v): return struct.pack('<H', v)
def ldr_pc(rd, addr, lit): return h(0x4800 | rd << 8 | (lit - ((addr + 4) & ~3)) // 4)
def lsrs(rd, rm, sh): return h(0x0800 | sh << 6 | rm << 3 | rd)
def muls(rd, rm): return h(0x4340 | rm << 3 | rd)
def bcond(cond, addr, t):
    off = (t - (addr + 4)) // 2; assert -128 <= off < 128, (hex(addr), hex(t)); return h(0xD000 | cond << 8 | (off & 0xFF))
def b(addr, t):
    off = (t - (addr + 4)) // 2; assert -1024 <= off < 1024; return h(0xE000 | (off & 0x7FF))
def str_sp(rd, imm): return h(0x9000 | rd << 8 | imm // 4)
def ldr_sp(rd, imm): return h(0x9800 | rd << 8 | imm // 4)
def mov(rd, rn): return h(0x1C00 | rn << 3 | rd)
EQ, NE, CC = 0, 1, 3
BASE_GREAT_MARSH_RATE = 26; PERSONAL_MARSH_OFF = 0x18; WILD_MARK = 0xFF

def find(data, sig, start=0):
    pat = bytes.fromhex(sig.replace('..', '00')); mask = [sig[i:i + 2] != '..' for i in range(0, len(sig), 2)]
    i = data.find(pat[:2], start)
    while i >= 0:
        if i % 2 == 0 and i + len(pat) <= len(data) and all(not m or data[i + k] == pat[k] for k, m in enumerate(mask)): return i
        i = data.find(pat[:2], i + 1)
    return -1

# HGSS FieldSystem_GenerateRegularEncounter tail (pokeheartgold encounter_check.c), from the Unown check to the end.
# r4 = encSlots (8-byte entries, species u32 at +0), r5 = encounterGen, r6 = leadMon, r7 = level, [sp+0x10] = slot.
SIG_TAIL_HGSS = ('04a8 0078 c000 2058 c928 07d1 281c ........ 0028 02d1 05b0 0020 f0bd'
                 '281c 311c 3a1c ........ 0028 02d0 05b0 0020 f0bd'
                 '381c 291c ........ 0128 02d1 05b0 0020 f0bd'
                 '0095 0c98 0196 0290 04a8 0078 0b9a 391c c000 2058 0023 0004 000c ........ 0120 05b0 f0bd').replace(' ', '')
SIG_OUR_HOOK = '1104 090c 4843 120c 0104 090c 9142'.replace(' ', '')  # old (v0.3.0-dev) Lemire HGSS hook
SIG_OUR_HOOK_DPPT = '09df'  # checked together with the ability-call setup below
# LCRandom: state = state*1103515245 + 24691; return state >> 16 (arm9)
SIG_LCRANDOM = '05490648..68131c4343054818 18..60000c0004000c7047'.replace(' ', '')
# Platinum / Diamond / Pearl: the encounter function's tail after the switch: 'default: GF_ASSERT' bl, then
# ability check, repel check, CreateWildMon(species from slot). r4 = encSlots, r5 = encounterGen, r6 = leadMon, r7 = level.
SIG_TAIL_DPPT = ('281c 311c 3a1c ........ 0028 02d0 05b0 0020 f0bd 381c 291c ........ 0128 02d1 05b0 0020 f0bd'
                 '0c98 0096 0190 04a8 0078 0b9a 391c c000 2058 2b1c 0004 000c ........ 0120 05b0 f0bd').replace(' ', '')

class Gen4:
    untested = True
    def __init__(self, rom, log, family, personal_path):
        self.rom = rom; self.log = log; self.family = family
        if isinstance(personal_path, str): personal_path = [personal_path]
        self.personal_path = next(p for p in personal_path if rom.has(p))
        self.personal = rom.narc(self.personal_path).files
        n = min(493, len(self.personal) - 1)
        sp = SP.SpeciesInfo()
        for i in range(1, n + 1):
            p = self.personal[i]
            sp.ids.append(i); sp.nat[i] = i; sp.name[i] = SPECIES[i][0]
            sp.bst[i] = sum(p[:6]); sp.types[i] = (p[6], p[7])
        self.sp = sp
        self.names = {}
        tn = getattr(self, 'TEXT_NARC', None)
        if tn:
            files = rom.narc(tn).files
            def is_names(i):
                try: st, _ = T.parse(files[i])
                except Exception: return None
                return st if len(st) > 493 and T.to_text(st[1]).upper() == 'BULBASAUR' and T.to_text(st[25]).upper() == 'PIKACHU' else None
            nm = is_names(self.NAMES_FILE) if self.NAMES_FILE < len(files) else None
            for i in ([] if nm else range(len(files))):
                nm = is_names(i)
                if nm: break
            if not nm: raise RuntimeError('species name text not found')
            self.names = {i: nm[i] for i in range(len(nm))}
            for i in sp.ids: sp.name[i] = T.to_text(nm[i]).title()
        self.loc = self._locate()
        if self.loc and self.loc['kind'] == 'dppt':
            self.unsupported = self.unsupported | {'wild_exclude_legendaries'}
        if not self.loc:
            for e in rom.overlays():
                try: d = rom.overlay_data(e)
                except Exception: continue
                if find(d, SIG_OUR_HOOK) >= 0 or find(d, '09df ..28 ..d2 4c1c 281c 311c 3a1c'.replace(' ', '')) >= 0 or find(d, '09df ..28 ..d2 481c 0490'.replace(' ', '')) >= 0:
                    self.already_patched = True; return
            raise RuntimeError('wild encounter routine signature not found')

    def _locate(self):
        a9, info = self.rom.arm9()
        k = find(a9, SIG_LCRANDOM)
        if k < 0: return None
        lcr = info['ram'] + k
        for e in self.rom.overlays():
            try: d = self.rom.overlay_data(e)
            except Exception: continue
            base = e[1]
            i = find(d, SIG_TAIL_HGSS)
            if i >= 0:
                bl = lambda off: thumb.bl_target(base + i + off, bytes(d[i + off:i + off + 4]))
                L = dict(ent=e, data=d, off=i, kind='hgss', lcrandom=lcr,
                         can_unown=bl(0x0E), ability=bl(0x22), repel=bl(0x34), create=bl(0x5C), length=0x66, basestat=None)
                co = L['create'] - base; j = find(d[co:co + 0x60], '1221')   # GetMonBaseStat(species, BASE_GENDER_RATIO)
                if j >= 0:
                    for k in range(co + j + 2, co + j + 8, 2):
                        t = thumb.bl_target(base + k, bytes(d[k:k + 4]))
                        if t: L['basestat'] = t; break
                return L
            i = find(d, SIG_TAIL_DPPT)
            if i >= 4 and thumb.bl_target(base + i - 4, bytes(d[i - 4:i])):
                bl = lambda off: thumb.bl_target(base + i + off, bytes(d[i + off:i + off + 4]))
                return dict(ent=e, data=d, off=i - 4, kind='dppt', lcrandom=lcr,
                            ability=bl(0x06), repel=bl(0x18), create=bl(0x3E), length=0x4C)
        return None

    already_patched = False

    def describe(self):
        if self.already_patched: return 'already randomized (true-random hook present)'
        L = self.loc
        return ('wild encounter routine in overlay %d at 0x%08X, LCRandom at 0x%08X; %d species'
                % (L['ent'][0], L['ent'][1] + L['off'], L['lcrandom'], len(self.sp.ids)))

    def pool(self, allow_legendary=True, max_gen=9):
        return [i for i in self.sp.ids if self.sp.gen(i) <= max_gen and (allow_legendary or not self.sp.legendary(i))]

    def hook_bytes(self, n, marked=False):
        if self.loc['kind'] == 'hgss': return self._hook_hgss(n, marked)
        if marked: raise RuntimeError('the legendary filter for wild Pokemon is not available on %s yet' % self.family)
        return self._hook_dppt(n)

    def _hook_dppt(self, n):
        """r = LCRandom() >> s; q, m = divmod(r, n) via BIOS SWI 9 (Div); reject q >= k (k = (65536>>s)//n, so the
        accepted r are exactly k*n values -> every species gets k of them: exactly uniform); species = m + 1."""
        L = self.loc; A = L['ent'][1] + L['off']
        s = 0
        while (65536 >> s) // n > 255: s += 1
        k = (65536 >> s) // n
        c = bytearray(); pc = lambda: A + len(c)
        roll = pc()
        c += thumb.bl(pc(), L['lcrandom'])
        if s: c += lsrs(0, 0, s)
        c += thumb.load_const(1, n)
        c += h(0xDF09)                                  # swi 9: r0 = r0 / r1, r1 = r0 % r1
        c += thumb.cmp_i8(0, k); c += bcond(2, pc(), roll)   # bhs roll  (cond 2 = CS/HS)
        c += thumb.adds_i8(1, 1) if False else h(0x1C4C)     # adds r4, r1, #1
        c += mov(0, 5) + mov(1, 6) + mov(2, 7); c += thumb.bl(pc(), L['ability']); c += thumb.cmp_i8(0, 0)
        j1 = len(c); c += b'\0\0'
        c += mov(0, 7) + mov(1, 5); c += thumb.bl(pc(), L['repel']); c += thumb.cmp_i8(0, 1)
        j2 = len(c); c += b'\0\0'
        c += ldr_sp(0, 0x30) + str_sp(6, 0) + str_sp(0, 4) + ldr_sp(2, 0x2C) + mov(1, 7) + mov(3, 5) + mov(0, 4)
        c += thumb.bl(pc(), L['create'])
        c += thumb.movs(0, 1) + h(0xB005) + h(0xBDF0)
        fail = pc(); c += thumb.movs(0, 0) + h(0xB005) + h(0xBDF0)
        c[j1:j1 + 2] = bcond(NE, A + j1, fail); c[j2:j2 + 2] = bcond(EQ, A + j2, fail)
        if len(c) > L['length']: raise ValueError('Gen 4 hook too long (%d > %d)' % (len(c), L['length']))
        c += h(0x46C0) * ((L['length'] - len(c)) // 2)
        return bytes(c)

    def _swi_roll(self, c, A, n, rd_species):
        s = 0
        while (65536 >> s) // n > 255: s += 1
        k = (65536 >> s) // n
        roll = A + len(c)
        c += thumb.bl(roll, self.loc['lcrandom'])
        if s: c += lsrs(0, 0, s)
        c += thumb.load_const(1, n) + h(0xDF09)            # swi 9 (Div): r0 = q, r1 = r % n
        c += thumb.cmp_i8(0, k); c += bcond(2, A + len(c), roll)   # bhs roll  -> exactly k*n accepted values
        c += h(0x1C48 | rd_species)                        # adds rd, r1, #1
        return roll

    def _hook_hgss(self, n, marked=False):
        L = self.loc; A = L['ent'][1] + L['off']
        c = bytearray(); pc = lambda: A + len(c)
        roll = self._swi_roll(c, A, n, 0)
        c += str_sp(0, 0x10)
        if marked:                                          # re-roll species whose Great Marsh rate byte is 0xFF
            c += thumb.movs(1, BASE_GREAT_MARSH_RATE); c += thumb.bl(pc(), L['basestat'])
            c += thumb.cmp_i8(0, WILD_MARK); c += bcond(EQ, pc(), roll); c += ldr_sp(0, 0x10)
        c += thumb.cmp_i8(0, 0xC9); j_unown = len(c); c += b'\0\0'
        c += mov(0, 5); c += thumb.bl(pc(), L['can_unown']); c += thumb.cmp_i8(0, 0); c += bcond(EQ, pc(), roll)
        c[j_unown:j_unown + 2] = bcond(NE, A + j_unown, pc())
        c += mov(0, 5) + mov(1, 6) + mov(2, 7); c += thumb.bl(pc(), L['ability']); c += thumb.cmp_i8(0, 0)
        j1 = len(c); c += b'\0\0'
        c += mov(0, 7) + mov(1, 5); c += thumb.bl(pc(), L['repel']); c += thumb.cmp_i8(0, 1)
        j2 = len(c); c += b'\0\0'
        c += str_sp(5, 0) + ldr_sp(0, 0x30) + str_sp(6, 4) + str_sp(0, 8)
        c += ldr_sp(0, 0x10) + ldr_sp(2, 0x2C) + mov(1, 7) + thumb.movs(3, 0)
        c += thumb.bl(pc(), L['create'])
        c += thumb.movs(0, 1); j3 = len(c); c += b'\0\0'
        fail = pc(); c += thumb.movs(0, 0)
        ret = pc(); c += h(0xB005) + h(0xBDF0)
        c[j1:j1 + 2] = bcond(NE, A + j1, fail); c[j2:j2 + 2] = bcond(EQ, A + j2, fail); c[j3:j3 + 2] = b(A + j3, ret)
        if len(c) > L['length']: raise ValueError('Gen 4 hook too long (%d > %d)' % (len(c), L['length']))
        c += h(0x46C0) * ((L['length'] - len(c)) // 2)
        return bytes(c)

    def _hook_hgss_lemire(self, n):
        L = self.loc; A = L['ent'][1] + L['off']; end = A + L['length']
        t = 65536 % n
        c = bytearray()
        pc = lambda: A + len(c)
        roll = pc()
        c += thumb.bl(pc(), L['lcrandom'])
        lit_fix = len(c); c += b'\0\0'                # ldr r2,=packed (patched below)
        c += thumb.lsls(1, 2, 16) + lsrs(1, 1, 16)    # r1 = n
        c += muls(0, 1)                                # r0 = r * n
        c += lsrs(2, 2, 16)                            # r2 = t = 65536 % n
        c += thumb.lsls(1, 0, 16) + lsrs(1, 1, 16)    # r1 = low 16 bits
        c += thumb.cmp_r(1, 2); c += bcond(CC, pc(), roll)
        c += lsrs(0, 0, 16) + thumb.adds_i8(0, 1)      # species = 1 + (r*n >> 16)
        c += str_sp(0, 0x10)
        c += thumb.cmp_i8(0, 0xC9); j_unown = len(c); c += b'\0\0'
        c += mov(0, 5); c += thumb.bl(pc(), L['can_unown']); c += thumb.cmp_i8(0, 0); c += bcond(EQ, pc(), roll)
        c[j_unown:j_unown + 2] = bcond(NE, A + j_unown, pc())
        c += mov(0, 5) + mov(1, 6) + mov(2, 7); c += thumb.bl(pc(), L['ability']); c += thumb.cmp_i8(0, 0)
        j1 = len(c); c += b'\0\0'
        c += mov(0, 7) + mov(1, 5); c += thumb.bl(pc(), L['repel']); c += thumb.cmp_i8(0, 1)
        j2 = len(c); c += b'\0\0'
        c += str_sp(5, 0) + ldr_sp(0, 0x30) + str_sp(6, 4) + str_sp(0, 8)
        c += ldr_sp(0, 0x10) + ldr_sp(2, 0x2C) + mov(1, 7) + thumb.movs(3, 0)
        c += thumb.bl(pc(), L['create'])
        c += thumb.movs(0, 1); j3 = len(c); c += b'\0\0'
        fail = pc(); c += thumb.movs(0, 0)
        ret = pc(); c += h(0xB005) + h(0xBDF0)         # add sp,#0x14; pop {r4-r7,pc}
        c[j1:j1 + 2] = bcond(NE, A + j1, fail); c[j2:j2 + 2] = bcond(EQ, A + j2, fail); c[j3:j3 + 2] = b(A + j3, ret)
        while pc() % 4: c += h(0x46C0)
        lit = pc(); c += struct.pack('<HH', n, t)
        c[lit_fix:lit_fix + 2] = ldr_pc(2, A + lit_fix, lit)
        if len(c) > L['length']: raise ValueError('Gen 4 hook too long (%d > %d)' % (len(c), L['length']))
        c += h(0x46C0) * ((L['length'] - len(c)) // 2)
        return bytes(c)

    def patch_wild(self, ids, exclude=()):
        ids = sorted(ids); exclude = set(exclude) & set(ids)
        if ids != list(range(1, len(ids) + 1)):
            raise RuntimeError('Gen 4 wild pool must be species 1..N (generation filter only)')
        L = self.loc; code = self.hook_bytes(len(ids), bool(exclude))
        if exclude:
            files = list(self.personal)
            for i in range(1, len(files)):
                if len(files[i]) > PERSONAL_MARSH_OFF:
                    want = WILD_MARK if i in exclude else (0 if files[i][PERSONAL_MARSH_OFF] == WILD_MARK else None)
                    if want is not None:
                        f = bytearray(files[i]); f[PERSONAL_MARSH_OFF] = want; files[i] = bytes(f)
            self.rom.put_narc(self.personal_path, files); self.personal = files
        d = L['data']; d[L['off']:L['off'] + len(code)] = code
        self.rom.put_overlay(L['ent'], d)
        self.log('Wild hook (always on): %d bytes at 0x%08X -> uniform random species from %d%s'
                 % (len(code), L['ent'][1] + L['off'], len(ids) - len(exclude),
                    ' (%d excluded by re-roll)' % len(exclude) if exclude else ''))
        return code

    # features not implemented for Gen 4 yet (core skips them with a note)
    unsupported = {'starters', 'mart_candy_stones', 'moves', 'trade_evos', 'random_abilities', 'shops',
                   'fastest_text', 'always_run'}
    def evolution_targets(self): return set()
    def full_tm_compat(self):
        from . import qol; qol.tm_compat(self, 'full', None)

    def patch_perfect_ivs(self):
        """Script gift Pokemon (the starter included) get IVs 31: Pokemon_GiveMonFromScript passes 'random IVs' (32)
        to the init routine; any value below 32 sets all six IVs to it."""
        a9, info = self.rom.arm9(); a9 = bytearray(a9); b = bytes(a9); hits = []
        sig = bytes.fromhex('00900190029003900' + '49a201c391c2023')
        k = b.find(sig)
        while k >= 0:
            if b'\x04\x22' in b[k + 16:k + 36]: hits.append(k)
            k = b.find(sig, k + 1)
        if len(hits) != 1: raise RuntimeError('gift Pokemon routine not found (%d matches)' % len(hits))
        a9[hits[0] + 14] = 31; self.rom.put_arm9(a9, info)
        self.log('Perfect IVs: starter and other script gifts get 31 IVs (0x%08X)' % (info['ram'] + hits[0] + 14))

    # ---------------- trainers ----------------
    ORIG_STARTERS = (387, 390, 393)
    STARTER_LINES = {387: 0, 388: 0, 389: 0, 390: 1, 391: 1, 392: 1, 393: 2, 394: 2, 395: 2}
    TRDATA = 'poketool/trainer/trdata.narc'; TRPOKE = 'poketool/trainer/trpoke.narc'
    MSG_NARC = 'msgdata/msg.narc'; CLASS_NAMES_HINT = 560; TRPOKE_SEAL = True
    def randomize_trainers(self, rng, opts, starters):
        from . import trainers as TR
        names = TR.find_class_names(self.rom, self.MSG_NARC, self.CLASS_NAMES_HINT, lambda d: T.parse(d)[0], T.to_text)
        cg = TR.gen4_class_gender(self.rom, len(names) if names else 0) if names else None
        return TR.randomize_trainers(self, rng, opts, starters, TR.Fmt(4, 6, self.TRPOKE_SEAL), names,
                                     self.personal, cg)

class GenPt(Gen4):
    untested = False   # starters/trainers/wilds verified in game (v0.4.0)
    MSG_NARC = 'msgdata/pl_msg.narc'; CLASS_NAMES_HINT = 619
    def __init__(self, rom, log):
        super().__init__(rom, log, 'Platinum', 'poketool/personal/pl_personal.narc')
        self.unsupported = self.unsupported - {'starters'}
    def patch_starters(self, starters, draft=None): return _dppt_patch_starters(self, starters, draft)
class GenDP(Gen4):
    untested = False   # Diamond verified in game; Pearl = same code path
    TRPOKE_SEAL = False
    def __init__(self, rom, log):
        super().__init__(rom, log, 'Diamond / Pearl', ['poketool/personal/personal.narc', 'poketool/personal_pearl/personal.narc'])
        self.unsupported = self.unsupported - {'starters'}
    def patch_starters(self, starters, draft=None): return _dppt_patch_starters(self, starters, draft)
class GenHGSS(Gen4):
    ORIG_STARTERS = (152, 155, 158)
    STARTER_LINES = {152: 0, 153: 0, 154: 0, 155: 1, 156: 1, 157: 1, 158: 2, 159: 2, 160: 2}
    TRDATA = 'a/0/5/5'; TRPOKE = 'a/0/5/6'; MSG_NARC = 'a/0/2/7'; CLASS_NAMES_HINT = 730
    TEXT_NARC = 'a/0/2/7'; NAMES_FILE = 237   # first guess; verified by content, else scanned
    def __init__(self, rom, log):
        super().__init__(rom, log, 'HeartGold / SoulSilver', 'a/0/0/2')
        self.unsupported = self.unsupported - {'starters'}
    def patch_starters(self, starters): return _hgss_patch_starters(self, starters)
    patch_perfect_ivs = None   # the HGSS starter is not made by the script gift routine (checked in game)

# ---------------- starters ----------------
from . import gen4text as T
TYPES4 = ['Normal', 'Fighting', 'Flying', 'Poison', 'Ground', 'Rock', 'Bug', 'Ghost', 'Steel', '???', 'Fire', 'Water',
          'Grass', 'Electric', 'Psychic', 'Ice', 'Dragon', 'Dark']
HGSS_STARTER_TRIPLE = struct.pack('<III', 152, 155, 158)     # u32 species table (arm9 + the selection overlay)
HGSS_RIVAL_MAGIC = bytes([0xCE, 0x00, 0x0C, 0x80, 0x11, 0x00, 0x0C, 0x80, 152, 0, 0x1C, 0x00, 0x05])

def _find_unique(d, pat):
    k = bytes(d).find(pat)
    return k if k >= 0 and bytes(d).find(pat, k + 1) < 0 else -1

def _find_text(rom, narc, test):
    for i, f in enumerate(rom.narc(narc).files):
        try: st, _ = T.parse(f)
        except Exception: continue
        if test([T.to_text(x) for x in st]): return i
    return None

def _hgss_patch_starters(self, starters):
    rom = self.rom; notes = []
    a9, info = rom.arm9(); a9 = bytearray(a9)
    o = _find_unique(a9, HGSS_STARTER_TRIPLE)
    if o < 0: raise RuntimeError('HG/SS starter table not found')
    struct.pack_into('<III', a9, o, *starters); rom.put_arm9(a9, info)
    self.log('Starters: arm9 table at 0x%08X' % (info['ram'] + o))
    # rival scripts: "if starter == 152 -> team A; elif == 155 -> team B; else C"
    sc = rom.narc('a/0/1/2'); files = list(sc.files); n = 0
    for f in range(len(files)):
        if HGSS_RIVAL_MAGIC not in files[f]: continue
        d = bytearray(files[f]); k = d.find(HGSS_RIVAL_MAGIC)
        if k < 0 or d.find(HGSS_RIVAL_MAGIC, k + 1) >= 0: continue
        struct.pack_into('<H', d, k + 8, starters[0])
        sb = struct.unpack_from('<i', d, k + 13)[0] + k + 17
        if 0 <= sb < len(d) - 6 and d[sb] == 0x11 and d[sb + 4] == 155:
            struct.pack_into('<H', d, sb + 4, starters[1])
        files[f] = bytes(d); n += 1
    rom.put_narc('a/0/1/2', files)
    self.log('Starters: %d rival scripts updated' % n)
    # starter screen text (Elm)
    tn = rom.narc('a/0/2/7'); tf = list(tn.files)
    sf = _find_text(rom, 'a/0/2/7', lambda s: len(s) >= 7 and sum('Poké Ball' in x for x in s[4:7]) == 3
                    and all(x.startswith('Professor Elm:') for x in s[1:4]))
    if sf is None: raise RuntimeError("Elm's starter text not found")
    st, key = T.parse(tf[sf]); names = self.names
    intros = ['So, you like ', 'You’ll take ', 'Do you want ']
    for i, sp in enumerate(starters):
        col = 3 if i == 0 else i
        nm = names[sp]; ty = TYPES4[self.personal[sp][6]]
        c = lambda v: [0xFFFE, 0xFF00, 1, v]
        st[i + 1] = T.encode('Professor Elm: ' + intros[i]) + c(col) + nm + c(0) + T.encode(',\nthe %s-type Pokémon?' % ty)
        st[i + 4] = c(col) + nm + c(0) + T.encode(', the %s-type Pokémon, is\nin this Poké Ball!' % ty)
    tf[sf] = T.build(st, key); rom.put_narc('a/0/2/7', tf)
    # cries
    for e in rom.overlays():
        try: d = rom.overlay_data(e)
        except Exception: continue
        k = _find_unique(d, HGSS_STARTER_TRIPLE)
        if k >= 0:
            struct.pack_into('<III', d, k, *starters); rom.put_overlay(e, d); break
    else: notes.append('starter selection-screen table not found (the old cries play on the selection screen)')
    return notes


# ---------------- D/P/Pt starters ----------------
# The briefcase screen overlay ends a function with "movs r0,#0; pop {r3,pc}" right before a u32 table of the three
# species, followed by the screen's first constant (0x20). The choice is returned to the field script, which gives
# that species. Scripts then test the starter with GetPlayerStarterSpecies (0xDE) followed by a chain of
# "compare var, species" (0x11) + "jump if" (0x1C/0x1D) blocks; those species values are swapped too.
DPPT_STARTER_SIG = bytes.fromhex('002008bd') + struct.pack('<III', 387, 390, 393) + bytes.fromhex('20000000')
DPPT_PREVIEW_SIG = bytes.fromhex('81229200a818291c813a')

def _thumb_bl(src, dst):
    off = (dst - (src + 4)) >> 1
    return struct.pack('<HH', 0xF000 | ((off >> 11) & 0x7FF), 0xF800 | (off & 0x7FF))

def _thumb_bl_target(d, src):
    hi, lo = struct.unpack_from('<HH', d, src)
    off = ((hi & 0x7FF) << 11) | (lo & 0x7FF)
    if off & 0x200000: off -= 0x400000
    return src + 4 + off * 2

def _dppt_patch_preview(d, table_off, latch=None):
    """Briefcase preview sprites: the app builds them from inline constants (0x81*4-0x81 = 387 ...), not from the
    species table. Replace the three calls with a loop that asks the app's own species getter for slot 0..2."""
    k = _find_unique(d, DPPT_PREVIEW_SIG)
    getter = table_off - 0x24
    if k < 0 or bytes(d[getter:getter + 2]) != b'\x08\xb5': return False
    make = _thumb_bl_target(d, k + 10)
    for j in (1, 2):    # the other two calls must look the same
        if bytes(d[k + 14 * j:k + 14 * j + 8]) != bytes([0x81 + j, 0x22, 0x92, 0x00, 0xA8, 0x18, 0x29, 0x1C]): return False
    code = bytearray(); H = lambda v: code.extend(struct.pack('<H', v))
    if latch is not None: code.extend(_thumb_bl(k, latch))
    H(0x2400); loop = k + len(code)
    H(0x1C20); code.extend(_thumb_bl(k + len(code), getter))
    H(0x1C02); H(0x00A0); H(0x1940); H(0x2181); H(0x0089); H(0x1840); H(0x1C29)
    code.extend(_thumb_bl(k + len(code), make))
    H(0x3401); H(0x2C03); H(0xDB00 | (((loop - (k + len(code) + 4)) >> 1) & 0xFF))
    if len(code) > 42: return False
    while len(code) < 42: H(0x46C0)
    d[k:k + 42] = code
    return True

def _dppt_draft_getter(d, table_off, starters, draft):
    """Starter draft: rewrite the 48-byte getter + table. getter(i) = table[i + 4*(L not held)] where the L state is
    latched once, when the briefcase opens (called from the preview loop). Layout (offsets from the getter):
      00 getter  10 latch  1c u32 0x04000131 (KEYINPUT high byte)  20 u16 B0 B1 B2 pad A0 A1 A2  2e u8 state (2 = A)"""
    g = table_off - 0x24
    code = [0xA207,              # adr r2, tbl (0x20)
            0x7B91,              # ldrb r1, [r2, #14]
            0x0849, 0x00C9,      # lsrs r1,#1 ; lsls r1,#3
            0x0040, 0x1840,      # lsls r0,#1 ; adds r0,r1
            0x5A10, 0x4770,      # ldrh r0,[r2,r0] ; bx lr
            0x4B02,              # 10 latch: ldr r3,[pc,#8] -> 0x1c
            0x781B,              # ldrb r3,[r3]
            0xA202,              # adr r2, tbl (0x14 aligned 0x18 + 8)
            0x7393,              # strb r3,[r2,#14]
            0x4770, 0x46C0]      # bx lr ; nop
    b = b''.join(struct.pack('<H', x) for x in code) + struct.pack('<I', 0x04000131)
    b += struct.pack('<7H', draft[0], draft[1], draft[2], 0, *starters) + bytes([2, 0])
    assert len(b) == 48
    d[g:g + 48] = b
    return g + 0x10

def _dppt_patch_starters(self, starters, draft=None):
    rom = self.rom; n_ov = 0
    for e in rom.overlays():
        try: d = rom.overlay_data(e)
        except Exception: continue
        k = _find_unique(d, DPPT_STARTER_SIG)
        if k >= 0:
            struct.pack_into('<III', d, k + 4, *starters)
            if draft:
                if bytes(d[k + 4 - 0x24:k + 4 - 0x22]) != b'\x08\xb5': raise RuntimeError('starter getter not found')
                pv = _dppt_patch_preview(d, k + 4, k + 4 - 0x24 + 0x10)
                if not pv: raise RuntimeError('starter draft needs the preview patch, which failed')
                _dppt_draft_getter(d, k + 4, starters, draft)
                self.log('Starters: draft - hold L while the briefcase opens for 3 more: ' +
                         ', '.join(SPECIES[x][0] for x in draft))
            else: pv = _dppt_patch_preview(d, k + 4)
            rom.put_overlay(e, d); n_ov += 1
            self.log('Starters: briefcase table in overlay %d at 0x%08X%s' % (e[0], e[1] + k + 4,
                     '' if pv else ' (preview sprites NOT patched: they will show the original three)'))
    if n_ov != 1: raise RuntimeError('starter briefcase table not found (%d matches)' % n_ov)
    m = dict(zip(self.ORIG_STARTERS, starters))
    for path in ('fielddata/script/scr_seq.narc', 'fielddata/script/scr_seq_release.narc'):
        try: files = list(rom.narc(path).files); break
        except KeyError: continue
    else: raise RuntimeError('script archive not found')
    nf = nv = 0
    for i, f in enumerate(files):
        d = bytearray(f); changed = False; k = d.find(b'\xde\x00')
        while k >= 0:
            if k + 4 <= len(d) and d[k + 3] == 0x80:
                var = d[k + 2]; j = k + 4; chain = []
                if d[j:j + 2] == b'\x29\x00' and d[j + 5] == 0x80 and d[j + 4] == var and d[j + 3] == 0x80:   # copy var
                    var = d[j + 2]; j += 6
                while d[j:j + 2] == b'\x11\x00' and d[j + 2] == var and d[j + 3] == 0x80 and d[j + 6] in (0x1C, 0x1D) and d[j + 7] == 0:
                    chain.append(j + 4); j += 6 + 7
                vals = [struct.unpack_from('<H', d, c)[0] for c in chain]
                if vals and all(v in m for v in vals):
                    for c, v in zip(chain, vals): struct.pack_into('<H', d, c, m[v])
                    changed = True; nv += len(vals)
            k = d.find(b'\xde\x00', k + 1)
        if changed: files[i] = bytes(d); nf += 1
    rom.put_narc(path, files)
    self.log('Starters: %d starter checks updated in %d scripts' % (nv, nf))
    try: _dppt_starter_text(self, starters, draft)
    except Exception as ex: self.log('Starters: briefcase text not updated (%s)' % ex)
    return []

def _dppt_starter_text(self, starters, draft=None):
    """Briefcase prompt lines ("Tiny Leaf Pokemon TURTWIG! / Will you take this Pokemon?") -> new species + type."""
    rom = self.rom
    for path in ('msgdata/pl_msg.narc', 'msgdata/msg.narc'):
        try: tf = list(rom.narc(path).files); break
        except KeyError: continue
    else: raise RuntimeError('message archive not found')
    sf = _find_text(rom, path, lambda s: len(s) >= 4 and 'TURTWIG' in s[1] and 'CHIMCHAR' in s[2] and 'PIPLUP' in s[3])
    if sf is None: raise RuntimeError('prompt text not found')
    st, key = T.parse(tf[sf])
    for i, sp in enumerate(starters):
        old = list(st[i + 1])
        col = old[:4] if old[:3] == [0xFFFE, 0xFF00, 1] else []
        nl = old.index(0xE000) if 0xE000 in old else len(old)
        p = self.personal[sp]; t1, t2 = TYPES4[p[6]], TYPES4[p[7]]
        ty = t1 if t1 == t2 else t1 + '/' + t2
        nm = lambda x: (list(self.names[x]) if x in self.names else T.encode(SPECIES[x][0].upper()))
        if draft:
            st[i + 1] = col + nm(sp) + ([0xFFFE, 0xFF00, 1, 0] if col else []) + T.encode(' (hold L: ') + nm(draft[i]) + T.encode(')') + old[nl:]
            continue
        st[i + 1] = col + T.encode(ty + ' Pokémon ') + (list(self.names[sp]) if sp in self.names else T.encode(SPECIES[sp][0].upper())) + ([0xFFFE, 0xFF00, 1, 0] if col else []) + T.encode('!') + old[nl:]
    tf[sf] = T.build(st, key)
    rom.put_narc(path, tf)
    self.log('Starters: briefcase prompt text updated (%s #%d)' % (path, sf))
