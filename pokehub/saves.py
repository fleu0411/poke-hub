"""Save backups + named save slots.
Switch: finds the game's save folder inside Ryujinx (bis/user/save/<id>) via Ryujinx's save index (imkvdb.arc).
DS: <rom>.sav / <rom>.dsv next to the ROM, plus DeSmuME's Battery folder.
Every restore / slot switch backs up the current save FIRST, so nothing is ever lost."""
import hashlib, os, re, shutil, struct, time
from .paths import data_path, load_json, save_json, ryujinx_data_dir

KEEP_AUTO = 40


def parse_imkvdb(blob):
    """Yield (program_id, save_data_id, save_type) for each entry of Ryujinx's imkvdb.arc."""
    i = blob.find(b"IMEN")
    while i != -1 and i + 12 <= len(blob):
        ks, vs = struct.unpack_from("<II", blob, i + 4)
        key = blob[i + 12:i + 12 + ks]; val = blob[i + 12 + ks:i + 12 + ks + vs]
        if len(key) >= 0x21 and len(val) >= 8:
            yield struct.unpack_from("<Q", key, 0)[0], struct.unpack_from("<Q", val, 0)[0], key[0x20]
        i = blob.find(b"IMEN", i + 12 + ks + vs)


def ryujinx_save_dirs(data_dir, title_id):
    if not title_id: return []
    tid = int(title_id, 16)
    idx = os.path.join(data_dir, "bis", "system", "save", "8000000000000000", "0", "imkvdb.arc")
    try:
        with open(idx, "rb") as f: blob = f.read()
    except OSError:
        return []
    out = []
    for pid, sid, _t in parse_imkvdb(blob):
        d = os.path.join(data_dir, "bis", "user", "save", f"{sid:016x}")
        if pid == tid and os.path.isdir(d) and d not in out: out.append(d)
    return out


def ds_save_files(rom_path, settings=None):
    stem = os.path.splitext(rom_path)[0]
    c = [stem + ".sav", stem + ".dsv", stem + ".nds.sav"]
    des = (settings or {}).get("desmume_exe")
    if des: c.append(os.path.join(os.path.dirname(des), "Battery", os.path.basename(stem) + ".dsv"))
    return [p for p in c if os.path.isfile(p)]


def gba_save_files(rom_path):
    stem = os.path.splitext(rom_path)[0]
    return [p for p in (stem + ".sav", stem + ".srm") if os.path.isfile(p)]


def save_sources(game, settings=None):
    if game["platform"] == "switch": return ryujinx_save_dirs(ryujinx_data_dir(settings), game.get("title_id"))
    if game["platform"] == "gba": return gba_save_files(game["path"])
    return ds_save_files(game["path"], settings)


def game_key(game):
    safe = re.sub(r"[^A-Za-z0-9]+", "_", game["title"]).strip("_")[:40] or "game"
    return f"{safe}_{hashlib.sha1(game['path'].lower().encode()).hexdigest()[:8]}"


def _copy(src, dst):
    if os.path.isdir(src): shutil.copytree(src, dst)
    else: os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)


def _size(p):
    if os.path.isfile(p): return os.path.getsize(p)
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs)


class SaveManager:
    def __init__(self, settings=None, root=None):
        self.settings = settings if settings is not None else {}
        self.root = root or data_path("save_backups")

    def game_dir(self, game): return os.path.join(self.root, game_key(game))

    def _store(self, game, dest):
        srcs = save_sources(game, self.settings)
        if not srcs: return None
        os.makedirs(dest, exist_ok=True)
        man = []
        for n, s in enumerate(srcs):
            name = f"{n}_{os.path.basename(s.rstrip(os.sep))}"
            _copy(s, os.path.join(dest, name)); man.append({"src": s, "name": name, "dir": os.path.isdir(s)})
        save_json(os.path.join(dest, "manifest.json"), {"sources": man, "time": time.time(), "title": game["title"]})
        return dest

    def _apply(self, src_dir):
        man = load_json(os.path.join(src_dir, "manifest.json"), {}).get("sources", [])
        for m in man:
            if os.path.isdir(m["src"]): shutil.rmtree(m["src"])
            elif os.path.exists(m["src"]): os.remove(m["src"])
            _copy(os.path.join(src_dir, m["name"]), m["src"])
        return len(man)

    def snapshot(self, game, reason="manual"):
        stamp = time.strftime("%Y-%m-%d_%H-%M-%S") + f"_{int(time.time() * 1000) % 1000:03d}"
        dest = os.path.join(self.game_dir(game), "backups", f"{stamp}_{reason}"); n = 1
        while os.path.exists(dest): dest = os.path.join(self.game_dir(game), "backups", f"{stamp}{n}_{reason}"); n += 1
        d = self._store(game, dest)
        if d: self._prune(game)
        return d

    def _prune(self, game):
        b = [x for x in self.list_backups(game) if x["reason"] in ("before-play", "after-play")]
        for x in b[KEEP_AUTO:]: shutil.rmtree(x["path"], ignore_errors=True)

    def list_backups(self, game):
        d = os.path.join(self.game_dir(game), "backups")
        if not os.path.isdir(d): return []
        out = []
        for n in sorted(os.listdir(d), reverse=True):
            p = os.path.join(d, n); m = load_json(os.path.join(p, "manifest.json"), None)
            if m is None: continue
            out.append({"id": n, "path": p, "time": m.get("time", 0), "reason": n.split("_", 3)[-1] if n.count("_") >= 3 else "manual", "size": _size(p)})
        return out

    def restore(self, game, backup_id):
        src = os.path.join(self.game_dir(game), "backups", backup_id)
        if not os.path.isfile(os.path.join(src, "manifest.json")): raise FileNotFoundError(backup_id)
        self.snapshot(game, "before-restore")
        return self._apply(src)

    # ---- named save slots ----
    def _slots_file(self, game): return os.path.join(self.game_dir(game), "slots.json")

    def slots(self, game):
        d = os.path.join(self.game_dir(game), "slots")
        names = sorted(os.listdir(d)) if os.path.isdir(d) else []
        return names, load_json(self._slots_file(game), {}).get("active")

    def save_to_slot(self, game, name):
        name = re.sub(r'[\\/:*?"<>|]+', "", name).strip()
        if not name: raise ValueError("Give the slot a name, e.g. Main Run")
        dest = os.path.join(self.game_dir(game), "slots", name)
        tmp = dest + ".new"
        shutil.rmtree(tmp, ignore_errors=True)
        if not self._store(game, tmp): raise FileNotFoundError("No save found for this game yet - play it once first.")
        shutil.rmtree(dest, ignore_errors=True); os.replace(tmp, dest)
        if not load_json(self._slots_file(game), {}).get("active"): save_json(self._slots_file(game), {"active": name})
        return dest

    def switch_slot(self, game, name):
        """Back up current save, store it in the active slot, then load the target slot."""
        names, active = self.slots(game)
        if name not in names: raise FileNotFoundError(f"No slot named {name}")
        self.snapshot(game, "before-switch")
        if active and active != name:
            try: self.save_to_slot(game, active)
            except FileNotFoundError: pass
        self._apply(os.path.join(self.game_dir(game), "slots", name))
        save_json(self._slots_file(game), {"active": name})
        return name
