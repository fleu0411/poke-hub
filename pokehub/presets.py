"""Safe one-click Ryujinx graphics presets. Always backs up Config.json first; never touches keys or firmware."""
import os, shutil, time
from .paths import data_path, load_json, save_json

PRESETS = {"Smooth (1x)": 1, "Sharp (2x) - best for RTX 4070": 2, "Ultra (3x)": 3}


def config_path(ryu_dir): return os.path.join(ryu_dir, "Config.json")


def apply_graphics(ryu_dir, res_scale=2, vsync=True, shader_cache=True, backend="Vulkan", backup_dir=None):
    p = config_path(ryu_dir)
    cfg = load_json(p, None)
    if not isinstance(cfg, dict): raise FileNotFoundError("Ryujinx Config.json not found - open Ryujinx once, close it, then try again.")
    bdir = backup_dir or data_path("config_backups"); os.makedirs(bdir, exist_ok=True)
    backup = os.path.join(bdir, time.strftime("Config_%Y-%m-%d_%H-%M-%S.json"))
    shutil.copy2(p, backup)
    cfg["graphics_backend"] = backend; cfg["enable_shader_cache"] = bool(shader_cache); cfg["res_scale"] = int(res_scale)
    if "vsync_mode" in cfg: cfg["vsync_mode"] = "Switch" if vsync else "Unbounded"
    else: cfg["enable_vsync"] = bool(vsync)
    save_json(p, cfg)
    return backup


def restore_latest(ryu_dir, backup_dir=None):
    bdir = backup_dir or data_path("config_backups")
    b = sorted(f for f in os.listdir(bdir) if f.startswith("Config_")) if os.path.isdir(bdir) else []
    if not b: raise FileNotFoundError("No Config.json backups yet")
    shutil.copy2(os.path.join(bdir, b[-1]), config_path(ryu_dir)); return b[-1]


def describe(ryu_dir):
    cfg = load_json(config_path(ryu_dir), None)
    if not isinstance(cfg, dict): return "Ryujinx settings not found yet (open Ryujinx once)."
    vs = cfg.get("vsync_mode", cfg.get("enable_vsync"))
    pads = [i for i in cfg.get("input_config", []) or [] if "Gamepad" in str(i.get("backend", ""))]
    pad = f"{len(pads)} controller(s) set up" if pads else "no controller set up yet (Ryujinx > Options > Settings > Input)"
    return f"Now: {cfg.get('graphics_backend', '?')}, {cfg.get('res_scale', 1)}x resolution, VSync {vs}, shader cache {'on' if cfg.get('enable_shader_cache') else 'off'}  |  {pad}"
