import os, time, pytest
from pokehub import updater as UPD

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_semver_and_check():
    assert UPD.parse("v1.3.0") == (1, 3, 0) and UPD.parse("1.10") == (1, 10, 0) and UPD.parse(None) == (0, 0, 0)
    assert UPD.is_newer("v1.10.0", "1.9.9") and not UPD.is_newer("v1.3.0", "1.3.0") and not UPD.is_newer("v1.2.9", "1.3.0")
    rel = {"tag_name": "v9.0.0", "html_url": "https://x/rel"}
    assert UPD.check(fetch=lambda u: rel, current="1.3.0") == ("v9.0.0", "https://x/rel")
    assert UPD.check(fetch=lambda u: {"tag_name": "v1.3.0"}, current="1.3.0") is None
    assert UPD.check(fetch=lambda u: {"tag_name": "v9.0.0", "prerelease": True}) is None
    assert UPD.check(fetch=lambda u: 1 / 0) is None and UPD.check(fetch=lambda u: {"message": "rate limited"}) is None


def test_icon_assets():
    from PIL import Image
    png = Image.open(os.path.join(ROOT, "pokehub", "assets", "pokehub.png")); assert png.size == (256, 256) and png.mode == "RGBA"
    ico = Image.open(os.path.join(ROOT, "pokehub", "assets", "pokehub.ico")); assert (16, 16) in ico.info["sizes"] and (256, 256) in ico.info["sizes"]
    assert Image.open(os.path.join(ROOT, "docs", "favicon.png")).size == (64, 64)
    assert 'rel="icon"' in open(os.path.join(ROOT, "docs", "index.html")).read()


def _root():
    tk = pytest.importorskip("tkinter")
    try: return tk, tk.Tk()
    except tk.TclError: pytest.skip("no display")


def test_badge_case():
    tk, r = _root()
    from pokehub.ui import BadgeCase
    b = BadgeCase(r, 0); b.pack(); r.update()
    for n, filled in ((0, 0), (4, 4), (8, 8), (12, 8), ("x", 0)):
        b.set(n); fills = [b.canvas.itemcget(i, "fill") for i in b.canvas.find_all() if b.canvas.type(i) == "polygon"]
        assert sum(1 for x in fills if x and x != "#05070b") == filled and b.pill.cget("text") == f"{filled} / 8 Badges"
    r.destroy()


def test_continue_playing_card(tmp_path, monkeypatch):
    monkeypatch.setenv("POKEHUB_OFFLINE", "1"); tk, r = _root()
    g = tmp_path / "home" / "Games"; g.mkdir(parents=True); (g / "Pokemon Brilliant Diamond [0100000011D90000].nsp").write_bytes(b"")
    from pokehub.gui import PokeHubApp
    app = PokeHubApp(r); app.library.auto_find([str(g)]); app.refresh_library(); r.update()
    has = lambda: any(getattr(w, "_continue", None) for w in app.lib_scroll.inner.winfo_children())
    assert not has()                                                    # never played: no card
    game = list(app.library.games.values())[0]; app.library.record_play(game["path"], 600) if hasattr(app.library, "record_play") else game.update(last_played=time.time(), playtime=600)
    app.refresh_library(); r.update(); assert has()
    app.filter.set("ds", True); r.update(); assert not has()            # only on the All view
    app.quit()
