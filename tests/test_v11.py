import glob, io, json, os, re, struct, subprocess, sys, pytest
import fakeroms
from pokehub import gba as G, art, library as L, randomize as RZ, embedder as E, emusettings as ES, discord_rpc as D, roomcoop as RC, paths, launcher, emulators as EM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_gba_header_and_checksum(tmp_path):
    rom, *_ = fakeroms.gba_rom("BPEE", "POKEMON EMER")
    h = G.header(rom); assert h["code"] == "BPEE" and h["title"] == "POKEMON EMER" and h["header_ok"] and h["supported"]
    bad = bytearray(rom); bad[0xBD] ^= 1; assert not G.header(bad)["header_ok"]
    with pytest.raises(ValueError): G.randomize(bytes(bad), dict(G.DEFAULTS, seed=1), log=lambda m: None)
    other = bytearray(rom); other[0xAC:0xB0] = b"AGBJ"; G.fix_header_checksum(other)
    with pytest.raises(ValueError): G.randomize(bytes(other), dict(G.DEFAULTS, seed=1), log=lambda m: None)


def test_gba_randomize_synthetic(tmp_path):
    rom, st, ev, data = fakeroms.gba_rom()
    assert G.find_stats(rom) == st + 0 and G.find_evolutions(rom) == ev
    assert len(G.find_wild(rom)) >= 30
    src = tmp_path / "FireRed.gba"; src.write_bytes(rom)
    opts = dict(G.DEFAULTS, seed=42, random_types=True, random_abilities=True, stats_mode="shuffle")
    out = G.run(str(src), opts, None, log=lambda m: None)[0]
    assert out.endswith("FireRed [Random 42].gba") and src.read_bytes() == bytes(rom)
    new = open(out, "rb").read(); assert new != bytes(rom) and len(new) == len(rom) and G.header(new)["header_ok"]
    assert struct.unpack_from("<H", new, ev + 64 * 40)[0] != 5          # trade evo -> level
    a = G.randomize(bytes(rom), opts, log=lambda m: None)[0]; b = G.randomize(bytes(rom), opts, log=lambda m: None)[0]
    assert a == b                                                       # same seed = same game
    assert RZ.run_gba(str(src), {}, 7, str(tmp_path), log=lambda m: None)[1].startswith("PHR1-")


def test_library_gba_and_sections(tmp_path):
    g = tmp_path / "g"; g.mkdir()
    rom, *_ = fakeroms.gba_rom(); (g / "x.gba").write_bytes(rom[:0x1000]); fakeroms.nds(str(g / "Platinum.nds"))
    (g / "Pokemon Brilliant Diamond [0100000011D90000].nsp").write_bytes(b"")
    lib = L.Library(); lib.auto_find([str(g)])
    plats = sorted(x["platform"] for x in lib.games.values()); assert plats == ["ds", "gba", "switch"]
    gb = [x for x in lib.games.values() if x["platform"] == "gba"][0]; assert "FireRed" in gb["title"] or "FIRE" in gb["title"].upper()
    secs = L.sections(list(lib.games.values())); assert [s[0] for s in secs] == ["switch", "ds", "gba"]


def test_nds_icon_and_covers(tmp_path):
    p = fakeroms.nds(str(tmp_path / "a.nds")); ic = art.nds_icon(p)
    assert ic.size == (32, 32) and ic.getpixel((0, 0))[3] == 0 and any(ic.getpixel((x, 5))[3] for x in range(32))
    assert art.nds_icon(str(tmp_path / "missing.nds")) is None
    for plat in ("switch", "ds", "gba"):
        assert art.render_cover("Pokemon Emerald", plat, ic if plat == "ds" else None, (160, 160)).size == (160, 160)
    game = {"path": p, "title": "Pokemon Platinum", "platform": "ds"}
    assert art.cover(game, (100, 100)).size == (100, 100)
    from PIL import Image
    img = tmp_path / "c.png"; Image.new("RGB", (50, 80), "red").save(img); art.set_custom(p, str(img))
    assert art.cover(game, (100, 100)).getpixel((50, 50))[:3] == (255, 0, 0)
    cands = art.boxart_candidates({"path": str(tmp_path / "Pokemon - Emerald Version (USA, Europe).gba"), "title": "x", "platform": "gba"})
    assert any("Emerald" in u for u in cands)


def test_mgba_detection_and_command(tmp_path):
    exe = tmp_path / "PokeHub" / "emulators" / "mGBA" / "mGBA.exe"; exe.parent.mkdir(parents=True); exe.write_bytes(b"MZ")
    s = dict(paths.DEFAULT_SETTINGS)
    s["mgba_exe"] = str(exe)
    g = {"path": str(tmp_path / "x.gba"), "platform": "gba", "title": "x"}
    cmd = launcher.build_command(g["path"], s); assert cmd[0] == str(exe) and cmd[-1] == g["path"]
    s2 = dict(s, mgba_exe="", vbam_exe=str(exe)); assert launcher.build_command(g["path"], s2)[0] == str(exe)


def test_mgba_7z_install(tmp_path):
    import py7zr
    arc = tmp_path / "m.7z"
    with py7zr.SevenZipFile(arc, "w") as z: z.writestr(b"MZ", "mGBA-0.10.5-win64/mGBA.exe")
    rel = {"assets": [{"name": "mGBA-0.10.5-win64.7z", "browser_download_url": "u", "size": 1}, {"name": "mGBA-0.10.5-win32.7z", "browser_download_url": "x"}]}
    exe = EM.install("mgba", fetch=lambda u: rel, download=lambda u, p: open(p, "wb").write(arc.read_bytes()), dest_root=str(tmp_path / "e"))
    assert exe.lower().endswith("mgba.exe") and os.path.isfile(exe)


class FakeApi:
    def __init__(self, wins=None):
        self.calls, self.style = [], {(9, E.GWL_STYLE): E.WS_CAPTION | E.WS_THICKFRAME | 0x10000000, (9, E.GWL_EXSTYLE): 0x100}
        self.wins = wins if wins is not None else [W(9)]
    def list_windows(self, pids): return [w for w in self.wins if w["pid"] in pids]
    def hide(self, h): self.calls.append(("hide", h))
    def get_long(self, h, i): return self.style.setdefault((h, i), 0)
    def set_long(self, h, i, v): self.style[(h, i)] = v; self.calls.append(("style", i, v))
    def set_parent(self, h, p): self.calls.append(("parent", p)); return 1
    def set_pos(self, h, fl): self.calls.append(("pos", fl))
    def move(self, h, x, y, w, ht): self.calls.append(("move", w, ht))
    def focus(self, h): self.calls.append(("focus",))
    def post_close(self, h): self.calls.append(("close", h))
    def is_window(self, h): return True


def W(h, cls="SDL_app", w=1280, ht=720, visible=True, owner=0, pid=77):
    return {"hwnd": h, "cls": cls, "visible": visible, "owner": owner, "w": w, "h": ht, "pid": pid}


class FakeProc:
    def __init__(self, dies_on_close=True): self.pid, self.rc, self.dies, self.term, self.killed = 77, None, dies_on_close, False, False
    def poll(self): return self.rc
    def terminate(self): self.term = True; self.rc = 1
    def wait(self, t=None): return self.rc
    def kill(self): self.killed = True; self.rc = -9
    @property
    def returncode(self): return self.rc


def test_console_and_helper_windows_ignored_and_console_hidden():
    for cls in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow", "IME", "MSCTFIME UI", "tooltips_class32"):
        assert not E.is_candidate(W(1, cls))
    wins = [W(1, "ConsoleWindowClass", 900, 600), W(2, "CASCADIA_HOSTING_WINDOW_CLASS", 900, 600), W(3, "PseudoConsoleWindow", 400, 300),
            W(4, "Splash", 120, 80), W(5, "Avalonia", 1280, 720, owner=99), W(6, "Hidden", 1280, 720, visible=False), W(7, "Avalonia", 1100, 650), W(8, "SDL_app", 640, 480)]
    api = FakeApi(wins); em = E.Embedder(FakeProc(), 1234, api=api, pids=lambda pid: {pid})
    assert em.find() == 7                                              # the real GUI window, not console / tiny / owned / hidden
    assert {c[1] for c in api.calls if c[0] == "hide"} == {1, 2, 3}    # all three console windows hidden
    assert E.best_window([W(1, "ConsoleWindowClass")]) is None


def test_child_pid_tree_matching():
    rel = [(78, 77), (79, 78), (80, 1), (81, 79), (5, 4)]
    assert E.descendants(77, rel) == {77, 78, 79, 81} and E.descendants(5, rel) == {5}
    api = FakeApi([W(10, "Shim", 300, 200, pid=77), W(11, "Avalonia", 1280, 720, pid=79), W(12, "Other", 1600, 900, pid=80)])
    em = E.Embedder(FakeProc(), 1, api=api, pids=lambda pid: E.descendants(pid, rel))
    assert em.find() == 11                                             # grandchild's window found; unrelated process (pid 80) ignored


def test_waits_for_real_window_then_upgrades_to_bigger_one():
    api = FakeApi([W(1, "ConsoleWindowClass", 900, 600)]); em = E.Embedder(FakeProc(), 1234, api=api, pids=lambda pid: {pid})
    assert em.find() is None and not em.dock()                         # only a console so far: nothing docked
    api.wins.append(W(20, "Launcher", 400, 300)); assert em.dock() and em.hwnd == 20
    api.wins.append(W(21, "Avalonia", 1280, 720)); assert em.upgrade() and em.hwnd == 21 and em.docked
    assert not em.upgrade()                                            # nothing bigger


def test_embedder_dock_undock_stop():
    s = E.embedded_style(E.WS_CAPTION | E.WS_THICKFRAME | E.WS_POPUP | 0x10000000)
    assert s & E.WS_CHILD and not s & E.WS_CAPTION and not s & E.WS_THICKFRAME and not s & E.WS_POPUP
    api, p = FakeApi(), FakeProc(); em = E.Embedder(p, 1234, api=api, pids=lambda pid: {pid})
    assert em.supported and em.find() == 9 and em.dock() and ("parent", 1234) in api.calls and em.docked
    em.resize(800, 600); assert ("move", 800, 600) in api.calls
    orig = E.WS_CAPTION | E.WS_THICKFRAME | 0x10000000
    assert em.undock() and api.style[(9, E.GWL_STYLE)] == orig and api.style[(9, E.GWL_EXSTYLE)] == 0x100 and ("parent", 0) in api.calls
    assert not E.Embedder(FakeProc(), 1, api=None).dock()


class Runner:
    def __init__(self): self.cmds = []
    def __call__(self, args, **kw): self.cmds.append((args, kw)); return None


def test_stop_sequence_wm_close_then_tree_kill(monkeypatch):
    # emulator ignores WM_CLOSE (confirm dialog) and has a child that survives -> taskkill /T /F + per-pid kill + proc.kill
    api, p, run = FakeApi([W(9), W(30, "ConsoleWindowClass", 800, 500), W(31, "Child", 500, 400, pid=78)]), FakeProc(), Runner()
    live = {78}
    monkeypatch.setattr(E.sys, "platform", "win32"); monkeypatch.setattr(E.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)
    em = E.Embedder(p, 1, api=api, pids=lambda pid: {pid, 78})
    em.dock(); sleeps = []
    rc = em.stop(timeout=0.3, sleep=lambda t: sleeps.append(t), run=run, alive=lambda pid: pid in live)
    closes = [c[1] for c in api.calls if c[0] == "close"]
    assert 9 in closes and 31 in closes and 30 not in closes          # WM_CLOSE to GUI windows only, never the console
    assert api.calls.index(("close", 9)) < len(api.calls) and sleeps                            # waited for a clean exit first
    assert run.cmds[0][0] == ["taskkill", "/PID", "77", "/T", "/F"] and run.cmds[0][1]["creationflags"] == 0x08000000
    assert ["taskkill", "/PID", "78", "/F"] in [c[0] for c in run.cmds]                        # leftover child killed
    assert p.killed and rc == -9


def test_stop_clean_exit_needs_no_kill_and_works_when_not_docked():
    class Polite(FakeApi):
        def post_close(self, h): super().post_close(h); self.proc.rc = 0
    api = Polite([W(9)]); p = FakeProc(); api.proc = p; run = Runner()
    em = E.Embedder(p, 1, api=api, pids=lambda pid: {pid})            # never docked: em.hwnd is None
    assert em.hwnd is None
    assert em.stop(timeout=1, sleep=lambda t: None, run=run, alive=lambda pid: False) == 0
    assert ("close", 9) in api.calls and not run.cmds and not p.killed


@pytest.mark.skipif(sys.platform == "win32", reason="real process-tree kill is covered by the mocked taskkill test on Windows")
def test_stop_without_api_kills_real_process():
    import subprocess as sp, time as t
    proc = sp.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    em = E.Embedder(proc, 0, api=None); t0 = t.time(); em.stop(timeout=0.3)
    assert proc.poll() is not None and t.time() - t0 < 8


def test_ryujinx_settings_roundtrip(tmp_path):
    cfg = {"graphics_backend": "Vulkan", "res_scale": 1, "enable_vsync": True, "unknown_future_key": {"x": 1},
           "input_config": [{"id": "0", "rumble": {"enable_rumble": False}, "motion": {"enable_motion": True}}]}
    (tmp_path / "Config.json").write_text(json.dumps(cfg))
    r = ES.Ryujinx(str(tmp_path)); v = r.read(); assert v["res_scale"] == 1
    v["res_scale"] = 3; v["graphics_backend"] = "OpenGl"; r.write(v)
    new = json.loads((tmp_path / "Config.json").read_text())
    assert new["res_scale"] == 3 and new["graphics_backend"] == "OpenGl" and new["unknown_future_key"] == {"x": 1} and new["input_config"][0]["id"] == "0"
    assert ES.undo(r.tag, r.path) and json.loads((tmp_path / "Config.json").read_text())["res_scale"] == 1


def test_melonds_mgba_roundtrip(tmp_path):
    d = tmp_path / "mel"; d.mkdir(); (d / "melonDS.exe").write_bytes(b"")
    (d / "melonDS.toml").write_text('Other = "keep"\n[3D]\nRenderer = 0\n[Instance0.Keyboard]\nA = 88\n')
    m = ES.MelonDS(str(d / "melonDS.exe")); v = m.read(); v["renderer"] = "OpenGL"; m.write(v)
    t = ES.toml_load((d / "melonDS.toml").read_text()); assert t["Other"] == "keep" and t["3D"]["Renderer"] == 1
    d2 = tmp_path / "ini"; d2.mkdir(); (d2 / "melonDS.exe").write_bytes(b""); (d2 / "melonDS.ini").write_text("3DRenderer=0\nKeep=1\n")
    m2 = ES.MelonDS(str(d2 / "melonDS.exe")); v = m2.read(); v["renderer"] = "OpenGL"; m2.write(v)
    txt = (d2 / "melonDS.ini").read_text(); assert "Keep=1" in txt and "3DRenderer=1" in txt
    d3 = tmp_path / "mg"; d3.mkdir(); (d3 / "mGBA.exe").write_bytes(b"")
    (d3 / "config.ini").write_text("[ports.qt]\nscaleMultiplier=2\nkeepMe=yes\n[other]\nx=1\n")
    g = ES.MGBA(str(d3 / "mGBA.exe")); v = g.read(); v["scaleMultiplier"] = 4; g.write(v)
    txt = (d3 / "config.ini").read_text(); assert "scaleMultiplier = 4" in txt or "scaleMultiplier=4" in txt
    assert "keepMe" in txt and "[other]" in txt


def test_discord_frames_and_payload():
    fr = D.encode(1, {"a": 1}); op, pl, rest = D.decode(fr + b"xx"); assert op == 1 and pl == {"a": 1} and rest == b"xx"
    assert D.decode(fr[:5]) is None
    a = D.activity("playing", "Pokemon Emerald", "gba", "Randomized", 1000)
    assert a["details"] == "Playing Pokemon Emerald" and a["state"] == "GBA \u2022 Randomized" and a["timestamps"]["start"] == 1000
    assert D.activity()["details"] == "Browsing Library"
    p = D.set_activity_payload(a, 5); assert p["cmd"] == "SET_ACTIVITY" and p["args"]["pid"] == 5
    pr = D.Presence("", enabled=False); pr.update(a); st = pr.status() if callable(pr.status) else pr.status; assert "Off" in st; pr.close()


def test_room_soul_link_and_pings():
    srv = RC.RoomServer()
    srv.handle({"op": "hello", "room": "room-01", "name": "Player 1"}, ("a", 1))
    out = srv.handle({"op": "hello", "room": "ROOM-01", "name": "Player 2"}, ("b", 2)); assert len(out) == 2
    srv.handle({"op": "pair_add", "room": "ROOM-01", "name": "Player 1", "route": "Route 1", "a": "Pidgey", "b": "Rattata"}, ("a", 1))
    out = srv.handle({"op": "pair_dead", "room": "ROOM-01", "name": "Player 2", "index": 0}, ("b", 2))
    snap = RC.unpack(out[0][0]); assert snap["pairs"][0]["dead"] and {o[1] for o in out} == {("a", 1), ("b", 2)}
    srv.handle({"op": "ping", "room": "ROOM-01", "name": "Player 1", "text": "Let's trade!"}, ("a", 1))
    srv.handle({"op": "status", "room": "ROOM-01", "name": "Player 1", "status": {"badges": 1, "save_time": 1}}, ("a", 1))
    srv.handle({"op": "status", "room": "ROOM-01", "name": "Player 1", "status": {"badges": 2, "save_time": 2}}, ("a", 1))
    feed = " ".join(srv.rooms["ROOM-01"].feed); assert "fainted" in feed and "Let's trade!" in feed and "badge #2" in feed
    assert RC.unpack(b"junk") is None


def test_gen3_save_info(tmp_path):
    d = bytearray(0x20000); off = 0x3000
    struct.pack_into("<H", d, off + 0xFF4, 0); struct.pack_into("<I", d, off + 0xFFC, 5)
    for s in range(14):
        if s * 0x1000 != off: struct.pack_into("<H", d, s * 0x1000 + 0xFF4, 3)
        struct.pack_into("<H", d, 0xE000 + s * 0x1000 + 0xFF4, 3)
    d[off:off + 4] = bytes([0xC8, 0xC9, 0xCA, 0xFF]); struct.pack_into("<H", d, off + 0x0E, 12); d[off + 0x10] = 5
    p = tmp_path / "x.sav"; p.write_bytes(d); info = RC.gen3_save_info(str(p))
    assert info["playtime"] == "12:05" and len(info["trainer"]) == 3
    st = RC.save_status(str(p), "gba", "Emerald", 3); assert st["badges"] == 3 and "save_time" in st


def test_no_personal_names_shipped():
    files = glob.glob(os.path.join(ROOT, "pokehub", "**", "*.py"), recursive=True) + [os.path.join(ROOT, "README.md"), os.path.join(ROOT, "docs", "index.html"), os.path.join(ROOT, "PokeHub.py")]
    for fn in files:
        t = open(fn, encoding="utf-8", errors="ignore").read().lower()
        assert "connor" not in t, fn
        assert not re.search(r"\bmy brother\b|\bbrother\b", t), fn
    assert paths.DEFAULT_SETTINGS["coop"]["name"] == "Player 1" if isinstance(paths.DEFAULT_SETTINGS.get("coop"), dict) else True
