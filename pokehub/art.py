"""Game pictures: real NDS banner icons, GBA header info, cached libretro box art, custom pictures,
and good-looking rendered covers (per-game colors) so every game has art even offline."""
import hashlib, os, struct, sys, threading, urllib.parse, urllib.request
from .paths import data_path, load_json, save_json

THEMES = [  # keyword in title -> (top color, bottom color)
    ("brilliant diamond", ("#2f6bd8", "#0b1f4d")), ("shining pearl", ("#e889b8", "#5a1d3f")), ("diamond", ("#5b8ce0", "#14264f")),
    ("pearl", ("#e5a3c4", "#5e2a46")), ("platinum", ("#a7adb8", "#33363d")), ("heartgold", ("#e8b931", "#5b4209")),
    ("soulsilver", ("#b9c3d2", "#3a4250")), ("black 2", ("#3a4048", "#0c1a24")), ("white 2", ("#e6e0cf", "#8a6a2a")),
    ("black", ("#3b3b3b", "#0d0d0d")), ("white", ("#ededed", "#7a7a7a")), ("emerald", ("#2fb36a", "#0b3f22")),
    ("firered", ("#e2432f", "#5c0f08")), ("fire red", ("#e2432f", "#5c0f08")), ("leafgreen", ("#58c447", "#164d10")),
    ("leaf green", ("#58c447", "#164d10")), ("ruby", ("#d7263d", "#4c0712")), ("sapphire", ("#2457c5", "#0a1a45")),
    ("sword", ("#1aa7e0", "#0a3550")), ("shield", ("#e0245e", "#4a0a20")), ("scarlet", ("#f05a28", "#5a1505")),
    ("violet", ("#8b4fd8", "#2a0f50")), ("arceus", ("#c9a86a", "#3b2f18")), ("pikachu", ("#f5c518", "#5f4a00")),
    ("eevee", ("#c98a4b", "#4a2c10"))]
PLATFORM = {"switch": ("NINTENDO SWITCH", "#e63946", ("#3a2030", "#120c14")), "ds": ("NINTENDO DS", "#14b8a6", ("#123a3a", "#081616")),
            "gba": ("GAME BOY ADVANCE", "#8b5cf6", ("#2c2150", "#0f0b1e"))}
LIBRETRO = {"ds": "Nintendo_-_Nintendo_DS", "gba": "Nintendo_-_Game_Boy_Advance"}
NDS_NAMES = {"IRE": "Pokemon - Black Version 2", "IRD": "Pokemon - White Version 2", "IRB": "Pokemon - Black Version",
             "IRA": "Pokemon - White Version", "IPK": "Pokemon - HeartGold Version", "IPG": "Pokemon - SoulSilver Version",
             "CPU": "Pokemon - Platinum Version", "ADA": "Pokemon - Diamond Version", "APA": "Pokemon - Pearl Version"}


def theme(title, platform):
    t = (title or "").lower()
    for k, c in THEMES:
        if k in t: return c
    return PLATFORM.get(platform, PLATFORM["switch"])[2]


def nds_icon(path):
    """The real 32x32 icon embedded in a .nds ROM (banner: 4bpp tiles at +0x20, BGR555 palette at +0x220)."""
    if not os.path.isfile(path) or os.path.getsize(path) < 0x200: return None
    from PIL import Image
    with open(path, "rb") as f:
        f.seek(0x68); off = struct.unpack("<I", f.read(4))[0]
        if not off: return None
        f.seek(off); b = f.read(0x240)
    if len(b) < 0x240: return None
    pal = []
    for i in range(16):
        c = struct.unpack_from("<H", b, 0x220 + i * 2)[0]
        pal.append(((c & 31) * 255 // 31, ((c >> 5) & 31) * 255 // 31, ((c >> 10) & 31) * 255 // 31, 0 if i == 0 else 255))
    img = Image.new("RGBA", (32, 32))
    px = img.load()
    for t in range(16):
        tx, ty = (t % 4) * 8, (t // 4) * 8
        for i in range(32):
            v = b[0x20 + t * 32 + i]
            for n, idx in enumerate((v & 15, v >> 4)):
                p = i * 2 + n; px[tx + p % 8, ty + p // 8] = pal[idx]
    return img


def nds_code(path):
    with open(path, "rb") as f: f.seek(0x0C); return f.read(4).decode("ascii", "replace")


def _font(size, bold=True):
    from PIL import ImageFont
    names = (["segoeuib.ttf", "arialbd.ttf"] if bold else ["segoeui.ttf", "arial.ttf"]) + \
            ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for n in names:
        try: return ImageFont.truetype(n, size)
        except OSError: continue
    try: return ImageFont.load_default(size)
    except TypeError: return ImageFont.load_default()


def _hex(c): return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _wrap(draw, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines[:3]


def render_cover(title, platform, icon=None, size=(220, 220)):
    from PIL import Image, ImageDraw
    W, H = size; top, bot = (_hex(c) for c in theme(title, platform))
    img = Image.new("RGB", size); d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / max(1, H - 1); d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - k) + bot[i] * k) for i in range(3)))
    label, accent, _ = PLATFORM.get(platform, PLATFORM["switch"])
    d.rectangle([0, 0, W, 26], fill=_hex(accent)); f = _font(12)
    d.text((10, 13), label, font=f, fill="white", anchor="lm")
    if icon is not None:
        s = 96 if H >= 200 else 64; ic = icon.resize((s, s), Image.NEAREST)
        x, y = (W - s) // 2, 42
        d.rounded_rectangle([x - 8, y - 8, x + s + 8, y + s + 8], radius=14, fill=(255, 255, 255, 40) if False else tuple(min(255, c + 30) for c in top))
        img.paste(ic, (x, y), ic)
    else:
        # cartridge-style emblem
        cx, cy, r = W // 2, 90, 44
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255), width=5)
        d.line([cx - r, cy, cx + r, cy], fill=(255, 255, 255), width=5)
        d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(255, 255, 255))
    name = (title or "").replace("Pokemon - ", "").replace("Pokemon ", "")
    f2 = _font(18 if len(name) < 18 else 15); lines = _wrap(d, name, f2, W - 20)
    y = H - 14 - 22 * len(lines)
    d.text((10, y - 6), "POKEMON" if "pokemon" in (title or "").lower() else "", font=_font(10), fill=(255, 255, 255))
    for ln in lines: d.text((10, y + 4), ln, font=f2, fill="white"); y += 22
    return img


def cache_dir(): return data_path("art_cache")


def key(path): return hashlib.sha1(os.path.abspath(path).lower().encode()).hexdigest()[:16]


def custom_map(): return load_json(data_path("custom_art.json"), {})


def set_custom(path, image_path):
    m = custom_map(); m[os.path.abspath(path)] = image_path; save_json(data_path("custom_art.json"), m)


def boxart_candidates(game):
    stem = os.path.splitext(os.path.basename(game["path"]))[0]
    names = [stem]
    base = None
    try:
        if game["platform"] == "ds": base = NDS_NAMES.get(nds_code(game["path"])[:3])
        elif game["platform"] == "gba":
            from .gba import read_header, KNOWN_NAMES
            base = KNOWN_NAMES.get(read_header(game["path"])["code"])
    except OSError: pass
    if base: names += [f"{base} (USA, Europe)", f"{base} (USA)", f"{base} (Europe)", f"{base} (USA, Europe) (NDSi Enhanced)"]
    return [n.replace("&", "_") for n in names]


def fetch_boxart(game, timeout=8):
    """Download libretro box art into the cache (returns path or None). Call from a background thread."""
    repo = LIBRETRO.get(game["platform"])
    if not repo: return None
    dest = os.path.join(cache_dir(), key(game["path"]) + "_box.png")
    if os.path.exists(dest): return dest
    for n in boxart_candidates(game):
        url = f"https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/Named_Boxarts/{urllib.parse.quote(n)}.png"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PokeHub"}), timeout=timeout) as r:
                data = r.read()
            if data[:8] == b"\x89PNG\r\n\x1a\n":
                with open(dest, "wb") as f: f.write(data)
                return dest
        except Exception: continue
    return None


def cover(game, size=(220, 220)):
    """Best picture available right now (never touches the network): custom > cached box art > rendered cover (with NDS icon)."""
    from PIL import Image, ImageOps
    for p in (custom_map().get(os.path.abspath(game["path"])), os.path.join(cache_dir(), key(game["path"]) + "_box.png")):
        if p and os.path.isfile(p):
            try: return ImageOps.fit(Image.open(p).convert("RGB"), size, Image.LANCZOS)
            except Exception:                                   # 0-byte / HTML / truncated cache file: drop it so it re-downloads cleanly
                if p.startswith(cache_dir()):
                    try: os.remove(p)
                    except OSError: pass
    icon = None
    if game["platform"] == "ds":
        try: icon = nds_icon(game["path"])
        except Exception: icon = None
    return render_cover(game["title"], game["platform"], icon, size)
