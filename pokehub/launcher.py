"""Builds the right emulator command (Ryujinx for Switch, melonDS / DeSmuME for DS) and runs it with automatic save backups."""
import os, subprocess, threading, time
from .library import platform_of


class LaunchError(Exception):
    pass


def ds_emulator(settings):
    pref = settings.get("ds_emulator", "auto")
    mel, des = settings.get("melonds_exe"), settings.get("desmume_exe")
    if pref == "desmume" and des: return "desmume", des
    if pref == "melonds" and mel: return "melonds", mel
    if mel: return "melonds", mel
    if des: return "desmume", des
    return None, None


def build_command(game_path, settings):
    plat = platform_of(game_path)
    if plat == "switch":
        exe = settings.get("ryujinx_exe")
        if not exe: raise LaunchError("Ryujinx wasn't found. Go to the Settings tab and click 'Auto-Detect' or 'Browse' next to Ryujinx.")
        cmd = [exe]
        data = settings.get("ryujinx_data")
        if data and os.path.basename(os.path.normpath(data)).lower() != "ryujinx" and os.path.isdir(data):
            cmd += ["--root-data-dir", data]
        return cmd + [game_path]
    if plat == "ds":
        kind, exe = ds_emulator(settings)
        if not exe: raise LaunchError("No DS emulator found. Go to the Settings tab and set melonDS or DeSmuME.")
        return [exe, game_path]
    raise LaunchError("PokeHub can only play .nsp, .xci and .nds files.")


def play(game, settings, library=None, saves=None, on_exit=None, popen=subprocess.Popen, wait=False):
    """Back up the save, start the emulator, and when it closes: back up again + add playtime."""
    cmd = build_command(game["path"], settings)
    if not os.path.exists(cmd[0]): raise LaunchError(f"Emulator not found at {cmd[0]}. Fix the path in Settings.")
    if saves:
        try: saves.snapshot(game, "before-play")
        except Exception: pass
    start = time.time()
    proc = popen(cmd, cwd=os.path.dirname(cmd[0]) or None)

    def waiter():
        try: proc.wait()
        finally:
            secs = time.time() - start
            if library: library.record_play(game["path"], secs)
            if saves:
                try: saves.snapshot(game, "after-play")
                except Exception: pass
            if on_exit: on_exit(game, secs)
    if wait: waiter()
    else: threading.Thread(target=waiter, daemon=True).start()
    return proc
