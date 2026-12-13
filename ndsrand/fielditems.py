"""Item finder randomizer: shuffle what the item balls on the ground give.
Every item ball runs a tiny script "SetVar A, item; SetVar A+1, count; jump common" collected in one script file.
Only ordinary items are moved; TMs, HMs, key items and the Master Ball stay where they are."""
import re, struct

FILES = {   # family -> (script narc, file hint, item var)
    'B2W2': ('a/0/5/6', 1240, 0x800C), 'BW': ('a/0/5/7', 864, 0x800C),
    'PT': ('fielddata/script/scr_seq.narc', 404, 0x8008), 'DP': ('fielddata/script/scr_seq_release.narc', 370, 0x8008),
}

def movable(item, gen):
    if 2 <= item <= 327: return not (137 <= item <= 148)          # not mail
    return gen == 5 and 537 <= item <= 590                           # Gen 5 held items, gems, wings, valuables

def _entries(d, var):
    pat = re.compile(re.escape(bytes([0x28, 0, var & 0xFF, 0x80])) + b'(..)' + re.escape(bytes([0x28, 0, (var + 1) & 0xFF, 0x80])) + b'(..)', re.S)
    return [(m.start() + 4, m.start() + 10) for m in pat.finditer(d)]

def randomize(h, fam, rng, gen):
    narc, hint, var = FILES[fam]
    files = list(h.rom.narc(narc).files)
    cand = [hint] + [i for i in range(len(files)) if i != hint]
    for i in cand:
        if i >= len(files): continue
        if len(_entries(bytes(files[i]), var)) >= 100: break
    else: raise RuntimeError('item ball script file not found')
    d = bytearray(files[i]); ents = _entries(bytes(d), var)
    vals = [(struct.unpack_from('<H', d, a)[0], struct.unpack_from('<H', d, b)[0]) for a, b in ents]
    idx = [k for k, (it, q) in enumerate(vals) if movable(it, gen) and 1 <= q <= 99]
    pool = [vals[k] for k in idx]; rng.shuffle(pool)
    for k, v in zip(idx, pool):
        a, b = ents[k]; struct.pack_into('<H', d, a, v[0]); struct.pack_into('<H', d, b, v[1])
    files[i] = bytes(d); h.rom.put_narc(narc, files)
    h.log('Items: %d of %d item balls shuffled (script file %d; TMs/HMs, key items and the Master Ball kept)' % (len(idx), len(vals), i))
    return []
