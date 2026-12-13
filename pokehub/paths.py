"""Where PokeHub keeps its files, and auto-detection of Ryujinx / melonDS / DeSmuME.
Never bundles or copies Nintendo files (firmware, prod.keys) - it only checks whether they are already there."""
import glob, json, os, sys, tempfile

BD_TID = "0100000011d90000"
SP_TID = "010018e011d92000"


def home():
    return os.environ.get("POKEHUB_HOME") or os.path.join(os.path.expanduser("~"), "PokeHub")


def data_path(*parts):
    d = home(); os.makedirs(d, exist_ok=True)
    return os.path.join(d, *parts)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(obj, f, indent=1)
    os.replace(tmp, path)


DEFAULT_SETTINGS = {"ryujinx_exe": "", "ryujinx_data": "", "melonds_exe": "", "desmume_exe": "", "ds_emulator": "auto",
                    "mgba_exe": "", "vbam_exe": "", "gba_emulator": "auto", "bdsp_dump": "", "last_nds": "", "last_gba": "",
                    "coop": {"mode": "host", "name": "Player 1", "room": "ROOM-01", "ip": "127.0.0.1", "port": "27015", "platform": "switch"},
                    "randomizer": {"seed": "", "platform": "switch", "options": {}},
                    "discord_rpc_enabled": False, "discord_client_id": "", "sidebar_width": 340, "coop_sidebar": True, "embed": True}


def load_settings():
    s = json.loads(json.dumps(DEFAULT_SETTINGS))
    got = load_json(data_path("settings.json"), {})
    for k, v in got.items():
        if isinstance(v, dict) and isinstance(s.get(k), dict): s[k].update(v)
        else: s[k] = v
    return s


def save_settings(s):
    save_json(data_path("settings.json"), s)


def appdata():
    if os.name == "nt": return os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def ryujinx_data_dir(settings=None):
    r"""Settings override -> portable folder next to Ryujinx.exe -> %APPDATA%\Ryujinx."""
    s = settings or {}
    if s.get("ryujinx_data") and os.path.isdir(s["ryujinx_data"]): return s["ryujinx_data"]
    exe = s.get("ryujinx_exe")
    if exe:
        portable = os.path.join(os.path.dirname(exe), "portable")
        if os.path.isdir(portable): return portable
    return os.path.join(appdata(), "Ryujinx")


EXE_NAMES = {"ryujinx": ["Ryujinx.exe", "Ryujinx.Ava.exe", "Ryujinx"], "melonds": ["melonDS.exe", "melonDS"],
             "desmume": ["DeSmuME*.exe", "desmume*.exe", "desmume"],
             "mgba": ["mGBA.exe", "mgba-qt.exe", "mgba-qt", "mgba"], "vbam": ["visualboyadvance-m.exe", "visualboyadvance-m"]}


def search_bases():
    h = os.path.expanduser("~")
    b = [os.path.join(home(), "emulators")] + [os.path.join(h, d) for d in ("Downloads", "Desktop", "Documents", "Games", "Emulators", "Emulation", "ROMs", "Ryujinx", "melonDS", "DeSmuME", "mGBA")]
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(env): b.append(os.environ[env])
    if os.name == "nt": b += ["C:\\Emulators", "C:\\Games", "D:\\Emulators", "D:\\Games"]
    return [x for x in b if os.path.isdir(x)]


def find_exe(kind, bases=None, depth=3):
    """First matching emulator executable under the usual folders (searches a few levels deep)."""
    for base in (bases if bases is not None else search_bases()):
        for d in range(depth + 1):
            for name in EXE_NAMES[kind]:
                hits = sorted(glob.glob(os.path.join(base, *(["*"] * d), name)))
                hits = [p for p in hits if os.path.isfile(p)]
                if hits: return hits[0]
    return ""


def autodetect(settings, bases=None):
    """Fill empty / broken emulator paths in settings. Returns the list of keys that were found."""
    found = []
    for kind in ("ryujinx", "melonds", "desmume", "mgba", "vbam"):
        key = kind + "_exe"
        if not (settings.get(key) and os.path.isfile(settings[key])):
            p = find_exe(kind, bases)
            if p: settings[key] = p; found.append(key)
    return found


def nintendo_files_status(data_dir):
    """(keys_ok, firmware_ok) - just checks your existing Ryujinx setup, never copies anything."""
    keys = os.path.isfile(os.path.join(data_dir, "system", "prod.keys"))
    reg = os.path.join(data_dir, "bis", "system", "Contents", "registered")
    fw = os.path.isdir(reg) and any(True for _ in os.scandir(reg))
    return keys, fw


def resource(*parts):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, *parts)
