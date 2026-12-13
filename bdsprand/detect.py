"""Find the BDSP files inside whatever folder the user picks (RomFS dump, ExeFS dump, or a parent of both)."""
import os

KNOWN = ("masterdatas", "personal_masterdatas", "ev_script", "main", "ugdata", "english")

def _is_unityfs(p):
    try:
        with open(p, "rb") as f:
            return f.read(7) == b"UnityFS"
    except OSError:
        return False

def _is_nso(p):
    try:
        with open(p, "rb") as f:
            return f.read(4) == b"NSO0"
    except OSError:
        return False

def detect(folders, scan_encount=True, max_scan=300):
    """Return {key: path} for every file found under the given folder(s)."""
    if isinstance(folders, str):
        folders = [folders]
    found, dpr_candidates = {}, []
    for root_dir in folders:
        for root, dirs, files in os.walk(root_dir):
            low = root.replace("\\", "/").lower()
            for fn in files:
                p = os.path.join(root, fn)
                if fn == "masterdatas" and "/pml" not in low and _is_unityfs(p):
                    found.setdefault("masterdatas", p)
                elif fn == "personal_masterdatas" and _is_unityfs(p):
                    found.setdefault("personal_masterdatas", p)
                elif fn == "ev_script" and _is_unityfs(p):
                    found.setdefault("ev_script", p)
                elif fn == "main" and _is_nso(p):
                    found.setdefault("main", p)
                elif fn == "ugdata" and _is_unityfs(p):
                    found.setdefault("ugdata", p)
                elif fn == "english" and _is_unityfs(p):
                    # romfs/Data/StreamingAssets/AssetAssistant/Message/english, or a flat dump folder
                    if "/message/" in low + "/":
                        found["english"] = p
                    else:
                        found.setdefault("english", p)
                elif scan_encount and "/dpr" in low and fn not in KNOWN and len(dpr_candidates) < max_scan:
                    try:
                        if os.path.getsize(p) < 40_000_000 and _is_unityfs(p):
                            dpr_candidates.append(p)
                    except OSError:
                        pass
    if scan_encount and "encount" not in found:
        for p in dpr_candidates:
            try:
                from .bundles import Bundle
                if any(n.startswith("FieldEncountTable") for n in Bundle(p).names()):
                    found["encount"] = p
                    break
            except Exception:
                continue
    return found

def romfs_relpath(abs_path, key):
    """Where an optional bundle goes inside the mod's romfs (keeps the user's own relative path)."""
    norm = abs_path.replace("\\", "/")
    i = norm.find("Data/StreamingAssets/")
    if i >= 0:
        return "romfs/" + norm[i:]
    from .constants import ROMFS_PATHS
    return ROMFS_PATHS.get(key, "romfs/" + os.path.basename(abs_path))
