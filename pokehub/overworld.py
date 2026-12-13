"""Live overworld co-op bridge: the emulator Lua script writes me.txt, PokeHub relays it and writes partner.txt."""
import os, re
from .paths import data_path

LINE = re.compile(r"^(\w{4}) (-?\d+) (-?\d+) (-?\d+) (-?\d+) (\d+)(?: (\d+))?$")


def bridge_dir():
    d = data_path("coop_bridge"); os.makedirs(d, exist_ok=True); return d


def parse(text):
    """me.txt -> {"code","group","num","x","y","face","party_hex"} or None."""
    lines = (text or "").splitlines()
    if not lines: return None
    m = LINE.match(lines[0].strip())
    if not m: return None
    code, g, n, x, y, face = m.group(1), *map(int, m.group(2, 3, 4, 5, 6))
    hexs = lines[1].strip() if len(lines) > 1 else ""
    pos = None if x < 0 or y < 0 or g < 0 else {"group": g, "num": n, "x": x, "y": y, "face": face}
    return {"code": code, "pos": pos, "party_hex": hexs if re.fullmatch(r"[0-9a-f]{1200}", hexs) else ""}


class Bridge:
    def __init__(self, folder=None): self.dir = folder or bridge_dir(); os.makedirs(self.dir, exist_ok=True)

    def read(self):
        try:
            with open(os.path.join(self.dir, "me.txt"), encoding="ascii", errors="ignore") as f: return parse(f.read())
        except OSError: return None

    def write_partner(self, name, pos):
        p = os.path.join(self.dir, "partner.txt")
        try:
            if not pos:
                if os.path.exists(p): os.remove(p)
                return
            with open(p, "w") as f: f.write(f"{re.sub(r'\s+', '_', name)[:16]} {pos['group']} {pos['x']} {pos['y']}\n")
        except OSError: pass


def template(name):
    with open(os.path.join(os.path.dirname(__file__), "coop", name), encoding="utf-8") as f: return f.read()


def install_script(name, folder=None, bridge=None):
    """Writes the ready-to-load Lua script (bridge folder filled in) to ~/PokeHub/coop_scripts and returns its path."""
    folder = folder or data_path("coop_scripts"); os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, name)
    with open(out, "w", encoding="utf-8") as f: f.write(template(name).replace("%BRIDGE%", (bridge or bridge_dir()).replace("\\", "/")))
    return out


def same_map(a, b): return bool(a and b and a["group"] == b["group"] and a.get("num") == b.get("num"))
