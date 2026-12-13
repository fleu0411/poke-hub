"""Ryujinx mod manager + mod profiles + 'Export Setup for Brother' bundles.
Disabling a mod moves its folder to mods/pokehub_disabled/<title>/ (Ryujinx loads every folder in mods/contents/<title>/).
Bundles only ever contain settings JSON - never ROMs, game files, firmware or keys."""
import json, os, shutil, time, zipfile
from .paths import data_path, load_json, save_json, BD_TID

DEFAULT_PROFILES = {"Vanilla": {BD_TID: []}, "Co-op": {BD_TID: ["BDSP_Coop"]},
                    "Randomized + Co-op": {BD_TID: ["BDSP_Randomizer", "BDSP_Coop"]}, "Randomized": {BD_TID: ["BDSP_Randomizer"]}}
FORBIDDEN_EXT = (".nsp", ".xci", ".nds", ".nca", ".keys", ".nso", ".nro", ".sav", ".dsv")


class ModManager:
    def __init__(self, ryujinx_dir, profiles_path=None):
        self.ryu = ryujinx_dir
        self.contents = os.path.join(ryujinx_dir, "mods", "contents")
        self.disabled = os.path.join(ryujinx_dir, "mods", "pokehub_disabled")
        self.profiles_path = profiles_path or data_path("mod_profiles.json")

    def titles(self):
        t = set()
        for base in (self.contents, self.disabled):
            if os.path.isdir(base): t |= {d.lower() for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))}
        return sorted(t)

    def _dir(self, base, tid):
        if os.path.isdir(base):
            for d in os.listdir(base):
                if d.lower() == tid.lower(): return os.path.join(base, d)
        return os.path.join(base, tid.lower())

    def list_mods(self, tid):
        out = []
        for enabled, base in ((True, self.contents), (False, self.disabled)):
            d = self._dir(base, tid)
            if os.path.isdir(d):
                out += [{"name": n, "enabled": enabled, "path": os.path.join(d, n)} for n in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, n))]
        return sorted(out, key=lambda m: m["name"].lower())

    def set_enabled(self, tid, name, enabled):
        src_base, dst_base = (self.disabled, self.contents) if enabled else (self.contents, self.disabled)
        src = os.path.join(self._dir(src_base, tid), name)
        dst = os.path.join(self._dir(dst_base, tid), name)
        if os.path.isdir(src):
            if os.path.exists(dst): shutil.rmtree(dst)
            os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.move(src, dst)
        elif not os.path.isdir(dst):
            return False
        self._ryujinx_flag(tid, name, enabled)
        return True

    def _ryujinx_flag(self, tid, name, enabled):
        """Newer Ryujinx keeps per-mod checkboxes in games/<tid>/mods.json - keep it in sync."""
        p = os.path.join(self.ryu, "games", tid.lower(), "mods.json")
        d = load_json(p, None)
        if not isinstance(d, dict) or not isinstance(d.get("mods"), list): return
        new_path = os.path.join(self._dir(self.contents, tid), name)
        hit = False
        for m in d["mods"]:
            if m.get("name") == name or os.path.basename(str(m.get("path", "")).rstrip("\\/")) == name:
                m["enabled"] = enabled; m["path"] = new_path; hit = True
        if not hit and enabled: d["mods"].append({"name": name, "path": new_path, "enabled": True})
        save_json(p, d)

    # ---- profiles ----
    def profiles(self):
        d = load_json(self.profiles_path, {})
        p = d.get("profiles") or json.loads(json.dumps(DEFAULT_PROFILES))
        return p, d.get("active")

    def _save_profiles(self, profiles, active):
        save_json(self.profiles_path, {"profiles": profiles, "active": active})

    def apply_profile(self, name):
        profiles, _ = self.profiles()
        prof = profiles[name]; enabled, missing = [], []
        for tid, wanted in prof.items():
            have = {m["name"]: m for m in self.list_mods(tid)}
            for mod in have:
                self.set_enabled(tid, mod, mod in wanted)
                if mod in wanted: enabled.append(mod)
            missing += [w for w in wanted if w not in have]
        self._save_profiles(profiles, name)
        return enabled, missing

    def save_profile(self, name, tids=None):
        name = name.strip()
        if not name: raise ValueError("Type a profile name first")
        profiles, _ = self.profiles()
        profiles[name] = {t: [m["name"] for m in self.list_mods(t) if m["enabled"]] for t in (tids or self.titles())}
        self._save_profiles(profiles, name); return profiles[name]

    def delete_profile(self, name):
        profiles, active = self.profiles(); profiles.pop(name, None)
        self._save_profiles(profiles, None if active == name else active)

    def enabled_mods(self):
        return {t: [m["name"] for m in self.list_mods(t) if m["enabled"]] for t in self.titles()}


def export_bundle(out_zip, mods=None, profile=None, randomizer=None, coop=None):
    """Write a tiny .zip your brother can import: active mods, profile, randomizer seed/options, co-op room settings."""
    coop = dict(coop or {}); coop.pop("ip", None) if coop.get("mode") == "host" else None
    data = {"pokehub_bundle": 1, "created": time.strftime("%Y-%m-%d %H:%M"), "profile": profile,
            "enabled_mods": mods or {}, "randomizer": randomizer or {}, "coop": coop}
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pokehub_bundle.json", json.dumps(data, indent=1))
        z.writestr("README.txt", "PokeHub setup bundle\n====================\nOpen PokeHub > Mods tab > 'Import Setup from Brother' and pick this .zip.\n"
                   "It sets the same randomizer seed + options, the same mod profile and the same co-op room.\n"
                   "No games, ROMs, firmware or keys are inside - everyone uses their own.\n")
    with zipfile.ZipFile(out_zip) as z:
        assert not any(n.lower().endswith(FORBIDDEN_EXT) for n in z.namelist())
    return data


def import_bundle(path):
    with zipfile.ZipFile(path) as z:
        d = json.loads(z.read("pokehub_bundle.json"))
    if d.get("pokehub_bundle") != 1: raise ValueError("That isn't a PokeHub setup bundle")
    return d
