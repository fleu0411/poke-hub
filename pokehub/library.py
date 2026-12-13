"""Game library: scans folders for Switch (.nsp/.xci) and DS (.nds) games, keeps favorites + playtime in ~/PokeHub/library.json."""
import os, re, time
from .paths import data_path, load_json, save_json, BD_TID, SP_TID

SWITCH_EXT = {".nsp", ".xci"}
DS_EXT = {".nds"}
GBA_EXT = {".gba"}
PLATFORMS = [("switch", "Nintendo Switch"), ("ds", "Nintendo DS"), ("gba", "Game Boy Advance")]
KNOWN_TITLES = {BD_TID.upper(): "Pokemon Brilliant Diamond", SP_TID.upper(): "Pokemon Shining Pearl",
                "0100ABF008968000": "Pokemon Sword", "01008DB008C2C000": "Pokemon Shield",
                "0100A3D008C5C000": "Pokemon Scarlet", "01008F6008C5E000": "Pokemon Violet",
                "01001F5010DFA000": "Pokemon Legends: Arceus", "010003F003A34000": "Pokemon: Let's Go, Pikachu!",
                "0100187003A36000": "Pokemon: Let's Go, Eevee!"}
SKIP_DIRS = {"save_backups", "windows", "program files", "program files (x86)", "appdata", "$recycle.bin", "node_modules", ".git"}


def auto_folders():
    h = os.path.expanduser("~")
    c = [os.path.join(h, d) for d in ("Downloads", "Desktop", "Games", "ROMs", "Roms", "Documents", os.path.join("Documents", "ROMs"))]
    return [d for d in c if os.path.isdir(d)]


def platform_of(path):
    ext = os.path.splitext(path)[1].lower()
    return "switch" if ext in SWITCH_EXT else "ds" if ext in DS_EXT else "gba" if ext in GBA_EXT else None


def title_id_of(path):
    m = re.search(r"[\[(]([0-9A-Fa-f]{16})[\])]", os.path.basename(path))
    if m: return m.group(1).upper()
    low = os.path.basename(path).lower()
    if "brilliant" in low and "diamond" in low: return BD_TID.upper()
    if "shining" in low and "pearl" in low: return SP_TID.upper()
    return ""


def clean_title(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}", " ", stem)
    t = re.sub(r"[_.]+", " ", t)
    t = re.sub(r"\b(v\d+(\s?\d+)*|nsp|xci|nds|gba|update|base|dlc|nsw|switch|usa|eur|en)\b", " ", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" -")
    t = re.sub(r"(?i)pok[eé]mon", "Pokemon", t)
    tid = title_id_of(path)
    if tid in KNOWN_TITLES and (not t or len(t) < 4 or "pokemon" not in t.lower()): t = KNOWN_TITLES[tid]
    return t or stem


def scan_folder(folder, max_depth=4):
    out = []
    folder = os.path.abspath(folder)
    base_depth = folder.rstrip(os.sep).count(os.sep)
    for root, dirs, files in os.walk(folder):
        if root.count(os.sep) - base_depth >= max_depth: dirs[:] = []
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS and not d.startswith(".")]
        for fn in files:
            if platform_of(fn): out.append(os.path.join(root, fn))
    return sorted(out)


class Library:
    def __init__(self, path=None):
        self.path = path or data_path("library.json")
        d = load_json(self.path, {})
        self.folders = d.get("folders", []); self.games = d.get("games", {})

    def save(self):
        save_json(self.path, {"folders": self.folders, "games": self.games})

    def add_game(self, path):
        path = os.path.abspath(path)
        if path in self.games or not platform_of(path): return False
        title = clean_title(path)
        if platform_of(path) == "gba":
            try:
                from .gba import read_header
                h = read_header(path)
                if h["supported"] and len(title) < 4: title = h["name"]
            except OSError: pass
        self.games[path] = {"path": path, "title": title, "platform": platform_of(path), "title_id": title_id_of(path),
                            "favorite": False, "playtime": 0, "last_played": None, "added": time.time()}
        return True

    def add_folder(self, folder):
        folder = os.path.abspath(folder)
        if folder not in self.folders: self.folders.append(folder)
        n = sum(self.add_game(p) for p in scan_folder(folder))
        self.save(); return n

    def rescan(self):
        n = 0
        for f in list(self.folders):
            if os.path.isdir(f): n += sum(self.add_game(p) for p in scan_folder(f))
        for p in [p for p in self.games if not os.path.exists(p)]: del self.games[p]
        self.save(); return n

    def auto_find(self, folders=None):
        n = 0
        for f in (folders if folders is not None else auto_folders()):
            games = scan_folder(f)
            if games:
                if f not in self.folders: self.folders.append(f)
                n += sum(self.add_game(p) for p in games)
        self.save(); return n

    def list(self, query="", favorites_only=False, platform=None):
        q = query.lower().strip()
        g = [x for x in self.games.values() if (not q or q in x["title"].lower() or q in os.path.basename(x["path"]).lower())
             and (not favorites_only or x["favorite"]) and (not platform or x["platform"] == platform)]
        return sorted(g, key=lambda x: (not x["favorite"], -(x["last_played"] or 0), x["title"].lower()))

    def toggle_favorite(self, path):
        g = self.games[path]; g["favorite"] = not g["favorite"]; self.save(); return g["favorite"]

    def record_play(self, path, seconds, when=None):
        g = self.games.get(path)
        if not g: return
        g["playtime"] = int(g.get("playtime", 0) + max(0, seconds)); g["last_played"] = when or time.time(); self.save()


def fmt_playtime(sec):
    sec = int(sec or 0)
    if sec < 60: return "-" if sec == 0 else "<1m"
    h, m = divmod(sec // 60, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def fmt_when(ts):
    if not ts: return "Never"
    return time.strftime("%b %d, %I:%M %p", time.localtime(ts)).replace(" 0", " ")


def sections(games):
    """[(platform, label, [games])] in Switch, DS, GBA order - only platforms that have games."""
    return [(p, label, [g for g in games if g["platform"] == p]) for p, label in PLATFORMS if any(g["platform"] == p for g in games)]
