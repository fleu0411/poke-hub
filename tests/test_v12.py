import os, struct, pytest
from pokehub import invite as INV, roomcoop as RC, overworld as OW, gba_overworld as GBO, nds_overworld as NDO, party as PT, sprites as SPR, upnp as UP


def test_invite_roundtrip_all_platforms():
    for p in ("switch", "ds", "gba"):
        code = INV.encode(p, "73.12.200.5", 27016, "pikachu99")
        assert code.startswith("POKE-") and len(code) == 24 and INV.decode(code, "pikachu99") == (p, "73.12.200.5", 27016)
        assert INV.decode(code.lower().replace("-", " "), "pikachu99")[0] == p          # typing-friendly
    with pytest.raises(ValueError, match="Wrong password"): INV.decode(INV.encode("gba", "1.2.3.4", 1, "right"), "wrong")
    for bad in ("", "POKE-1234", "POKE-UUUU-UUUU-UUUU-UUUU", "hello world"):
        with pytest.raises(ValueError): INV.decode(bad, "x")
    with pytest.raises(ValueError): INV.encode("ds", "1.2.3.4", 1, "")
    assert INV.room_code("abc") == INV.room_code("abc") != INV.room_code("abd") and len(INV.room_code("abc")) <= 8


def test_public_ip_fallbacks():
    calls = []
    def fetch(u):
        calls.append(u)
        if "ipify" in u: raise OSError("down")
        return "8.8.4.4"
    assert INV.public_ip(fetch=fetch) == "8.8.4.4" and len(calls) == 2
    assert INV.public_ip(fetch=lambda u: "<html>") is None


def test_upnp_parsing():
    assert UP.parse_location(b"HTTP/1.1 200 OK\r\nLOCATION: http://192.168.1.1:5000/desc.xml\r\n\r\n") == "http://192.168.1.1:5000/desc.xml"
    xml = "<root><service><serviceType>urn:schemas-upnp-org:service:WANIPConnection:1</serviceType><controlURL>/ctl/IPConn</controlURL></service></root>"
    assert UP.parse_control(xml, "http://192.168.1.1:5000/desc.xml") == ("http://192.168.1.1:5000/ctl/IPConn", "urn:schemas-upnp-org:service:WANIPConnection:1")
    assert "AddPortMapping" in UP.soap_add(27016, "UDP", "192.168.1.5", UP.SERVICES[0])
    assert UP.open_port(1, "127.0.0.1", timeout=0.2)[0] in (True, False)


def test_room_password_and_pos_party_relay():
    srv = RC.RoomServer(password="secret"); good, bad = INV.pw_hash("secret"), INV.pw_hash("nope")
    out = srv.handle({"op": "hello", "room": "R", "name": "Player 2", "pw": bad}, ("b", 2))
    assert RC.unpack(out[0][0])["op"] == "error" and "R" not in srv.rooms
    srv.handle({"op": "hello", "room": "R", "name": "Player 1", "pw": good}, ("a", 1)); srv.handle({"op": "hello", "room": "R", "name": "Player 2", "pw": good}, ("b", 2))
    srv.handle({"op": "pos", "room": "R", "name": "Player 1", "pw": good, "pos": {"group": 3, "num": 1, "x": 10, "y": 7, "face": 2}}, ("a", 1))
    out = srv.handle({"op": "party", "room": "R", "name": "Player 1", "pw": good, "party": [{"species": 6, "level": 36}] * 8}, ("a", 1))
    snap = RC.unpack(out[0][0]); me = snap["members"]["Player 1"]
    assert me["pos"]["x"] == 10 and len(me["party"]) == 6 and {o[1] for o in out} == {("a", 1), ("b", 2)}
    assert RC.RoomServer().handle({"op": "hello", "room": "R", "name": "X"}, ("c", 3))   # no password = open room


def test_lua_scripts_and_game_tables(tmp_path):
    for mod, codes in ((GBO, {"BPRE", "BPGE", "BPEE", "AXVE", "AXPE"}), (NDO, {"ADAE", "APAE", "CPUE", "IPKE", "IPGE", "IRBO", "IRAO", "IREO", "IRDO"})):
        assert set(mod.GAMES) == codes
        p = mod.install(str(tmp_path), "C:\\Users\\x\\PokeHub\\coop_bridge"); txt = open(p).read()
        assert "%BRIDGE%" not in txt and "C:/Users/x/PokeHub/coop_bridge" in txt and txt.count("(") == txt.count(")")
        for c in (codes if mod is GBO else NDO.POSITION): assert c in txt
    g = open(os.path.join(tmp_path, GBO.SCRIPT)).read()
    assert "callbacks:add" in g and "emu:read8(0x080000AC" in g and "emu:write" not in g            # read-only
    n = open(os.path.join(tmp_path, NDO.SCRIPT)).read()
    assert "gui.box" in n and "memory.write" not in n and "0x023FFE0C" in n


def test_bridge_parsing(tmp_path):
    raw = PT.gen3_encode(6, 36, 90, 120) + PT.gen3_encode(280, 20, 50, 50, pid=0x0BADF00D) + bytes(400)   # Charizard + Torchic (internal 280)
    st = OW.parse("BPRE 3 1 10 7 2 120\n" + raw.hex() + "\n")
    assert st["code"] == "BPRE" and st["pos"] == {"group": 3, "num": 1, "x": 10, "y": 7, "face": 2}
    party = GBO.party_from(st); assert [m["name"] for m in party] == ["Charizard", "Torchic"] and party[0]["level"] == 36 and party[0]["hp"] == 90
    assert OW.parse("CPUE -1 0 -1 -1 0 9\n\n")["pos"] is None and OW.parse("garbage") is None and OW.parse("BPRE 1 1 1 1 1\nzz")["party_hex"] == ""
    b = OW.Bridge(str(tmp_path)); open(os.path.join(str(tmp_path), "me.txt"), "w").write("BPEE 0 9 4 5 1 2\n\n")
    assert b.read()["pos"]["num"] == 9
    b.write_partner("Player 2", {"group": 0, "x": 4, "y": 6}); assert open(os.path.join(str(tmp_path), "partner.txt")).read() == "Player_2 0 4 6\n"
    b.write_partner("x", None); assert not os.path.exists(os.path.join(str(tmp_path), "partner.txt"))
    assert OW.same_map({"group": 1, "num": 2}, {"group": 1, "num": 2}) and not OW.same_map({"group": 1, "num": 2}, None)


def test_party_decoders(tmp_path):
    m = PT.gen3_mon(PT.gen3_encode(25, 12, 30, 33)); assert m["name"] == "Pikachu" and m["level"] == 12 and not m["shiny"]
    bad = bytearray(PT.gen3_encode(25, 12, 30, 33)); bad[40] ^= 0xFF; assert PT.gen3_mon(bytes(bad)) is None   # checksum protects
    assert PT.gen3_mon(PT.gen3_encode(25, 5, 1, 1, pid=0x00000000 | 7, otid=7))["shiny"]
    sav = bytearray(0x400000 // 8)
    for size in (236, 220):
        blob = bytearray(0x20000); off = 0x1000
        mons = [PT.gen45_encode(n, lv, 20, 30, pid=0x1000 * (i + 3) + 1, size=size) for i, (n, lv) in enumerate(((393, 15), (396, 9), (448, 50)))]
        for i, mb in enumerate(mons): blob[off + i * size:off + (i + 1) * size] = mb
        p = tmp_path / f"g{size}.sav"; p.write_bytes(bytes(blob))
        assert [(x["name"], x["level"]) for x in PT.gen45_save_party(str(p))] == [("Piplup", 15), ("Starly", 9), ("Lucario", 50)]
    s3 = bytearray(0x20000)
    for sec in range(14): struct.pack_into("<HxxI", s3, sec * 0x1000 + 0xFF4, sec, 5)
    off = 1 * 0x1000; struct.pack_into("<I", s3, off + 0x34, 1); s3[off + 0x38:off + 0x38 + 100] = PT.gen3_encode(4, 8, 20, 22)
    p3 = tmp_path / "fr.sav"; p3.write_bytes(bytes(s3)); assert [x["name"] for x in PT.gen3_save_party(str(p3))] == ["Charmander"]
    rel = {"mons": [{"species": 387, "level": 5, "hp": 20, "maxhp": 20, "shiny": True, "egg": False}, None]}
    assert PT.bdsp_party(rel) == [{"species": 387, "name": "Turtwig", "level": 5, "hp": 20, "maxhp": 20, "shiny": True, "egg": False}]


def test_sprites_cache_and_fallback(tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.delenv("POKEHUB_OFFLINE", raising=False)
    src = Image.new("RGBA", (96, 96)); [src.putpixel((x, y), (255, 0, 0, 255)) for x in range(40, 56) for y in range(30, 62)]
    import io; buf = io.BytesIO(); src.save(buf, "PNG"); got = []
    im = SPR.get(6, True, 40, fetch=lambda u: (got.append(u), buf.getvalue())[1])
    assert got == [SPR.url(6, True)] and "shiny/6.png" in got[0] and im.size == (40, 40) and os.path.isfile(SPR.cache_path(6, True))
    assert im.getpixel((20, 20))[3] == 255 and im.getpixel((0, 0))[3] == 0          # trimmed + nearest scaled
    assert SPR.get(6, True, 40, fetch=lambda u: 1 / 0).size == (40, 40)              # cached: no fetch
    assert SPR.get(0).size == (40, 40) and SPR.get(25, fetch=lambda u: 1 / 0).getpixel((20, 4))[3] == 255   # Poke Ball fallback


def test_privacy_still_clean():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for d, _, fs in os.walk(os.path.join(root, "pokehub")):
        for fn in fs:
            if fn.endswith((".py", ".lua")):
                t = open(os.path.join(d, fn), encoding="utf-8", errors="ignore").read().lower(); assert "connor" not in t and "brother" not in t, fn
