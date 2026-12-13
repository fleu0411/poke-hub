import json, os, zipfile, pytest
from pokehub import mods as M, presets as PR, paths as P

TID = P.BD_TID


def mk(ryu, name):
    d = ryu / "mods" / "contents" / TID / name / "romfs"; d.mkdir(parents=True); (d / "f").write_text("x")


def test_toggle_and_profiles(tmp_path):
    ryu = tmp_path / "Ryujinx"; mk(ryu, "BDSP_Coop"); mk(ryu, "BDSP_Randomizer"); mk(ryu, "Other")
    (ryu / "games" / TID).mkdir(parents=True)
    (ryu / "games" / TID / "mods.json").write_text(json.dumps({"mods": [{"name": "Other", "path": "x", "enabled": True}]}))
    m = M.ModManager(str(ryu))
    assert [x["name"] for x in m.list_mods(TID)] == ["BDSP_Coop", "BDSP_Randomizer", "Other"]
    m.set_enabled(TID, "Other", False)
    assert not os.path.exists(ryu / "mods/contents" / TID / "Other") and os.path.isdir(ryu / "mods/pokehub_disabled" / TID / "Other")
    assert json.loads((ryu / "games" / TID / "mods.json").read_text())["mods"][0]["enabled"] is False
    on, missing = m.apply_profile("Co-op")
    assert on == ["BDSP_Coop"] and {x["name"]: x["enabled"] for x in m.list_mods(TID)} == {"BDSP_Coop": True, "BDSP_Randomizer": False, "Other": False}
    m.apply_profile("Randomized + Co-op"); assert m.enabled_mods()[TID] == ["BDSP_Coop", "BDSP_Randomizer"]
    m.apply_profile("Vanilla"); assert m.enabled_mods()[TID] == []
    m.set_enabled(TID, "Other", True); m.save_profile("Mine"); assert m.profiles()[0]["Mine"] == {TID: ["Other"]}
    assert m.profiles()[1] == "Mine"; m.delete_profile("Mine"); assert "Mine" not in m.profiles()[0]
    with pytest.raises(ValueError): m.save_profile("  ")


def test_bundle_roundtrip(tmp_path):
    z = tmp_path / "b.zip"
    M.export_bundle(str(z), {TID: ["BDSP_Coop"]}, "Co-op", {"seed": "42", "difficulty": "hard", "options": {"wild": True}},
                    {"mode": "host", "room": "ROOM-01", "name": "Player 1", "ip": "127.0.0.1"})
    names = zipfile.ZipFile(z).namelist(); assert sorted(names) == ["README.txt", "pokehub_bundle.json"]
    d = M.import_bundle(str(z)); assert d["randomizer"]["seed"] == "42" and d["coop"]["room"] == "ROOM-01" and "ip" not in d["coop"]
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as zz: zz.writestr("pokehub_bundle.json", "{}")
    with pytest.raises(ValueError): M.import_bundle(str(bad))


def test_graphics_preset(tmp_path):
    ryu = tmp_path / "Ryujinx"; ryu.mkdir()
    (ryu / "Config.json").write_text(json.dumps({"graphics_backend": "OpenGl", "res_scale": 1, "vsync_mode": "Unbounded", "enable_shader_cache": False, "keep": 7}))
    b = PR.apply_graphics(str(ryu), 3, True, backup_dir=str(tmp_path / "bk"))
    c = json.loads((ryu / "Config.json").read_text())
    assert c == {"graphics_backend": "Vulkan", "res_scale": 3, "vsync_mode": "Switch", "enable_shader_cache": True, "keep": 7}
    assert json.loads(open(b).read())["graphics_backend"] == "OpenGl"
    PR.restore_latest(str(ryu), str(tmp_path / "bk")); assert json.loads((ryu / "Config.json").read_text())["res_scale"] == 1
    (ryu / "Config.json").write_text(json.dumps({"enable_vsync": True})); PR.apply_graphics(str(ryu), 2, False, backup_dir=str(tmp_path / "bk"))
    assert json.loads((ryu / "Config.json").read_text())["enable_vsync"] is False
    with pytest.raises(FileNotFoundError): PR.apply_graphics(str(tmp_path / "none"))


def test_nintendo_status(tmp_path):
    r = tmp_path / "R"; assert P.nintendo_files_status(str(r)) == (False, False)
    (r / "system").mkdir(parents=True); (r / "system" / "prod.keys").write_text("")
    (r / "bis/system/Contents/registered/x.nca").mkdir(parents=True)
    assert P.nintendo_files_status(str(r)) == (True, True)
