import os, pytest
tk = pytest.importorskip("tkinter")
import fakeroms


def test_gui_builds_all_pages(tmp_path, monkeypatch):
    monkeypatch.setenv("POKEHUB_OFFLINE", "1")
    try: root = tk.Tk()
    except tk.TclError: pytest.skip("no display (run under xvfb-run)")
    g = tmp_path / "home" / "Games"; g.mkdir(parents=True)
    (g / "Pokemon Brilliant Diamond [0100000011D90000].nsp").write_bytes(b"")
    fakeroms.nds(str(g / "Pokemon Platinum (USA).nds"))
    (g / "Pokemon FireRed.gba").write_bytes(bytes(fakeroms.gba_rom()[0][:0x1000]))
    from pokehub.gui import PokeHubApp
    app = PokeHubApp(root); app.library.auto_find([str(g)]); app.refresh_all(); root.update()
    assert sorted(x["platform"] for x in app.library.games.values()) == ["ds", "gba", "switch"]
    for p in ("library", "randomizer", "mods", "coop", "saves", "settings"):
        app.show(p); root.update()
    for k in ("switch", "ds", "gba"):
        app.rplat.set(k, True); root.update(); app.cplat.set(k, True); root.update(); app.set_tab.set(k, True); root.update()
    app.set_tab.set("general", True); root.update()
    for k in ("all", "switch", "ds", "gba", "fav"): app.filter.set(k, True); root.update()
    app.quit()
