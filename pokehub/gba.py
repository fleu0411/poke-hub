"""Game Boy Advance support: ROM header parsing + a native Gen 3 Pokemon randomizer.
Tables are FOUND by validated byte signatures (not guessed offsets), and every patch is checked first.
The original .gba is never modified - output is '<game> [Random <seed>].gba' next to it."""
import os, random, re, struct

SUPPORTED = {"BPRE": "Pokemon FireRed (USA)", "BPGE": "Pokemon LeafGreen (USA)", "BPEE": "Pokemon Emerald (USA)",
             "AXVE": "Pokemon Ruby (USA)", "AXPE": "Pokemon Sapphire (USA)"}
KNOWN_NAMES = {"BPRE": "Pokemon - FireRed Version", "BPGE": "Pokemon - LeafGreen Version", "BPEE": "Pokemon - Emerald Version",
               "AXVE": "Pokemon - Ruby Version", "AXPE": "Pokemon - Sapphire Version"}
STAT_SIZE = 28
BULBASAUR = bytes([45, 49, 49, 45, 65, 65, 12, 3, 45, 64])
IVYSAUR = bytes([60, 62, 63, 60, 80, 80, 12, 3])
UNUSED = set(range(252, 277))           # internal "?" slots between Celebi and Treecko
LEGENDS = {144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251} | set(range(401, 411))
MAX_SPECIES = 411
TYPES = [t for t in range(18) if t != 9]  # 9 = ??? type
BAD_ABILITIES = {25}                    # Wonder Guard
OPTIONS = [  # key, type, default, label, help, group, choices
    ("wild", "bool", True, "Randomize wild Pokemon", "Grass, caves, surfing, fishing and Rock Smash", "Wild Encounters", None),
    ("wild_mode", "str", "area", "Wild mode", "area = each species in an area becomes another one (1-to-1); global = every slot is fully random", "Wild Encounters", ["area", "global"]),
    ("wild_no_legendaries", "bool", True, "No legendaries in the wild", "", "Wild Encounters", None),
    ("wild_level_pct", "int", 0, "Wild level change %", "-50 to +100", "Wild Encounters", None),
    ("stats_mode", "str", "off", "Base stats", "shuffle = same total, new spread; random = +/- the range below", "Pokemon Attributes", ["off", "shuffle", "random"]),
    ("stats_pct", "int", 25, "Base stats random range %", "", "Pokemon Attributes", None),
    ("random_types", "bool", False, "Random types", "", "Pokemon Attributes", None),
    ("random_abilities", "bool", False, "Random abilities", "Wonder Guard is never handed out", "Pokemon Attributes", None),
    ("trade_evos", "bool", True, "Trade evolutions happen at level 37", "Kadabra, Machoke, Graveler, Haunter, Onix... evolve without trading", "Pokemon Attributes", None),
    ("catch_mult", "int", 1, "Catch rate multiplier", "1 = normal, 2 = twice as easy (max 255)", "Pokemon Attributes", None),
    ("exp_mult", "int", 1, "EXP multiplier", "Base EXP yield x N (max 255)", "Quality of Life & Misc", None),
    ("spoiler_log", "bool", True, "Write a spoiler log", "", "Quality of Life & Misc", None),
]
DEFAULTS = {k: d for k, _t, d, *_ in OPTIONS}
PRESETS = {"Standard": {}, "Casual": {"catch_mult": 2, "exp_mult": 2, "wild_level_pct": -10},
           "Hardcore": {"wild_level_pct": 20, "catch_mult": 1}, "Chaos": {"wild_mode": "global", "wild_no_legendaries": False, "stats_mode": "random",
           "random_types": True, "random_abilities": True}}


def header(data):
    title = data[0xA0:0xAC].split(b"\0")[0].decode("ascii", "replace").strip()
    code = data[0xAC:0xB0].decode("ascii", "replace")
    chk = (-sum(data[0xA0:0xBD]) - 0x19) & 0xFF
    return {"title": title, "code": code, "version": data[0xBC] if len(data) > 0xBC else 0,
            "header_ok": len(data) > 0xBD and chk == data[0xBD], "supported": code in SUPPORTED, "name": SUPPORTED.get(code)}


def read_header(path):
    with open(path, "rb") as f: return header(f.read(0xC0))


def fix_header_checksum(data):
    data[0xBD] = (-sum(data[0xA0:0xBD]) - 0x19) & 0xFF


def find_stats(rom):
    i = rom.find(BULBASAUR)
    while i != -1:
        if rom[i + STAT_SIZE:i + STAT_SIZE + 8] == IVYSAUR: return i - STAT_SIZE
        i = rom.find(BULBASAUR, i + 1)
    raise ValueError("base stats table not found - is this an unmodified Gen 3 Pokemon ROM?")


def find_evolutions(rom):
    sig = bytes([4, 0, 16, 0, 2, 0, 0, 0]) + bytes(32)
    i = rom.find(sig)
    while i != -1:
        if rom[i + 40:i + 46] == bytes([4, 0, 32, 0, 3, 0]): return i - 40
        i = rom.find(sig, i + 1)
    return None


def _ptr(rom, v):
    return v - 0x08000000 if 0x08000000 <= v < 0x08000000 + len(rom) else None


def _slots_ok(rom, off, n):
    if off is None or off + 4 * n > len(rom): return False
    for k in range(n):
        lo, hi, sp = struct.unpack_from("<BBH", rom, off + 4 * k)
        if not (1 <= lo <= hi <= 100 and 1 <= sp <= MAX_SPECIES): return False
    return True


def _info_ok(rom, ptr, n):
    off = _ptr(rom, ptr)
    if off is None or off + 8 > len(rom): return None
    rate = rom[off]
    if not 1 <= rate <= 100 or rom[off + 1:off + 4] != b"\0\0\0": return None
    s = _ptr(rom, struct.unpack_from("<I", rom, off + 4)[0])
    return s if _slots_ok(rom, s, n) else None


SLOTS = (12, 5, 5, 10)   # land, water, rock smash, fishing


def find_wild(rom):
    """Return a list of slot-array offsets [(offset, count)] from the wild encounter header table."""
    pat = re.compile(rb"(?s)..\x00\x00(?:...[\x08\x09]|\x00\x00\x00\x00){4}")
    best = []
    for m in pat.finditer(rom):
        p = m.start()
        if p % 4: continue
        run, q = [], p
        while q + 20 <= len(rom):
            ptrs = struct.unpack_from("<4I", rom, q + 4)
            if rom[q] == 0xFF: break
            got = []
            for v, n in zip(ptrs, SLOTS):
                if v == 0: continue
                s = _info_ok(rom, v, n)
                if s is None: got = None; break
                got.append((s, n))
            if not got: break
            run += got; q += 20
        if len(run) > len(best): best = run
        if len(best) >= 60: break
    if len(best) < 30: raise ValueError("wild encounter table not found")
    return sorted(set(best))


def randomize(data, opts, log=print):
    rom = bytearray(data)
    h = header(rom)
    if not h["header_ok"]: raise ValueError("ROM header checksum is wrong - the file looks damaged or already edited.")
    if not h["supported"]: raise ValueError(f"Game code {h['code']} isn't supported. Supported: " + ", ".join(SUPPORTED.values()))
    o = dict(DEFAULTS); o.update(opts or {})
    seed = int(o.get("seed") or random.SystemRandom().randrange(1, 10 ** 9))
    R = lambda tag: random.Random(f"{seed}-{tag}")
    log(f"Detected: {h['name']}  (seed {seed})")
    st = find_stats(rom)
    species = [s for s in range(1, MAX_SPECIES + 1) if s not in UNUSED and rom[st + s * STAT_SIZE] > 0]
    changes = []
    if o["wild"]:
        r = R("wild"); pool = [s for s in species if not (o["wild_no_legendaries"] and s in LEGENDS)]
        tables = find_wild(rom); n = 0
        for off, cnt in tables:
            area = {}
            for k in range(cnt):
                p = off + 4 * k; lo, hi, sp = struct.unpack_from("<BBH", rom, p)
                new = area.setdefault(sp, r.choice(pool)) if o["wild_mode"] == "area" else r.choice(pool)
                f = 1 + max(-50, min(100, int(o["wild_level_pct"]))) / 100
                lo2, hi2 = max(1, min(100, round(lo * f))), max(1, min(100, round(hi * f)))
                struct.pack_into("<BBH", rom, p, lo2, max(lo2, hi2), new); n += 1
        changes.append(f"Wild Pokemon: {n} slots in {len(tables)} tables ({o['wild_mode']})")
    r = R("stats")
    for s in species:
        b = st + s * STAT_SIZE
        if o["stats_mode"] == "shuffle":
            v = list(rom[b:b + 6]); hp = v[0]; rest = v[1:]; r.shuffle(rest); rom[b:b + 6] = bytes([hp] + rest)
        elif o["stats_mode"] == "random":
            pct = max(0, min(100, int(o["stats_pct"]))) / 100
            rom[b:b + 6] = bytes(max(1, min(255, round(x * (1 + r.uniform(-pct, pct))))) for x in rom[b:b + 6])
        if o["random_types"]:
            t1 = r.choice(TYPES); t2 = r.choice(TYPES) if r.random() < 0.5 else t1; rom[b + 6], rom[b + 7] = t1, t2
        if o["catch_mult"] and int(o["catch_mult"]) > 1: rom[b + 8] = min(255, rom[b + 8] * int(o["catch_mult"]))
        if o["exp_mult"] and int(o["exp_mult"]) > 1: rom[b + 9] = min(255, rom[b + 9] * int(o["exp_mult"]))
        if o["random_abilities"]:
            pick = lambda: r.choice([a for a in range(1, 77) if a not in BAD_ABILITIES])
            rom[b + 22] = pick(); rom[b + 23] = pick() if rom[b + 23] else 0
    for k, label in (("stats_mode", "Base stats"), ("random_types", "Types"), ("random_abilities", "Abilities"), ("catch_mult", "Catch rate x"), ("exp_mult", "EXP x")):
        if o[k] and o[k] not in ("off", 1): changes.append(f"{label}: {o[k]}")
    if o["trade_evos"]:
        ev = find_evolutions(rom); n = 0
        if ev is None: log("Note: evolution table not found - trade evolutions left alone")
        else:
            for s in species:
                for e in range(5):
                    p = ev + s * 40 + e * 8; method, param, target = struct.unpack_from("<HHH", rom, p)
                    if method in (5, 6) and 1 <= target <= MAX_SPECIES:
                        struct.pack_into("<HH", rom, p, 4, 37); n += 1
            changes.append(f"Trade evolutions -> level 37: {n}")
    for c in changes: log(c)
    return bytes(rom), {"seed": seed, "game": h["name"], "changes": changes}


def output_path(rom_path, seed, out_dir=None):
    stem = os.path.splitext(os.path.basename(rom_path))[0]
    return os.path.join(out_dir or os.path.dirname(os.path.abspath(rom_path)), f"{stem} [Random {seed}].gba")


def run(rom_path, opts, out_dir=None, log=print):
    with open(rom_path, "rb") as f: data = f.read()
    res, summary = randomize(data, opts, log)
    out = output_path(rom_path, summary["seed"], out_dir)
    with open(out, "wb") as f: f.write(res)
    if (opts or {}).get("spoiler_log", True):
        with open(out + ".log.txt", "w", encoding="utf-8") as f:
            f.write(f"PokeHub GBA Randomizer\nGame: {summary['game']}\nSeed: {summary['seed']}\n\n" + "\n".join(summary["changes"]) + "\n")
    log(f"Saved {out}")
    return out, summary
