"""Data-only quality-of-life tweaks shared by all families (personal data + B2W2 marts)."""
import struct

# personal data layout per generation: catch rate byte, hatch cycles byte, base EXP yield (offset, struct fmt)
LAYOUT = {5: dict(path='a/0/1/6', catch=0x08, hatch=0x13, exp=(0x22, '<H', 0xFFFF)),
          4: dict(path=None, catch=0x08, hatch=0x11, exp=(0x09, '<B', 0xFF))}

def _personal(h):
    gen = 4 if hasattr(h, 'personal_path') else 5
    L = LAYOUT[gen]; path = h.personal_path if gen == 4 else L['path']
    return gen, L, path, [bytearray(f) for f in h.rom.narc(path).files]

def _save(h, path, files):
    h.rom.put_narc(path, [bytes(f) for f in files]); h.personal = [bytes(f) for f in files]

def personal_tweaks(h, opts):
    """EXP multiplier (base EXP yield x N), catch rate multiplier (x N, max 255), fast egg hatching (1 cycle)."""
    exp_m = max(1, int(getattr(opts, 'exp_multiplier', 1) or 1)); catch_m = max(1, int(getattr(opts, 'catch_multiplier', 1) or 1))
    fast_egg = getattr(opts, 'fast_eggs', False)
    if exp_m == 1 and catch_m == 1 and not fast_egg: return []
    gen, L, path, files = _personal(h); capped = 0; n = 0
    for i in h.sp.ids:
        if i >= len(files) or len(files[i]) < 0x24 - (0x0C if gen == 4 else 0): continue
        f = files[i]; n += 1
        if catch_m > 1: f[L['catch']] = min(255, f[L['catch']] * catch_m)
        if fast_egg and f[L['hatch']] > 1: f[L['hatch']] = 1
        if exp_m > 1:
            o, fmt, mx = L['exp']; v = struct.unpack_from(fmt, f, o)[0]; nv = v * exp_m
            if nv > mx: nv = mx; capped += 1
            struct.pack_into(fmt, f, o, nv)
    _save(h, path, files); notes = []
    if exp_m > 1:
        h.log('QoL: EXP x%d (base EXP yields multiplied for %d species%s)' % (exp_m, n, ', %d capped at the game maximum' % capped if capped else ''))
        if capped: notes.append('EXP x%d: %d species reached the Gen %d cap (255) and give a bit less than x%d' % (exp_m, capped, gen, exp_m))
    if catch_m > 1: h.log('QoL: catch rates x%d (max 255)' % catch_m)
    if fast_egg: h.log('QoL: eggs hatch after 1 egg cycle')
    return notes

RARE_CANDY = 50
STONES = (80, 81, 82, 83, 84, 85, 107, 108, 109)   # Sun, Moon, Fire, Thunder, Water, Leaf, Shiny, Dusk, Dawn
POKE_BALL = 4

def marts_candy_stones(h):
    """B2W2: add Rare Candy + the evolution stones to every Poke Mart list (lists that sell Poke Balls)."""
    sn = h.rom.narc('a/2/8/2'); files = list(sn.files); n = 0
    for idx, f in enumerate(files):
        k = len(f) // 2; items = list(struct.unpack('<%dH' % k, f[:2 * k]))
        end = items.index(0xFFFF) if 0xFFFF in items else len(items)
        cur = items[:end]
        if POKE_BALL not in cur: continue
        add = [x for x in (RARE_CANDY,) + STONES if x not in cur]
        items = cur + add + items[end:]
        files[idx] = struct.pack('<%dH' % len(items), *items); n += 1
    h.rom.put_narc('a/2/8/2', files)
    h.log('QoL [untested]: Rare Candy and evolution stones added to %d Poke Mart lists' % n)


# ---- shiny boost: the shared "is this personality shiny" check compares (tid^sid^pid_hi^pid_lo) with 8 ----
SHINY_SIG = bytes.fromhex('58 40 12 0c 48 40 50 40 08 28 01 d2 01 20')
def shiny_boost(h, mult):
    """Raise the shiny threshold 8 -> 8*mult (max 255, about 1 in 257). Returns notes."""
    rom = h.rom; a9, info = rom.arm9(); a9 = bytearray(a9)
    k = bytes(a9).find(SHINY_SIG)
    if k < 0 or bytes(a9).find(SHINY_SIG, k + 1) >= 0: return ['shiny boost not applied: shiny check not found']
    thr = min(255, 8 * int(mult)); a9[k + 8] = thr; rom.put_arm9(a9, info)
    h.log('QoL: shiny chance x%d (about 1 in %d), check at 0x%08X' % (int(mult), 65536 // thr, info['ram'] + k + 8))
    return []

# ---- starting money (Gen 4): the new-save function sets money with a literal 3000 right after its "pop {r4,pc}" ----
def _money_sig_ok(d, k):
    # 20 1c ?? f6 ?? ?? 0? 49 ?? f6 ?? ?? 20 1c ?? f6 ?? ?? ?? f6 ?? ?? 10 bd [b8 0b 00 00]
    s = k - 24
    return s >= 0 and d[s:s + 2] == b'\x20\x1c' and d[s + 3] == 0xF6 and d[s + 7] == 0x49 and d[s + 9] == 0xF6 \
        and d[s + 12:s + 14] == b'\x20\x1c' and d[s + 22:s + 24] == b'\x10\xbd'
def start_money(h, amount):
    rom = h.rom; lit = struct.pack('<I', 3000); hits = []
    for e in rom.overlays():
        try: d = rom.overlay_data(e)
        except Exception: continue
        k = bytes(d).find(lit)
        while k >= 0:
            if k % 4 == 0 and _money_sig_ok(d, k): hits.append((e, d, k))
            k = bytes(d).find(lit, k + 1)
    if len(hits) != 1: return ['starting money not applied: new-game money code not found (%d matches)' % len(hits)]
    e, d, k = hits[0]; amount = max(0, min(999999, int(amount)))
    struct.pack_into('<I', d, k, amount); rom.put_overlay(e, d)
    h.log('QoL [untested]: starting money %d (overlay %d)' % (amount, e[0]))
    return []


# ---- Pokemon data randomizers (own design): base stats, types, wild held items ----
HELD_POOL = list(range(149, 190)) + list(range(213, 269)) + list(range(270, 298))   # berries + ordinary held items
def pokemon_data(h, opts, rng):
    mode = getattr(opts, 'random_stats', 'off'); types = getattr(opts, 'random_types', False)
    held = getattr(opts, 'wild_held_items', False); pct = int(getattr(opts, 'random_stats_pct', 20))
    if mode == 'off' and not types and not held: return []
    gen, L, path, files = _personal(h)
    tlist = [t for t in range(18) if t != 9] if gen == 4 else list(range(17))
    item_slots = (0x0C, 0x0E) if gen == 4 else (0x0C, 0x0E, 0x10)
    n = 0
    for i in h.sp.ids:
        if i >= len(files) or len(files[i]) < 0x18: continue
        f = files[i]; n += 1
        if mode != 'off':
            st = list(f[0:6]); bst = sum(st)
            if mode == 'shuffle':
                hp = st[0] if getattr(opts, 'random_stats_keep_hp', False) else None
                rng.shuffle(st)
                if hp is not None: k = st.index(hp); st[0], st[k] = st[k], st[0]
            else:   # each stat moved by up to +/-pct %, then rescaled so the total stays the same
                st = [max(1, int(round(s * (1 + rng.uniform(-pct, pct) / 100.0)))) for s in st]
                k = bst / float(sum(st)); st = [max(1, min(255, int(round(s * k)))) for s in st]
            if f[0] == 1 and i == 292: st[0] = 1          # Shedinja keeps 1 HP
            f[0:6] = bytes(st)
        if types:
            dual = f[6] != f[7]; a = rng.choice(tlist); b = rng.choice([t for t in tlist if t != a]) if dual else a
            f[6], f[7] = a, b
        if held:
            for k, o in enumerate(item_slots):
                chance = (0.30, 0.10, 0.02)[k]
                struct.pack_into('<H', f, o, rng.choice(HELD_POOL) if rng.random() < chance else 0)
    _save(h, path, files)
    if mode != 'off': h.log('Pokemon: base stats %s for %d species (totals kept)' % ('shuffled' if mode == 'shuffle' else 'randomized +/-%d%%' % pct, n))
    if types: h.log('Pokemon: random types for %d species (single-type stays single-type)' % n)
    if held: h.log('Pokemon: random wild held items (30%% / 10%%%s chances)' % (' / 2%' if gen == 5 else ''))
    return []


# ---- TM compatibility (own design) ----
TM_BITS = {4: (0x1C, 92, 8), 5: (0x28, 95, 6)}   # offset of the bit field, number of TMs, number of HMs
def tm_compat(h, mode, rng):
    """mode 'full': every Pokemon learns every TM/HM.  'random': each Pokemon keeps how many TMs it had, but which
    TMs is random. HM compatibility is never reduced (needed to progress)."""
    gen, L, path, files = _personal(h); o, ntm, nhm = TM_BITS[gen]; n = 0
    for i in h.sp.ids:
        if i >= len(files) or len(files[i]) < o + 13: continue
        f = files[i]; n += 1
        bits = [(f[o + b // 8] >> (b % 8)) & 1 for b in range(ntm + nhm)]
        if mode == 'full': bits = [1] * (ntm + nhm)
        else:
            k = sum(bits[:ntm]); new = set(rng.sample(range(ntm), k)); bits = [1 if b in new else 0 for b in range(ntm)] + bits[ntm:]
        for b, v in enumerate(bits):
            if v: f[o + b // 8] |= 1 << (b % 8)
            else: f[o + b // 8] &= ~(1 << (b % 8)) & 0xFF
    _save(h, path, files)
    h.log('Pokemon: %s TM compatibility for %d species%s' % ('full' if mode == 'full' else 'random', n, '' if mode == 'full' else ' (same number of TMs each, HMs unchanged)'))
    return []


# ---- random evolutions (own design): same methods and levels, new targets of similar strength ----
def random_evolutions(h, rng, pct=15):
    gen = 4 if hasattr(h, 'personal_path') else 5
    path = getattr(h, 'EVO_NARC', None) or ('a/0/3/4' if h.family.startswith('HeartGold') else 'poketool/personal/evo.narc')
    files = [bytearray(f) for f in h.rom.narc(path).files]
    pool = list(h.pool(False, 9)); bst = h.sp.bst; ids = set(h.sp.ids); n = 0; log = []
    for i in h.sp.ids:
        if i >= len(files): continue
        f = files[i]
        for e in range(7):
            o = e * 6
            if o + 6 > len(f): break
            m, p, t = struct.unpack_from('<HHH', f, o)
            if m == 0 or t not in ids: continue
            lo, hi = bst[t] * (1 - pct / 100.0), bst[t] * (1 + pct / 100.0)
            cand = [s for s in pool if lo <= bst[s] <= hi and s != i and s != t] or [s for s in pool if s != i]
            nt = rng.choice(cand); struct.pack_into('<H', f, o + 4, nt); n += 1
            log.append((i, t, nt))
    h.rom.put_narc(path, [bytes(f) for f in files])
    h.log('Pokemon: %d evolutions now lead to random species of similar strength (+/-%d%% base stat total; same method and level)' % (n, pct))
    h.evo_log = log
    return []


# ---- Gen 4 options: battle animations off for new saves, forced Set battle style ----
# Options_Init clears bit 0x40 (battle style) and bit 0x80 (battle scene) with "ldrh r1,[r4]; movs r0,#N; bics r1,r0; strh".
G4_OPT_INIT = bytes.fromhex('21884020814321802188802081432180')
G4_STYLE_GET = bytes.fromhex('00884006c00f7047')          # ldrh r0,[r0]; lsls r0,#25; lsrs r0,#31; bx lr
def battle_options(h, anim_off, force_set):
    rom = h.rom; a9, info = rom.arm9(); a9 = bytearray(a9); b = bytes(a9); notes = []
    if anim_off:
        k = b.find(G4_OPT_INIT)
        if k < 0 or b.find(G4_OPT_INIT, k + 1) >= 0: notes.append('battle animations default not applied: options code not found')
        else:
            a9[k + 12] = 0x01     # bics -> orrs: new saves start with Battle Scene OFF (still changeable in Options)
            h.log('QoL: new saves start with battle animations OFF (Options menu can turn them back on)')
    if force_set:
        k = b.find(G4_STYLE_GET); k2 = b.find(G4_OPT_INIT)
        if k < 0 or b.find(G4_STYLE_GET, k + 1) >= 0 or k2 < 0 or not (0 < k - k2 < 0x200):
            notes.append('forced Set mode not applied: options code not found')
        else:
            a9[k:k + 4] = bytes.fromhex('01207047')   # always "Set"
            h.log('Nuzlocke: battle style is always Set')
    rom.put_arm9(a9, info)
    return notes
