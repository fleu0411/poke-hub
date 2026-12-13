"""Shared trainer engine for Gen 4 (DP / Pt / HGSS) and Gen 5 (BW / B2W2).

File formats (one trdata + one trpoke file per trainer, same index = trainer ID):
  trdata (20 bytes): u8 flags (bit0 custom moves, bit1 held items), u8 class, u8 battle type, u8 party size,
                     u16 items[4], u32 AI flags, ...
  trpoke entry Gen 5: u8 difficulty, u8 gender/ability, u16 level, u16 species, u16 form, [u16 item], [u16 moves[4]]
  trpoke entry Gen 4: u8 difficulty, u8 gender/ability, u16 level, u16 species | form << 10, [u16 item], [u16 moves[4]],
                      (Pt / HGSS) u16 ball seal; files padded to 4 bytes.
'difficulty' is the IV byte: every IV = difficulty * 31 / 255.
Gen 4 personality (pokeplatinum / pokeheartgold trainer_data.c): LCRNG seeded with difficulty + level + species +
trainer ID, advanced <class> times, PID = (rand16 << 8) + (0x78 female class / 0x88 otherwise); nature = PID % 25.
So a boss's nature can be chosen by picking the difficulty byte (247..255 -> IVs 30..31). Gen 5 has no such control.
"""
import struct
from collections import Counter

BOSS_CLASS_NAMES = ('Leader', 'Elite Four', 'Champion')
ITEM_FULL_RESTORE = 23
HELD_HARD = (158, 158, 155)                       # Sitrus, Sitrus, Oran
HELD_BRUTAL = (234, 270, 275, 268, 158, 157)      # Leftovers, Life Orb, Focus Sash, Expert Belt, Sitrus, Lum
NATURE_NAMES = ['Hardy', 'Lonely', 'Brave', 'Adamant', 'Naughty', 'Bold', 'Docile', 'Relaxed', 'Impish', 'Lax',
                'Timid', 'Hasty', 'Serious', 'Jolly', 'Naive', 'Modest', 'Mild', 'Quiet', 'Bashful', 'Rash', 'Calm',
                'Gentle', 'Sassy', 'Careful', 'Quirky']
GEN4_CLASS_GENDER_SIG = bytes([0, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1])

# per difficulty: level %, IV byte for everyone / bosses, bosses get 6, AI upgrade (none/boss/all),
# boss held items, natures for bosses (Gen 4), strip trainer items
DIFFICULTY = {
    'easy':   dict(lv=-10, iv_all=0,    iv_boss=None, boss6=False, ai=None,   held=None,     natures=False, strip=True,  heal=0),
    'normal': dict(lv=0,   iv_all=None, iv_boss=None, boss6=False, ai=None,   held=None,     natures=False, strip=False, heal=0),
    'hard':   dict(lv=10,  iv_all=None, iv_boss=255,  boss6=True,  ai='boss', held='hard',   natures=False, strip=False, heal=0),
    'brutal': dict(lv=20,  iv_all=255,  iv_boss=255,  boss6=True,  ai='all',  held='brutal', natures=True,  strip=False, heal=2),
}

def lcrng_pid(dv, level, species, tid, tclass, gmod):
    s = (dv + level + species + tid) & 0xFFFFFFFF; r = s
    for _ in range(tclass):
        s = (s * 0x41C64E6D + 0x6073) & 0xFFFFFFFF; r = s >> 16
    return ((r << 8) + gmod) & 0xFFFFFFFF

def nature_prefs(stats):
    hp, atk, de, spe, spa, spd = stats[:6]
    if atk >= spa + 10: return [13, 3] if spe >= 80 else [3, 13]          # Jolly / Adamant
    if spa >= atk + 10: return [10, 15] if spe >= 80 else [15, 10]        # Timid / Modest
    return [11, 14, 19, 1]                                                 # Hasty, Naive, Rash, Lonely (mixed)

def best_dv(level, species, tid, tclass, gmod, stats):
    """(dv, nature) giving the best nature with IVs 30-31 (dv 247..255)."""
    prefs = nature_prefs(stats); best = None
    for dv in range(255, 246, -1):
        nat = lcrng_pid(dv, level, species, tid, tclass, gmod) % 25
        score = prefs.index(nat) if nat in prefs else (10 if nat % 6 == 0 else 99)
        key = (score, 255 - dv)
        if best is None or key < best[0]: best = (key, dv, nat)
    return best[1], best[2]

class Fmt:
    def __init__(self, gen, base, seal):
        self.gen, self.base, self.seal = gen, base, seal
    def size(self, f): return self.base + (2 if f & 2 else 0) + (8 if f & 1 else 0) + (2 if self.seal else 0)
    def parse(self, f, n, data):
        es = self.size(f)
        if n == 0 or len(data) not in (es * n, es * n + 2): return None
        out = []
        for k in range(n):
            e = data[k * es:(k + 1) * es]; o = self.base
            if self.gen == 5:
                iv, ab, lv, sp, fm = struct.unpack_from('<BBHHH', e)
            else:
                iv, ab, lv, x = struct.unpack_from('<BBHH', e); sp, fm = x & 0x3FF, x >> 10
            item = moves = None; seal = 0
            if f & 2: item = struct.unpack_from('<H', e, o)[0]; o += 2
            if f & 1: moves = bytes(e[o:o + 8]); o += 8
            if self.seal: seal = struct.unpack_from('<H', e, o)[0]
            out.append(dict(iv=iv, ab=ab, lv=lv, sp=sp, fm=fm, item=item, moves=moves, seal=seal))
        return out
    def build(self, f, mons):
        out = bytearray()
        for m in mons:
            if self.gen == 5: out += struct.pack('<BBHHH', m['iv'], m['ab'], m['lv'], m['sp'], m['fm'])
            else: out += struct.pack('<BBHH', m['iv'], m['ab'], m['lv'], (m['sp'] & 0x3FF) | (m['fm'] << 10))
            if f & 2: out += struct.pack('<H', m.get('item') or 0)
            if f & 1: out += m.get('moves') or bytes(8)
            if self.seal: out += struct.pack('<H', m.get('seal', 0))
        if self.gen == 4 and len(out) % 4: out += b'\0\0'
        return bytes(out)

def randomize_trainers(h, rng, opts, starters, fmt, class_names, personal, class_gender=None):
    """h: game handler (rom, sp, pool, log, TRDATA, TRPOKE, STARTER_LINES). Returns (teams, rival groups)."""
    rom, sp = h.rom, h.sp
    tdn = rom.narc(h.TRDATA); tpn = rom.narc(h.TRPOKE)
    td = [bytearray(x) for x in tdn.files]; tp = list(tpn.files)
    if getattr(opts, 'trainer_any_species', False):
        pool = h.pool(True, 9)
    else:
        pool = h.pool(opts.trainer_legendaries, opts.trainer_max_gen)
    if not pool: raise RuntimeError('trainer species pool is empty')
    diff = DIFFICULTY.get(getattr(opts, 'difficulty', 'normal'), DIFFICULTY['normal'])
    rush = getattr(opts, 'boss_rush', False)
    D_boss = DIFFICULTY['brutal'] if rush else diff
    D_reg = DIFFICULTY['easy'] if rush else diff
    lines = dict(h.STARTER_LINES)
    boss_cls = {i for i, n in enumerate(class_names or []) if n.strip() in BOSS_CLASS_NAMES}
    notes = []
    if not class_names: notes.append('trainer class names not found: boss options (difficulty/boss rush/type lock) only change levels')
    stats = lambda s: personal[s][:6] if s < len(personal) and len(personal[s]) >= 6 else bytes(6)

    def parse(i):
        d = td[i]
        if len(d) < 20: return None
        mons = fmt.parse(d[0], d[3], tp[i])
        return None if mons is None else [d[0], mons]

    def pick(orig, lock_type=None):
        cand = pool
        if lock_type is not None:
            c = [x for x in pool if lock_type in sp.types.get(x, ())]
            if c: return rng.choice(c)
        if opts.trainer_mode == 'similar' and orig in sp.bst:
            b = sp.bst[orig]; w = opts.trainer_bst_pct / 100.0
            while True:
                cand = [x for x in pool if abs(sp.bst[x] - b) <= b * w]
                if len(cand) >= 3 or w > 2: break
                w += 0.05
        elif opts.trainer_mode == 'type' and orig in sp.types:
            ts = set(sp.types[orig]); cand = [x for x in pool if ts & set(sp.types[x])] or pool
        return rng.choice(cand)

    def team_type(mons):
        c = Counter()
        for m in mons:
            for t in set(sp.types.get(m['sp'], ())): c[t] += 1
        return c.most_common(1)[0][0] if c else None

    keep_moves = not opts.trainer_strip_moves
    parsed = {i: parse(i) for i in range(len(td))}
    stat = Counter()

    def finish(i, f, mons, boss, randomized=True):
        D = D_boss if boss else D_reg
        f2 = f if keep_moves else f & ~1
        if boss and D['boss6'] and len(mons) < 6:
            top = max(m['lv'] for m in mons); lt = team_type(mons) if getattr(opts, 'gym_type_lock', False) else None
            while len(mons) < 6:
                mons.insert(0, dict(iv=mons[0]['iv'], ab=0, lv=max(1, top - 2), sp=pick(mons[0]['sp'], lt), fm=0,
                                    item=0, moves=None, seal=0))
            if f2 & 1: f2 &= ~1; stat['moves_dropped'] += 1        # added Pokemon have no custom moves -> level-up moves
            stat['boss_filled'] += 1
        boost = opts.trainer_level_boost + D['lv']
        for m in mons:
            if boost: m['lv'] = max(1, min(100, int(round(m['lv'] * (1 + boost / 100.0)))))
            if not keep_moves: m['ab'] = 0
            iv = D['iv_boss'] if boss and D['iv_boss'] is not None else D['iv_all']
            if iv is not None: m['iv'] = iv
        held = D['held'] if boss else None
        if held:
            f2 |= 2; src = HELD_BRUTAL if held == 'brutal' else HELD_HARD
            for m in mons:
                if not m.get('item'): m['item'] = rng.choice(src)
        if (opts.trainer_remove_items or D['strip']) and f2 & 2:
            for m in mons: m['item'] = 0
        if D['strip'] or opts.trainer_remove_items:
            td[i][4:12] = bytes(8)
        elif boss and D['heal']:
            its = list(struct.unpack_from('<4H', td[i], 4)); added = 0
            for k in range(4):
                if its[k] == 0 and added < D['heal']: its[k] = ITEM_FULL_RESTORE; added += 1
            struct.pack_into('<4H', td[i], 4, *its)
        if D['ai'] == 'all' or (D['ai'] == 'boss' and boss):
            struct.pack_into('<I', td[i], 12, struct.unpack_from('<I', td[i], 12)[0] | 0x7)
        if boss and (D['natures'] or getattr(opts, 'trainer_boss_natures', False)) and fmt.gen == 4:
            tclass = td[i][1]
            gmod = 0x78 if class_gender and tclass < len(class_gender) and class_gender[tclass] == 1 else 0x88
            for m in mons:
                m['ab'] = 0
                m['iv'], nat = best_dv(m['lv'], m['sp'], i, tclass, gmod, stats(m['sp']))
            stat['natured'] += 1
        td[i][0] = f2; td[i][3] = len(mons); tp[i] = fmt.build(f2, mons)
        if boss: stat['boss'] += 1

    done = set(); rivals = []
    if opts.rival_consistent:
        # rival battles: 3 versions of the same team (same class, levels and other species) that differ only in
        # which starter line they carry (consecutive in Gen 5 / DP / Pt, scattered in HGSS)
        groups = {}
        for i, p in parsed.items():
            if p is None: continue
            ms = p[1]; sl = [j for j, m in enumerate(ms) if m['sp'] in lines]
            if len(sl) != 1: continue
            key = (td[i][1], sl[0], tuple(m['lv'] for m in ms))
            groups.setdefault(key, []).append((i, lines[ms[sl[0]]['sp']], sl[0]))
        for key, mem in sorted(groups.items(), key=lambda kv: kv[1][0][0]):
            trip = []                              # same team used several times: split into triples by index order
            for x in sorted(mem):
                t = next((t for t in trip if len(t) < 3 and x[1] not in [y[1] for y in t]), None)
                if t is None: trip.append([x])
                else: t.append(x)
            for t in trip:
                if sorted(x[1] for x in t) != [0, 1, 2]: continue
                rivals.append(([x[0] for x in t], [x[1] for x in t], [[x[2]] for x in t]))
                for x in t: done.add(x[0])
        # rival scaling: order the rival's battles by level; stage s gets max(size, first size + s) up to 6
        order = sorted(rivals, key=lambda r: (max(m['lv'] for m in parsed[r[0][0]][1]), r[0][0]))
        base = len(parsed[order[0][0][0]][1]) if order else 0
        scale = getattr(opts, 'rival_scaling', False)
        for stage, (ids, ls, slots) in enumerate(order):
            ms = [parsed[t][1] for t in ids]
            shared = [pick(m['sp']) for m in ms[0]]
            extra = []
            if scale:
                want = min(6, max(len(ms[0]), base + stage)); n_add = want - len(ms[0])
                avg = int(round(sum(m['lv'] for m in ms[0]) / len(ms[0])))
                extra = [dict(iv=ms[0][0]['iv'], ab=0, lv=max(1, avg - 1), sp=pick(ms[0][0]['sp']), fm=0, item=0,
                              moves=None, seal=0) for _ in range(n_add)]
                if n_add: stat['rival_scaled'] += 1
            for k, t in enumerate(ids):
                f = parsed[t][0]
                for j, m in enumerate(ms[k]):
                    m['sp'] = starters[ls[k]] if j == slots[k][0] else shared[j]; m['fm'] = 0
                mons = [dict(x) for x in extra] + ms[k]
                if extra and f & 1 and keep_moves: f &= ~1
                finish(t, f, mons, td[t][1] in boss_cls)
    for i, p in parsed.items():
        if p is None or i in done: continue
        f, mons = p; boss = td[i][1] in boss_cls
        lt = team_type(mons) if boss and getattr(opts, 'gym_type_lock', False) and td[i][1] in boss_cls else None
        for m in mons: m['sp'] = pick(m['sp'], lt); m['fm'] = 0
        if lt is not None: stat['type_locked'] += 1
        finish(i, f, mons, boss); done.add(i)
    tdn.files = [bytes(x) for x in td]; tpn.files = tp
    rom.put_path(h.TRDATA, tdn.save()); rom.put_path(h.TRPOKE, tpn.save())
    extra = ', '.join('%s %d' % (k.replace('_', ' '), v) for k, v in sorted(stat.items()))
    h.log('Trainers: %d teams randomized (%s, difficulty %s%s), %d rival groups follow the starters%s'
          % (len(done), opts.trainer_mode, getattr(opts, 'difficulty', 'normal'), ', boss rush' if rush else '',
             len(rivals), ' [' + extra + ']' if extra else ''))
    for n in notes: h.log('Note: ' + n)
    return len(done), len(rivals)

def find_class_names(rom, narc_path, hint, parse, to_text=None):
    """Trainer class name list: the text file holding 'Leader', 'Elite Four' and 'Champion' (hint index first)."""
    files = rom.narc(narc_path).files
    def get(i):
        try: s = parse(files[i])
        except Exception: return None
        if isinstance(s, tuple): s = s[0]
        s = [to_text(x) for x in s] if to_text else s
        if 40 < len(s) < 1000 and all(any(x.strip() == n for x in s) for n in BOSS_CLASS_NAMES): return s
        return None
    if hint is not None and hint < len(files):
        s = get(hint)
        if s: return s
    for i in range(len(files)):
        s = get(i)
        if s: return s
    return None

def gen4_class_gender(rom, n):
    a9, info = rom.arm9(); k = a9.find(GEN4_CLASS_GENDER_SIG)
    if k < 0 or a9.find(GEN4_CLASS_GENDER_SIG, k + 1) >= 0: return None
    return bytes(a9[k:k + n])
