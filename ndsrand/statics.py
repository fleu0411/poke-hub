"""Static encounters (own design): the script command that starts a fixed wild battle,
"WildBattle species, level, ...", gets a new species. Legendary -> random legendary, others -> random
non-legendary of similar strength. Story legendaries are kept unless asked (their scripts are long cutscenes)."""
import struct

OPS = {'B2W2': ('a/0/5/6', 0x174), 'BW': ('a/0/5/7', 0x178),
       'PT': ('fielddata/script/scr_seq.narc', 0x2BD), 'DP': ('fielddata/script/scr_seq_release.narc', 0x2BD)}
STORY = {'B2W2': {643, 644, 646}, 'BW': {643, 644}, 'PT': {483, 484, 487}, 'DP': {483, 484}}

def randomize(h, fam, rng, include_story=False, pct=15):
    narc, op = OPS[fam]; files = list(h.rom.narc(narc).files)
    allp = set(h.pool(True, 9)); normal = set(h.pool(False, 9)); legend = sorted(allp - normal); normal = sorted(normal)
    bst = h.sp.bst; maxsp = max(h.sp.ids); keep = set() if include_story else STORY[fam]
    opb = struct.pack('<H', op); changed = []; memo = {}
    for i, f in enumerate(files):
        d = bytearray(f); k = bytes(d).find(opb); hit = False
        while k >= 0:
            if k % 2 == 0 or True:
                sp, lv = struct.unpack_from('<HH', d, k + 2)
                if 1 <= sp <= maxsp and 5 <= lv <= 100 and sp in allp and sp not in keep:
                    if sp not in memo:      # same species everywhere in this file set (repeat battles stay consistent)
                        if sp in legend: memo[sp] = rng.choice([x for x in legend if x != sp] or legend)
                        else:
                            c = [x for x in normal if abs(bst[x] - bst[sp]) <= bst[sp] * pct / 100.0 and x != sp]
                            memo[sp] = rng.choice(c or normal)
                    struct.pack_into('<H', d, k + 2, memo[sp]); hit = True; changed.append((i, sp, memo[sp], lv))
            k = bytes(d).find(opb, k + 1)
        if hit: files[i] = bytes(d)
    h.rom.put_narc(narc, files)
    nm = lambda x: h.sp.name.get(x, str(x))
    h.log('Static encounters [untested]: %d fixed battles changed (%d species)%s; overworld sprites stay the same'
          % (len(changed), len(memo), '' if include_story else ', story legendaries kept'))
    return ['%s Lv%d -> %s' % (nm(a), lv, nm(b)) for _, a, b, lv in changed]
