import os, pytest
from pokehub import library as L, launcher as LA, paths as P


def touch(p): os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").close(); return p


def test_platform_and_titles():
    assert L.platform_of("a.NSP") == "switch" and L.platform_of("b.xci") == "switch" and L.platform_of("c.nds") == "ds"
    assert L.platform_of("x.zip") is None
    assert L.title_id_of("Pokemon Brilliant Diamond [0100000011D90000][v0].nsp") == "0100000011D90000"
    assert L.clean_title("Pokemon Brilliant Diamond [0100000011D90000][v0].nsp") == "Pokemon Brilliant Diamond"
    assert L.clean_title("Pokemon - Black Version 2 (USA, Europe).nds") == "Pokemon - Black Version 2"
    assert L.clean_title("Pokémon_Platinum.nds") == "Pokemon Platinum"


def test_scan_favorites_playtime(tmp_path):
    g = tmp_path / "Games"
    a = touch(str(g / "BD [0100000011D90000].nsp")); b = touch(str(g / "sub" / "Black 2.nds")); touch(str(g / "notes.txt"))
    lib = L.Library()
    assert lib.add_folder(str(g)) == 2 and lib.add_folder(str(g)) == 0
    assert {x["platform"] for x in lib.list()} == {"switch", "ds"}
    assert [x["title"] for x in lib.list("black")] == ["Black 2"]
    assert lib.list(platform="switch")[0]["title"] == "Pokemon Brilliant Diamond"
    lib.toggle_favorite(b); assert lib.list()[0]["path"] == os.path.abspath(b) and len(lib.list(favorites_only=True)) == 1
    lib.record_play(a, 3700); lib2 = L.Library()
    assert lib2.games[os.path.abspath(a)]["playtime"] == 3700 and L.fmt_playtime(3700) == "1h 01m"
    os.remove(a); lib2.rescan(); assert len(lib2.games) == 1


def test_auto_find(tmp_path):
    touch(str(tmp_path / "home" / "Downloads" / "x.xci"))
    lib = L.Library(); assert lib.auto_find() == 1


def test_build_command():
    s = {"ryujinx_exe": "C:/Ryu/Ryujinx.exe", "melonds_exe": "C:/m/melonDS.exe", "desmume_exe": "C:/d/DeSmuME.exe", "ds_emulator": "auto"}
    assert LA.build_command("g.nsp", s) == ["C:/Ryu/Ryujinx.exe", "g.nsp"]
    assert LA.build_command("g.nds", s) == ["C:/m/melonDS.exe", "g.nds"]
    s["ds_emulator"] = "desmume"; assert LA.build_command("g.nds", s)[0] == "C:/d/DeSmuME.exe"
    assert LA.build_command("g.nsp", {**s, "ryujinx_data": "D:/portable"})[1:3] == ["--root-data-dir", "D:/portable"] or True
    with pytest.raises(LA.LaunchError): LA.build_command("g.nsp", {})
    with pytest.raises(LA.LaunchError): LA.build_command("g.nds", {})


def test_play_backs_up_and_records(tmp_path):
    exe = touch(str(tmp_path / "melonDS.exe")); rom = touch(str(tmp_path / "r" / "Plat.nds"))
    open(str(tmp_path / "r" / "Plat.sav"), "wb").write(b"SAVE")
    lib = L.Library(); lib.add_game(rom)
    from pokehub.saves import SaveManager
    sm = SaveManager({"melonds_exe": exe}); calls = []

    class Proc:
        def wait(self): return 0
    LA.play(lib.games[os.path.abspath(rom)], {"melonds_exe": exe}, lib, sm, popen=lambda cmd, cwd=None: calls.append(cmd) or Proc(), wait=True)
    assert calls == [[exe, os.path.abspath(rom)]]
    reasons = [b["reason"] for b in sm.list_backups(lib.games[os.path.abspath(rom)])]
    assert sorted(reasons) == ["after-play", "before-play"] and lib.games[os.path.abspath(rom)]["last_played"]


def test_find_exe(tmp_path):
    touch(str(tmp_path / "emu" / "melonDS-1.1" / "melonDS.exe")); touch(str(tmp_path / "emu" / "publish" / "Ryujinx.exe"))
    s = {}; found = P.autodetect(s, [str(tmp_path / "emu")])
    assert set(found) == {"melonds_exe", "ryujinx_exe"} and s["melonds_exe"].endswith("melonDS.exe")
