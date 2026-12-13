import hashlib, os, struct, zipfile, io, pytest
from pokehub import randomize as RZ, coop as C, emulators as EM


def test_bdsp_options_mapping():
    o = RZ.bdsp_options({"moves_levelup": True, "wild_true_random": False}, 77)
    assert o.seed == 77 and o.moves_levelup and not o.wild_true_random
    from bdsprand.options import Options
    assert Options.from_code(o.code()).seed == 77


def test_nds_options_mapping():
    from ndsrand import core
    o = RZ.nds_options({"starters": False, "random_abilities": True, "starter_custom": "25, 133"}, 99)
    assert o.seed == 99 and not o.starters and o.random_abilities and o.starter_custom == ["25", "133"] or o.starter_custom == [25, 133]
    assert core.options_from_code(core.settings_code(o)).seed == 99


def test_every_exposed_option_is_real():
    for p in ("switch", "ds", "gba"):
        d = RZ.defaults(p); meta = RZ.options_meta(p)
        assert len(meta) >= (12 if p == "gba" else 50)
        for m in meta:
            assert m["key"] in d, (p, m["key"])
            assert m["group"] in RZ.GROUPS, (p, m["group"])
        for name, pre in RZ.presets(p).items():
            assert set(pre) <= set(d), (p, name)
    assert RZ.bdsp_options(RZ.defaults("switch"), 1).seed == 1 and RZ.nds_options(RZ.defaults("ds"), 2).seed == 2


def test_share_code_roundtrip():
    for p in ("switch", "ds", "gba"):
        o = RZ.defaults(p); c = RZ.share_code(p, 123, o)
        assert c.startswith("PHR1-") and RZ.parse_share_code(c) == (p, 123, o)
    assert RZ.parse_share_code("hello") is None and RZ.parse_share_code("PHR1-zzz") is None
    assert RZ.parse_share_code(RZ.bdsp_options({}, 5).code())[:2] == ("switch", 5)


def test_run_nds_calls_engine(tmp_path, monkeypatch):
    rom = tmp_path / "Black 2.nds"; rom.write_bytes(b"ROM")
    import ndsrand.cli as cli
    seen = {}
    def fake(o, src, out, log=print):
        seen["seed"] = o.seed; open(out, "wb").write(open(src, "rb").read() + b"!")
    monkeypatch.setattr(cli, "run", fake)
    out, code = RZ.run_nds(str(rom), {}, 555, log=lambda m: None)
    assert seen["seed"] == 555 and open(out, "rb").read() == b"ROM!" and out.endswith("Black 2 [Random 555].nds") and code.startswith("NDSR1-")
    assert rom.read_bytes() == b"ROM"


def test_run_bdsp_checks_dump_and_installs(tmp_path, monkeypatch):
    with pytest.raises(FileNotFoundError): RZ.run_bdsp(str(tmp_path), {}, 1, str(tmp_path / "R"))
    import bdsprand.randomizer as BR, bdsprand.detect as BD
    monkeypatch.setattr(BD, "detect", lambda folders, **k: {"masterdatas": 1, "personal_masterdatas": 1, "ev_script": 1, "main": 1})
    got = {}
    def fake(folders, opts, out_root=None, ryujinx=False, ryujinx_path=None, progress=print):
        got.update(ryujinx=ryujinx, path=BR.ryujinx_mods_dir(ryujinx_path), seed=opts.seed); return os.path.join(got["path"], "BDSP_Randomizer"), []
    monkeypatch.setattr(BR, "randomize", fake)
    mod, code = RZ.run_bdsp(str(tmp_path), {}, 9, str(tmp_path / "R"))
    assert got["ryujinx"] and got["seed"] == 9 and mod == os.path.join(str(tmp_path / "R"), "mods", "contents", "0100000011d90000", "BDSP_Randomizer")


def test_coop_payload_is_v041_and_installs(tmp_path):
    info = {n: (s, h) for n, s, h in C.payload_info()}
    assert C.VERSION == "0.4.1" and info["subsdk9"][0] == 47967 and info["libbdsp_coop.nro"][0] == 266240
    mod = C.install_coop("127.0.0.1", "27015", "room-01", "Player1", str(tmp_path / "R"))
    assert os.path.isfile(os.path.join(mod, "exefs", "subsdk9")) and os.path.isfile(os.path.join(mod, "romfs", "skyline", "plugins", "libbdsp_coop.nro"))
    ini = open(os.path.join(mod, "romfs", "bdsp_coop.ini")).read(); assert "room=ROOM-01" in ini and "name=Player1" in ini
    with pytest.raises(ValueError): C.install_coop("nope", "27015", "R", "x", str(tmp_path / "R"))


def test_duplicate_names_and_relay():
    assert C.duplicate_names(["Player1", "bro", " player1 "]) == ["Player1"] and C.duplicate_names(["a", "b"]) == []
    assert "Player1" in C.duplicate_warning([("ROOM-01", 0, "Player1"), ("ROOM-01", 1, "player1")])
    assert C.duplicate_warning([("A", 0, "Player1"), ("B", 1, "Player1")]) == ""
    srv = C.start_server(0, None)
    try: assert srv.players() == []
    finally: srv.stop()


def test_emulator_install(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z: z.writestr("melonDS.exe", b"MZ")
    rel = {"assets": [{"name": "melonDS-1.1-windows-aarch64.zip", "browser_download_url": "a"}, {"name": "melonDS-1.1-windows-x86_64.zip", "browser_download_url": "u", "size": 1}]}
    assert EM.latest_asset("melonds", fetch=lambda u: rel)[0] == "u"
    exe = EM.install("melonds", fetch=lambda u: rel, download=lambda u, p: open(p, "wb").write(buf.getvalue()), dest_root=str(tmp_path))
    assert exe.endswith("melonDS.exe") and os.path.isfile(exe)
    with pytest.raises(LookupError) as e: EM.install("ryujinx", fetch=lambda u: {"assets": []}, dest_root=str(tmp_path))
    assert e.value.args[1].startswith("https://")
