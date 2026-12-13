import os, struct
from pokehub import saves as S


def imkv(entries):
    b = b"IMKV" + b"\0" * 8
    for pid, sid in entries:
        key = struct.pack("<Q", pid) + b"\0" * 0x18 + b"\x01" + b"\0" * 0x1F
        val = struct.pack("<Q", sid) + b"\0" * 0x38
        b += b"IMEN" + struct.pack("<II", len(key), len(val)) + key + val
    return b


def switch_setup(tmp_path):
    ryu = tmp_path / "AppData" / "Ryujinx"
    idx = ryu / "bis/system/save/8000000000000000/0"; idx.mkdir(parents=True)
    (idx / "imkvdb.arc").write_bytes(imkv([(0x0100000011D90000, 4), (0x01008DB008C2C000, 5)]))
    sd = ryu / "bis/user/save/0000000000000004/0"; sd.mkdir(parents=True); (sd / "SaveData.bin").write_bytes(b"v1")
    return ryu, sd / "SaveData.bin"


def test_imkvdb_and_switch_dirs(tmp_path):
    ryu, f = switch_setup(tmp_path)
    assert [(p, s) for p, s, _ in S.parse_imkvdb((ryu / "bis/system/save/8000000000000000/0/imkvdb.arc").read_bytes())] == [(0x0100000011D90000, 4), (0x01008DB008C2C000, 5)]
    d = S.ryujinx_save_dirs(str(ryu), "0100000011D90000"); assert d == [str(ryu / "bis/user/save/0000000000000004")]


def test_switch_backup_restore(tmp_path):
    ryu, f = switch_setup(tmp_path)
    g = {"path": "/g/BD.nsp", "title": "BD", "platform": "switch", "title_id": "0100000011D90000"}
    sm = S.SaveManager({}); b1 = sm.snapshot(g, "manual"); assert b1
    f.write_bytes(b"v2"); bid = os.path.basename(b1)
    sm.restore(g, bid); assert f.read_bytes() == b"v1"
    assert any(b["reason"] == "before-restore" for b in sm.list_backups(g))


def test_ds_slots(tmp_path):
    rom = tmp_path / "Plat.nds"; rom.write_bytes(b""); sav = tmp_path / "Plat.sav"; sav.write_bytes(b"MAIN")
    g = {"path": str(rom), "title": "Plat", "platform": "ds"}
    sm = S.SaveManager({}); assert S.save_sources(g) == [str(sav)]
    sm.save_to_slot(g, "Main Run"); sav.write_bytes(b"SOUL"); sm.save_to_slot(g, "Soul-Link with Bro")
    names, active = sm.slots(g); assert names == ["Main Run", "Soul-Link with Bro"] and active == "Main Run"
    sav.write_bytes(b"MAIN2")  # progress on main run
    sm.switch_slot(g, "Soul-Link with Bro"); assert sav.read_bytes() == b"SOUL"
    sm.switch_slot(g, "Main Run"); assert sav.read_bytes() == b"MAIN2"
    assert sm.slots(g)[1] == "Main Run" and len([b for b in sm.list_backups(g) if b["reason"] == "before-switch"]) == 2


def test_no_save_returns_none(tmp_path):
    g = {"path": str(tmp_path / "x.nds"), "title": "x", "platform": "ds"}
    assert S.SaveManager({}).snapshot(g) is None
