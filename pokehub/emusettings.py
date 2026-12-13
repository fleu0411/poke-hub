"""Native settings for Ryujinx (Config.json), melonDS (melonDS.toml or melonDS.ini) and mGBA (config.ini).
Every writer keeps unknown keys untouched and makes a backup before saving."""
import configparser, json, os, re, shutil, time
from .paths import data_path, appdata

# (key, label, kind, choices) - kind: choice | bool | int(min,max) | pct
RYU_FIELDS = [
    ("Graphics", [("graphics_backend", "Graphics backend", "choice", ["Vulkan", "OpenGl"]), ("res_scale", "Resolution scale", "choice", [1, 2, 3, 4]),
                  ("aspect_ratio", "Aspect ratio", "choice", ["Fixed16x9", "Fixed16x10", "Fixed4x3", "Stretched"]),
                  ("scaling_filter", "Scaling filter", "choice", ["Bilinear", "Nearest", "Fsr"]), ("scaling_filter_level", "FSR sharpness", "int", (0, 100)),
                  ("anti_aliasing", "Anti-aliasing", "choice", ["None", "Fxaa", "SmaaLow", "SmaaMedium", "SmaaHigh", "SmaaUltra"]),
                  ("max_anisotropy", "Anisotropic filtering", "choice", [-1, 2, 4, 8, 16]), ("enable_shader_cache", "Shader cache", "bool", None),
                  ("enable_macro_hle", "Macro HLE", "bool", None), ("enable_vsync", "VSync", "bool", None), ("enable_texture_recompression", "Texture recompression", "bool", None)]),
    ("System & Audio", [("docked_mode", "Docked mode", "bool", None), ("expand_ram", "Expand DRAM to 8 GB", "bool", None), ("enable_ptc", "PPTC (faster loading)", "bool", None),
                        ("ignore_missing_services", "Ignore missing services", "bool", None),
                        ("system_language", "System language", "choice", ["AmericanEnglish", "BritishEnglish", "Japanese", "French", "German", "Spanish", "Italian", "Korean", "Dutch", "Portuguese"]),
                        ("system_region", "System region", "choice", ["USA", "Europe", "Japan", "Australia", "Korea"]),
                        ("audio_backend", "Audio backend", "choice", ["SDL2", "OpenAl", "SoundIo", "Dummy"]), ("audio_volume", "Volume", "pct", None)]),
    ("Controller", [("input.controller_type", "Controller type", "choice", ["ProController", "Handheld", "JoyconPair"]),
                    ("input.backend", "Input device", "choice", ["WindowKeyboard", "GamepadSDL2"]), ("input.rumble", "Rumble", "bool", None),
                    ("input.motion", "Motion controls", "bool", None), ("input.deadzone_left", "Left stick deadzone", "pct", None), ("input.deadzone_right", "Right stick deadzone", "pct", None)]),
]
RYU_PRESETS = {"High-End GPU": {"graphics_backend": "Vulkan", "res_scale": 3, "anti_aliasing": "SmaaHigh", "max_anisotropy": 16, "scaling_filter": "Fsr", "enable_shader_cache": True, "enable_vsync": True},
               "Balanced": {"graphics_backend": "Vulkan", "res_scale": 2, "anti_aliasing": "Fxaa", "max_anisotropy": 8, "scaling_filter": "Bilinear", "enable_shader_cache": True, "enable_vsync": True},
               "Performance": {"graphics_backend": "Vulkan", "res_scale": 1, "anti_aliasing": "None", "max_anisotropy": -1, "scaling_filter": "Bilinear", "enable_shader_cache": True, "enable_vsync": False}}


def _backup(path, tag):
    if os.path.isfile(path):
        d = data_path("config_backups"); os.makedirs(d, exist_ok=True)
        b = os.path.join(d, f"{tag}_{time.strftime('%Y-%m-%d_%H-%M-%S')}_{os.path.basename(path)}"); shutil.copy2(path, b); return b


def latest_backup(tag):
    d = data_path("config_backups")
    b = sorted(f for f in os.listdir(d) if f.startswith(tag + "_")) if os.path.isdir(d) else []
    return os.path.join(d, b[-1]) if b else None


def undo(tag, path):
    b = latest_backup(tag)
    if not b: raise FileNotFoundError("No backup yet")
    shutil.copy2(b, path); return b


# ---------------- Ryujinx ----------------
class Ryujinx:
    tag = "ryujinx"
    def __init__(self, data_dir): self.path = os.path.join(data_dir, "Config.json")

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f: return json.load(f)
        except (OSError, ValueError): return None

    def read(self):
        c = self.load() or {}; out = {}
        inp = (c.get("input_config") or [{}])[0] if c.get("input_config") else {}
        for _g, fields in RYU_FIELDS:
            for k, *_ in fields:
                if k.startswith("input."):
                    s = k[6:]
                    v = {"rumble": (inp.get("rumble") or {}).get("enable_rumble"), "motion": (inp.get("motion") or {}).get("enable_motion")}.get(s, inp.get(s))
                elif k == "enable_vsync" and "vsync_mode" in c: v = c["vsync_mode"] != "Unbounded"
                elif k == "expand_ram" and "dram_size" in c: v = "8GiB" in str(c["dram_size"])
                else: v = c.get(k)
                if v is not None: out[k] = v
        return out

    def write(self, values):
        c = self.load()
        if c is None: raise FileNotFoundError("Ryujinx Config.json not found - open Ryujinx once, then try again.")
        _backup(self.path, self.tag)
        for k, v in values.items():
            if k.startswith("input."):
                if not c.get("input_config"): continue
                inp = c["input_config"][0]; s = k[6:]
                if s == "rumble": inp.setdefault("rumble", {})["enable_rumble"] = bool(v)
                elif s == "motion": inp.setdefault("motion", {})["enable_motion"] = bool(v)
                else: inp[s] = v
            elif k == "enable_vsync" and "vsync_mode" in c: c["vsync_mode"] = "Switch" if v else "Unbounded"
            elif k == "expand_ram" and "dram_size" in c: c["dram_size"] = "MemoryConfiguration8GiB" if v else "MemoryConfiguration4GiB"
            else: c[k] = v
        with open(self.path, "w", encoding="utf-8") as f: json.dump(c, f, indent=2)
        return True


# ---------------- tiny TOML (enough for melonDS.toml) ----------------
def toml_load(text):
    try:
        import tomllib; return tomllib.loads(text)
    except Exception:
        return {}


def _tv(v):
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (int, float)): return repr(v)
    if isinstance(v, list): return "[" + ", ".join(_tv(x) for x in v) + "]"
    return json.dumps(str(v))


def toml_dump(d):
    out = []
    def emit(tbl, name):
        scal = [(k, v) for k, v in tbl.items() if not isinstance(v, dict)]
        if name and (scal or not tbl): out.append(f"\n[{name}]")
        out.extend(f"{k} = {_tv(v)}" for k, v in scal)
        for k, v in tbl.items():
            if isinstance(v, dict): emit(v, f"{name}.{k}" if name else k)
    emit(d, "")
    return "\n".join(out).strip() + "\n"


MEL_FIELDS = [  # key, label, kind, choices, toml path, ini key, value map(ui->stored)
    ("Video", [("renderer", "3D renderer", "choice", ["Software", "OpenGL", "OpenGL Compute"], "3D.Renderer", "3DRenderer"),
               ("scale", "Internal resolution", "choice", [1, 2, 3, 4, 5, 6, 7, 8], "3D.GL.ScaleFactor", "GL_ScaleFactor"),
               ("layout", "Screen layout", "choice", ["Natural", "Vertical", "Horizontal", "Hybrid"], "Instance0.Window0.ScreenLayout", "ScreenLayout"),
               ("sizing", "Screen sizing", "choice", ["Even", "Emphasize Top", "Emphasize Bottom"], "Instance0.Window0.ScreenSizing", "ScreenSizing"),
               ("gap", "Screen gap (px)", "int", (0, 90), "Instance0.Window0.ScreenGap", "ScreenGap"),
               ("vsync", "VSync", "bool", None, "Screen.VSync", "ScreenVSync"), ("integer", "Integer scaling", "bool", None, "Instance0.Window0.IntegerScaling", "IntegerScaling"),
               ("limitfps", "Limit framerate", "bool", None, "LimitFPS", "LimitFPS"), ("showfps", "Show FPS", "bool", None, "Instance0.Window0.ShowOSD", "ShowOSD")]),
    ("Audio & System", [("volume", "Volume", "pct", None, "Instance0.Audio.Volume", "AudioVolume"),
                        ("interp", "Audio interpolation", "choice", ["None", "Linear", "Cosine", "Cubic"], "Audio.Interpolation", "AudioInterp"),
                        ("console", "Console type", "choice", ["DS", "DSi"], "Emu.ConsoleType", "ConsoleType"),
                        ("directboot", "Boot game directly", "bool", None, "Emu.DirectBoot", "DirectBoot"),
                        ("jit", "JIT recompiler", "bool", None, "JIT.Enable", "JIT_Enable"), ("jitfast", "JIT fast memory", "bool", None, "JIT.FastMemory", "JIT_FastMemory")]),
    ("Controller", [(f"key_{b}", f"Key: {b}", "text", None, f"Instance0.Keyboard.{b}", f"Key_{b}") for b in ("A", "B", "X", "Y", "L", "R", "Start", "Select", "Up", "Down", "Left", "Right")]),
]


def _to_store(kind, choices, v):
    if kind == "choice" and choices and isinstance(choices[0], str): return choices.index(v) if v in choices else 0
    if kind == "pct": return int(round(float(v) * 256 / 100))
    if kind == "bool": return bool(v)
    if kind in ("int",): return int(v)
    if kind == "choice": return int(v)
    return v


def _from_store(kind, choices, v):
    if kind == "choice" and choices and isinstance(choices[0], str):
        try: return choices[int(v)]
        except (ValueError, IndexError, TypeError): return choices[0]
    if kind == "pct": return int(round(int(v) * 100 / 256))
    if kind == "bool": return v in (True, 1, "1", "true", "True")
    if kind in ("int", "choice"):
        try: return int(v)
        except (TypeError, ValueError): return v
    return v


class MelonDS:
    tag = "melonds"
    def __init__(self, exe=None):
        dirs = [os.path.dirname(exe)] if exe else []
        dirs.append(os.path.join(appdata(), "melonDS"))
        self.path = next((os.path.join(d, n) for d in dirs for n in ("melonDS.toml", "melonDS.ini") if os.path.isfile(os.path.join(d, n))),
                         os.path.join(dirs[0], "melonDS.toml"))
        self.toml = self.path.endswith(".toml")

    def _raw(self):
        if not os.path.isfile(self.path): return {}
        txt = open(self.path, encoding="utf-8").read()
        if self.toml: return toml_load(txt)
        return dict(l.split("=", 1) for l in txt.splitlines() if "=" in l)

    def read(self):
        raw, out = self._raw(), {}
        for _g, fields in MEL_FIELDS:
            for k, _l, kind, ch, tp, ik in fields:
                if self.toml:
                    cur = raw
                    for part in tp.split("."): cur = cur.get(part) if isinstance(cur, dict) else None
                    v = cur
                else: v = raw.get(ik)
                if v is not None: out[k] = _from_store(kind, ch, v)
        return out

    def write(self, values):
        _backup(self.path, self.tag); raw = self._raw(); spec = {f[0]: f for _g, fs in MEL_FIELDS for f in fs}
        for k, v in values.items():
            _k, _l, kind, ch, tp, ik = spec[k]; sv = _to_store(kind, ch, v)
            if self.toml:
                cur = raw; parts = tp.split(".")
                for part in parts[:-1]: cur = cur.setdefault(part, {})
                cur[parts[-1]] = sv
            else: raw[ik] = str(int(sv) if isinstance(sv, bool) else sv)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(toml_dump(raw) if self.toml else "".join(f"{k}={v}\n" for k, v in raw.items()))
        return True


MGBA_FIELDS = [
    ("Video", [("hwaccelVideo", "Video renderer", "choice", ["Software", "OpenGL"]), ("scaleMultiplier", "Window scale", "choice", [1, 2, 3, 4, 5, 6]),
               ("lockAspectRatio", "Lock aspect ratio", "bool", None), ("videoSync", "VSync", "bool", None), ("resampleVideo", "Bilinear filtering", "bool", None),
               ("interframeBlending", "Interframe blending", "bool", None), ("frameskip", "Frame skip", "int", (0, 10)),
               ("fastForwardRatio", "Fast-forward speed", "choice", ["2", "3", "4", "-1"])]),
    ("Audio & System", [("volume", "Volume", "pct", None), ("mute", "Mute", "bool", None), ("audioSync", "Audio sync", "bool", None),
                        ("rewindEnable", "Rewind", "bool", None), ("rewindBufferCapacity", "Rewind buffer (frames)", "int", (100, 3600)),
                        ("skipBios", "Skip BIOS intro", "bool", None), ("idleOptimization", "Idle optimization", "choice", ["remove", "detect", "ignore"]),
                        ("pauseOnFocusLost", "Pause when inactive", "bool", None)]),
    ("Controller", [(f"key{b}", f"Key: {b}", "text", None) for b in ("A", "B", "L", "R", "Start", "Select", "Up", "Down", "Left", "Right")]),
]
MGBA_KEY_SECTION = "gba.input.QT_K"


class MGBA:
    tag = "mgba"
    def __init__(self, exe=None):
        port = os.path.join(os.path.dirname(exe), "config.ini") if exe else None
        if port and (os.path.isfile(port) or os.path.isfile(os.path.join(os.path.dirname(exe), "portable.ini"))): self.path = port
        else: self.path = os.path.join(appdata(), "mGBA", "config.ini")

    def _cp(self):
        cp = configparser.RawConfigParser(); cp.optionxform = str
        if os.path.isfile(self.path): cp.read(self.path, encoding="utf-8")
        return cp

    def read(self):
        cp, out = self._cp(), {}
        for _g, fields in MGBA_FIELDS:
            for k, _l, kind, ch in fields:
                sec = MGBA_KEY_SECTION if k.startswith("key") else "ports.qt"
                if cp.has_option(sec, k):
                    v = cp.get(sec, k)
                    out[k] = (v == "1") if kind == "bool" else int(int(v) * 100 / 256) if kind == "pct" else ("OpenGL" if v == "1" else "Software") if k == "hwaccelVideo" else int(v) if kind == "int" or (kind == "choice" and isinstance(ch[0], int)) else v
        return out

    def write(self, values):
        _backup(self.path, self.tag); cp = self._cp()
        for k, v in values.items():
            sec = MGBA_KEY_SECTION if k.startswith("key") else "ports.qt"
            if not cp.has_section(sec): cp.add_section(sec)
            kind = next(f[2] for _g, fs in MGBA_FIELDS for f in fs if f[0] == k)
            sv = ("1" if v else "0") if kind == "bool" else str(int(round(float(v) * 256 / 100))) if kind == "pct" else ("1" if v == "OpenGL" else "0") if k == "hwaccelVideo" else str(v)
            cp.set(sec, k, sv)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f: cp.write(f)
        return True
