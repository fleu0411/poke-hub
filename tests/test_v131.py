import os, time, pytest
import fakeroms


def _app(tmp_path, monkeypatch, n=3):
    tk = pytest.importorskip("tkinter")
    monkeypatch.setenv("POKEHUB_OFFLINE", "1")
    try: r = tk.Tk()
    except tk.TclError: pytest.skip("no display")
    g = tmp_path / "home" / "Games"; g.mkdir(parents=True)
    for i, t in enumerate(("Pokemon Brilliant Diamond [0100000011D90000]", "Pokemon Shining Pearl [010018E011D92000]", "Pokemon Scarlet [0100A3D008C5C000]", "Pokemon Violet [01008F6008C5E000]")[:n]):
        (g / (t + ".nsp")).write_bytes(b"")
    from pokehub.gui import PokeHubApp
    app = PokeHubApp(r); app.library.auto_find([str(g)]); app.refresh_all(); r.update()
    return r, app


def _labels(app):
    out = []
    def walk(w):
        for c in w.winfo_children():
            if getattr(c, "_game", None): out.append(c)
            walk(c)
    walk(app.lib_scroll.inner); return out


def _settle(r, k=60):
    for _ in range(k): r.update(); time.sleep(0.02)


def _ok(app):
    for l in _labels(app):
        im = str(l.cget("image")); assert im and app.root.tk.call("image", "width", im) == 172, l._game   # always a real 172px image


def test_cover_states_never_blank(tmp_path, monkeypatch):
    from pokehub import art
    r, app = _app(tmp_path, monkeypatch); _ok(app)                                    # placeholder from frame 0
    _settle(r); _ok(app); g = list(app.library.games.values())[0]
    for bad in (b"", b"<html>404 Not Found</html>", b"\x89PNG\r\n\x1a\n trunc"):       # corrupt cache variants
        p = os.path.join(art.cache_dir(), art.key(g["path"]) + "_box.png"); os.makedirs(art.cache_dir(), exist_ok=True); open(p, "wb").write(bad)
        assert art.cover(g, (172, 172)).size == (172, 172) and not os.path.exists(p)  # falls back to generated cover and deletes the bad file
        app.photos.clear(); app.refresh_library(); _ok(app); _settle(r); _ok(app)
    from PIL import Image
    Image.new("RGB", (300, 300), (200, 10, 10)).save(os.path.join(art.cache_dir(), art.key(g["path"]) + "_box.png"))   # valid cached art
    app.photos.clear(); app.refresh_library(); _settle(r); _ok(app)
    assert all(l.image is app.photos[l._game] for l in _labels(app))
    app.quit()


def test_failed_load_falls_back(tmp_path, monkeypatch):
    from pokehub import art
    r, app = _app(tmp_path, monkeypatch); _settle(r)
    monkeypatch.setattr(art, "cover", lambda *a, **k: 1 / 0)
    app.photos.clear(); app.loading.clear(); app.refresh_library(); _settle(r); _ok(app)
    assert all(l._game in app.photos for l in _labels(app))                           # fallback cover applied, no stuck "Loading..."
    app.quit()


def test_resize_storm_keeps_images(tmp_path, monkeypatch):
    r, app = _app(tmp_path, monkeypatch, 4); _settle(r)
    before = {id(l) for l in _labels(app)}
    for w in (500, 900, 1400, 700, 1000, 450, 1600, 800) * 3: app._lib_resize(w); app._apply_cols(w); r.update()
    _settle(r); _ok(app)
    assert {id(l) for l in _labels(app)} == before                                    # same widgets: nothing destroyed or rebuilt on resize
    assert all(l.image is app.photos[l._game] for l in _labels(app))
    for _ in range(5): app.refresh_library(); _ok(app)                                 # rebuild storm
    _settle(r); _ok(app); assert len(app._keep) >= len(app.photos)
    app.quit()


def test_continue_and_library_share_valid_images(tmp_path, monkeypatch):
    r, app = _app(tmp_path, monkeypatch)
    g = list(app.library.games.values())[0]; app.library.record_play(g["path"], 300)
    app.refresh_library(); _settle(r); _ok(app)
    ls = [l for l in _labels(app) if l._game == g["path"]]
    assert len(ls) == 2 and ls[0].image is ls[1].image is app.photos[g["path"]]       # hero card + grid card, one live image
    app.quit()


def test_cards_fit_measured_width(tmp_path, monkeypatch):
    r, app = _app(tmp_path, monkeypatch, 4); _settle(r)
    app._lib_w = 1000; app._placed = None; app._place_cards(); r.update()
    cards = [c for _, cs in app._cards for c in cs]; need = max(c.winfo_reqwidth() for c in cards) + 14
    assert app.cols == max(1, (1000 - 8) // max(196, max(c.winfo_reqwidth() for c in cards)) + 0) or app.cols <= (1000 - 8) // need
    app.quit()
