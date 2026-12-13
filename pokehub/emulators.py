"""One-click emulator setup: downloads the official open-source emulator builds (never firmware, keys or games)."""
import json, os, re, shutil, urllib.request, zipfile
from .paths import data_path, find_exe

UA = {"User-Agent": "PokeHub", "Accept": "application/vnd.github+json"}
EMULATORS = {
    "melonds": {"name": "melonDS (DS)", "repos": ["melonDS-emu/melonDS"], "asset": r"windows-x86_64\.zip$",
                "page": "https://melonds.kuribo64.net/downloads.php", "folder": "melonDS"},
    "mgba": {"name": "mGBA (GBA)", "repos": ["mgba-emu/mgba"], "asset": r"win64\.7z$",
             "page": "https://mgba.io/downloads.html", "folder": "mGBA"},
    "ryujinx": {"name": "Ryujinx (Switch)", "repos": ["Ryubing/Ryujinx", "Ryubing/Stable-Releases"], "asset": r"win[-_]?x64\.zip$",
                "page": "https://ryujinx.app/download", "folder": "Ryujinx"},
}
NOTE = "PokeHub only downloads the free open-source emulators. You supply your own games, and for Switch your own keys + firmware."


def latest_asset(kind, fetch=None):
    """(download_url, file_name, size) of the newest Windows x64 build on GitHub, or None."""
    e = EMULATORS[kind]
    fetch = fetch or (lambda url: json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read()))
    for repo in e["repos"]:
        try: rel = fetch(f"https://api.github.com/repos/{repo}/releases/latest")
        except Exception: continue
        for a in rel.get("assets", []):
            if re.search(e["asset"], a.get("name", ""), re.I): return a["browser_download_url"], a["name"], a.get("size", 0)
    return None


def install(kind, progress=None, fetch=None, download=None, dest_root=None):
    """Download + unzip into ~/PokeHub/emulators/<name>/ and return the path of the emulator .exe.
    Raises LookupError (with the official page in args[1]) if no download could be found."""
    e = EMULATORS[kind]
    a = latest_asset(kind, fetch)
    if not a: raise LookupError(f"Couldn't find a {e['name']} download automatically.", e["page"])
    url, name, size = a
    dest = os.path.join(dest_root or data_path("emulators"), e["folder"]); os.makedirs(dest, exist_ok=True)
    zpath = os.path.join(dest, name)
    if download: download(url, zpath)
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "PokeHub"})
        with urllib.request.urlopen(req, timeout=60) as r, open(zpath, "wb") as f:
            got = 0
            while True:
                b = r.read(1 << 16)
                if not b: break
                f.write(b); got += len(b)
                if progress and size: progress(f"Downloading {e['name']}... {got * 100 // size}%")
    if progress: progress("Unpacking...")
    if zpath.lower().endswith(".7z"):
        import py7zr
        with py7zr.SevenZipFile(zpath) as z:
            if any(n.startswith("/") or ".." in n.replace("\\", "/").split("/") for n in z.getnames()): raise ValueError("unsafe archive")
            z.extractall(dest)
    else:
        with zipfile.ZipFile(zpath) as z:
            for m in z.namelist():
                if m.startswith("/") or ".." in m.split("/"): raise ValueError("unsafe zip")
            z.extractall(dest)
    os.remove(zpath)
    exe = find_exe(kind, [dest], depth=3)
    if not exe: raise LookupError(f"Downloaded {e['name']} but couldn't find its .exe.", e["page"])
    return exe
