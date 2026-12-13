"""Pixel-art Pokemon sprites (PokeAPI sprite CDN), cached in ~/PokeHub/sprite_cache, with a built-in Poke Ball fallback."""
import os, urllib.request
from .paths import data_path

BASE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/"


def url(species, shiny=False): return BASE + ("shiny/" if shiny else "") + f"{int(species)}.png"
def cache_path(species, shiny=False): return os.path.join(data_path("sprite_cache"), f"{int(species)}{'s' if shiny else ''}.png")


def pokeball(size=40):
    from PIL import Image
    rows = ["....xxxxxx....", "..xxrrrrrrxx..", ".xrrrrrrrrrrx.", ".xrrrrrrrrrrx.", "xrrrrrrrrrrrrx", "xrrrrxxxxrrrrx", "xxxxxxwwxxxxxx",
            "xwwwwxxxxwwwwx", "xwwwwwwwwwwwwx", ".xwwwwwwwwwwx.", ".xwwwwwwwwwwx.", "..xxwwwwwwxx..", "....xxxxxx....", ".............."]
    col = {"x": (20, 20, 28, 255), "r": (230, 57, 70, 255), "w": (240, 240, 245, 255), ".": (0, 0, 0, 0)}
    im = Image.new("RGBA", (14, 14))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row): im.putpixel((x, y), col[ch])
    return im.resize((size, size), Image.NEAREST)


def crisp(im, size=40):
    from PIL import Image
    im = im.convert("RGBA"); box = im.getchannel("A").getbbox()
    if box: im = im.crop(box)
    k = max(1, min(size // max(1, im.width), size // max(1, im.height))) if max(im.size) <= size else 0
    im = im.resize((im.width * k, im.height * k), Image.NEAREST) if k else im.resize((max(1, im.width * size // max(im.size)), max(1, im.height * size // max(im.size))), Image.NEAREST)
    out = Image.new("RGBA", (size, size)); out.paste(im, ((size - im.width) // 2, (size - im.height) // 2)); return out


def get(species, shiny=False, size=40, online=True, fetch=None):
    """PIL image (blocking: call it from a background thread). Never raises."""
    from PIL import Image
    try:
        if not species or int(species) <= 0: return pokeball(size)
        p = cache_path(species, shiny)
        if not os.path.isfile(p):
            if not online or os.environ.get("POKEHUB_OFFLINE") == "1": return pokeball(size)
            data = (fetch or (lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "PokeHub"}), timeout=5).read()))(url(species, shiny))
            os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(data)
        return crisp(Image.open(p), size)
    except Exception:
        return pokeball(size)
