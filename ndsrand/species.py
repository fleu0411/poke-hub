"""Map a ROM's internal species IDs to National Dex numbers using the ROM's own species-name table."""
import unicodedata
from .species_data import SPECIES

ULTRA_BEASTS = {793, 794, 795, 796, 797, 798, 799, 803, 804, 805, 806}

def norm(s):
    s = s.replace('\u246e', 'f').replace('\u246d', 'm').replace('\u2640', 'f').replace('\u2642', 'm').replace('♀', 'f').replace('♂', 'm')
    s = unicodedata.normalize('NFKD', s)
    return ''.join(c for c in s.lower() if c.isalnum())

NAT_BY_NORM = {norm(t[0]): i for i, t in enumerate(SPECIES) if t}

class SpeciesInfo:
    """id -> (national, name, gen, legendary, bst, types) for every valid internal species id."""
    def __init__(self):
        self.ids = []          # sorted valid internal ids
        self.nat = {}
        self.name = {}
        self.bst = {}
        self.types = {}
    def gen(self, i): return SPECIES[self.nat[i]][1]
    def legendary(self, i):
        n = self.nat[i]; t = SPECIES[n]
        return bool(t[2] or t[3] or n in ULTRA_BEASTS)
    def by_name(self, text):
        text = text.strip()
        if text.isdigit():
            n = int(text)
            for i in self.ids:
                if self.nat[i] == n: return i
            return None
        k = norm(text)
        for i in self.ids:
            if k in (norm(self.name[i]), norm(SPECIES[self.nat[i]][0])): return i
        return None

def _subseq(a, b):
    it = iter(b)
    return all(c in it for c in a)

def build(names, personal, type_names, max_nat_fallback):
    """names: list of species names indexed by internal id; personal: list of personal entries (bytes)."""
    info = SpeciesInfo()
    seen = set()
    for i, nm in enumerate(names):
        if i == 0 or i >= len(personal): continue
        n = NAT_BY_NORM.get(norm(nm))
        p = personal[i]
        if n is None or n in seen or len(p) < 8 or sum(p[:6]) == 0: continue
        seen.add(n)
        info.ids.append(i); info.nat[i] = n; info.name[i] = nm
        info.bst[i] = sum(p[:6]); info.types[i] = (p[6], p[7])
    # second pass: names truncated to the game's 10-character limit (e.g. "Fletchindr", "IronBouldr")
    for i, nm in enumerate(names):
        if i == 0 or i >= len(personal) or i in info.nat: continue
        p = personal[i]; k = norm(nm)
        if len(p) < 8 or sum(p[:6]) == 0 or len(nm) < 8 or not k: continue
        cands = [n for kk, n in NAT_BY_NORM.items() if n not in seen and kk[0] == k[0] and len(kk) > len(k) and _subseq(k, kk)]
        if not cands: continue
        n = min(cands, key=lambda n: len(norm(SPECIES[n][0])))
        seen.add(n); info.nat[i] = n; info.name[i] = nm
        info.bst[i] = sum(p[:6]); info.types[i] = (p[6], p[7])
    info.ids = sorted(info.nat)
    if len(info.ids) < 100:
        # non-English or unknown text: assume internal id == national dex for the base game's range
        info = SpeciesInfo()
        for i in range(1, min(max_nat_fallback, len(personal) - 1) + 1):
            p = personal[i]
            info.ids.append(i); info.nat[i] = i; info.name[i] = names[i] if i < len(names) else SPECIES[i][0]
            info.bst[i] = sum(p[:6]); info.types[i] = (p[6], p[7])
    return info

def runs(ids):
    """Contiguous runs [(lo, hi), ...] of a sorted id list."""
    out = []
    for i in ids:
        if out and i == out[-1][1] + 1: out[-1][1] = i
        else: out.append([i, i])
    return [tuple(r) for r in out]
