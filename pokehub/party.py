"""Read a player's party (species, level, HP, shiny) from Gen 3 / Gen 4-5 data. Every Pokemon is checksum-verified,
so wrong offsets simply give an empty party instead of garbage."""
import struct

ORDERS = ["ABCD", "ABDC", "ACBD", "ACDB", "ADBC", "ADCB", "BACD", "BADC", "BCAD", "BCDA", "BDAC", "BDCA",
          "CABD", "CADB", "CBAD", "CBDA", "CDAB", "CDBA", "DABC", "DACB", "DBAC", "DBCA", "DCAB", "DCBA"]
HOENN = ("Treecko Grovyle Sceptile Torchic Combusken Blaziken Mudkip Marshtomp Swampert Poochyena Mightyena Zigzagoon Linoone Wurmple Silcoon "
         "Beautifly Cascoon Dustox Lotad Lombre Ludicolo Seedot Nuzleaf Shiftry Nincada Ninjask Shedinja Taillow Swellow Shroomish Breloom Spinda "
         "Wingull Pelipper Surskit Masquerain Wailmer Wailord Skitty Delcatty Kecleon Baltoy Claydol Nosepass Torkoal Sableye Barboach Whiscash "
         "Luvdisc Corphish Crawdaunt Feebas Milotic Carvanha Sharpedo Trapinch Vibrava Flygon Makuhita Hariyama Electrike Manectric Numel Camerupt "
         "Spheal Sealeo Walrein Cacnea Cacturne Snorunt Glalie Lunatone Solrock Azurill Spoink Grumpig Plusle Minun Mawile Meditite Medicham Swablu "
         "Altaria Wynaut Duskull Dusclops Roselia Slakoth Vigoroth Slaking Gulpin Swalot Tropius Whismur Loudred Exploud Clamperl Huntail Gorebyss "
         "Absol Shuppet Banette Seviper Zangoose Relicanth Aron Lairon Aggron Castform Volbeat Illumise Lileep Cradily Anorith Armaldo Ralts Kirlia "
         "Gardevoir Bagon Shelgon Salamence Beldum Metang Metagross Regirock Regice Registeel Kyogre Groudon Rayquaza Latias Latios Jirachi Deoxys Chimecho").split()
_names = None


def names():
    global _names
    if _names is None:
        try:
            from ndsrand.species_data import SPECIES
            _names = [None] + [s[0] if s else None for s in SPECIES[1:]]
        except Exception: _names = [None]
    return _names


def name(nat):
    n = names(); return n[nat] if 0 < nat < len(n) and n[nat] else f"#{nat}"


def gen3_national(internal):
    if 1 <= internal <= 251: return internal
    if 277 <= internal < 277 + len(HOENN):
        n = names()
        try: return n.index(HOENN[internal - 277])
        except ValueError: return 0
    return 0


def _shiny(otid, pid): return ((otid & 0xFFFF) ^ (otid >> 16) ^ (pid >> 16) ^ (pid & 0xFFFF)) < 8


def gen3_mon(b):
    """100-byte Gen 3 party Pokemon -> dict or None."""
    if len(b) < 100: return None
    pid, otid = struct.unpack_from("<II", b); key = pid ^ otid
    if pid == 0 and otid == 0: return None
    words = [w ^ key for w in struct.unpack_from("<12I", b, 32)]; data = struct.pack("<12I", *words)
    if sum(struct.unpack("<24H", data)) & 0xFFFF != struct.unpack_from("<H", b, 28)[0]: return None
    g = ORDERS[pid % 24].index("A") * 12
    internal = struct.unpack_from("<H", data, g)[0]; nat = gen3_national(internal)
    if not nat: return None
    lv, hp, mhp = b[84], *struct.unpack_from("<HH", b, 86)
    return {"species": nat, "name": name(nat), "level": lv, "hp": hp, "maxhp": mhp, "shiny": _shiny(otid, pid), "egg": bool(b[19] & 4)}


def gen3_encode(species_internal, level, hp, maxhp, pid=0x12345678, otid=0x0000BEEF):
    """Builds a valid encrypted Gen 3 party Pokemon (used by tests)."""
    data = bytearray(48); g = ORDERS[pid % 24].index("A") * 12; struct.pack_into("<H", data, g, species_internal)
    b = bytearray(100); struct.pack_into("<II", b, 0, pid, otid); struct.pack_into("<H", b, 28, sum(struct.unpack("<24H", bytes(data))) & 0xFFFF)
    struct.pack_into("<12I", b, 32, *[w ^ (pid ^ otid) for w in struct.unpack("<12I", bytes(data))])
    b[84] = level; struct.pack_into("<HH", b, 86, hp, maxhp); return bytes(b)


def gen3_party(raw):
    out = []
    for i in range(6):
        m = gen3_mon(raw[i * 100:(i + 1) * 100])
        if m: out.append(m)
    return out


def gen3_save_party(path):
    """Party from a Gen 3 .sav (newest save slot, section 1)."""
    try: data = open(path, "rb").read()
    except OSError: return []
    if len(data) < 0x1C000: return []
    best = None
    for slot in (0, 0xE000):
        for s in range(14):
            off = slot + s * 0x1000; sid, idx = struct.unpack_from("<H", data, off + 0xFF4)[0], struct.unpack_from("<I", data, off + 0xFFC)[0]
            if sid == 1 and (best is None or idx > best[1]): best = (off, idx)
    if not best: return []
    for po in (0x234, 0x34):          # Ruby/Sapphire/Emerald, FireRed/LeafGreen
        cnt = struct.unpack_from("<I", data, best[0] + po)[0]
        if 1 <= cnt <= 6:
            p = gen3_party(data[best[0] + po + 4:best[0] + po + 4 + 600])
            if p: return p
    return []


def _lcg(data, seed):
    out = bytearray(len(data))
    for i in range(0, len(data) - 1, 2):
        seed = (0x41C64E6D * seed + 0x6073) & 0xFFFFFFFF
        struct.pack_into("<H", out, i, struct.unpack_from("<H", data, i)[0] ^ (seed >> 16))
    return bytes(out)


def gen45_mon(b, size):
    if len(b) < size: return None
    pid, flags, chk = struct.unpack_from("<IHH", b)
    if pid == 0 or flags & 0x4: return None
    blocks = _lcg(b[8:136], chk)
    if sum(struct.unpack("<64H", blocks)) & 0xFFFF != chk: return None
    order = ORDERS[((pid & 0x3E000) >> 13) % 24]; a = order.index("A") * 32; bb = order.index("B") * 32
    nat = struct.unpack_from("<H", blocks, a)[0]; otid = struct.unpack_from("<I", blocks, a + 0x0C)[0]
    if not 0 < nat <= 721: return None
    st = _lcg(b[136:size], pid); lv = st[4]; hp, mhp = struct.unpack_from("<HH", st, 6)
    if not (1 <= lv <= 100) or hp > mhp: return None
    return {"species": nat, "name": name(nat), "level": lv, "hp": hp, "maxhp": mhp, "shiny": _shiny(otid, pid),
            "egg": bool(struct.unpack_from("<I", blocks, bb + 0x10)[0] >> 30 & 1)}


def gen45_encode(nat, level, hp, maxhp, pid=0x00004000, otid=0x0000BEEF, size=236):
    blocks = bytearray(128); order = ORDERS[((pid & 0x3E000) >> 13) % 24]; a = order.index("A") * 32
    struct.pack_into("<HxxxxxxxxxxI", blocks, a, nat, otid); chk = sum(struct.unpack("<64H", bytes(blocks))) & 0xFFFF
    st = bytearray(size - 136); st[4] = level; struct.pack_into("<HH", st, 6, hp, maxhp)
    return struct.pack("<IHH", pid, 0, chk) + _lcg(bytes(blocks), chk) + _lcg(bytes(st), pid)


def gen45_save_party(path):
    """Finds the party in a Gen 4/5 save by scanning for 236/220-byte checksum-valid Pokemon in a row."""
    try: data = open(path, "rb").read()
    except OSError: return []
    def chain(off, size):
        out = []
        for i in range(6):
            n = gen45_mon(data[off + i * size:off + (i + 1) * size], size)
            if not n: break
            out.append(n)
        return out
    for off in range(4, min(len(data), 0x80000) - 220, 4):
        if data[off + 4:off + 6] != b"\0\0" or data[off:off + 4] == b"\0\0\0\0": continue
        best = max((chain(off, sz) for sz in (236, 220)), key=len)    # Gen 4 = 236 bytes, Gen 5 = 220
        if best: return best
    return []


def bdsp_party(parsed):
    """coop relay parse_party() -> same dict shape."""
    out = []
    for m in (parsed or {}).get("mons", []):
        if m: out.append({"species": m["species"], "name": name(m["species"]), "level": m["level"], "hp": m["hp"], "maxhp": m["maxhp"], "shiny": m["shiny"], "egg": m["egg"]})
    return out
