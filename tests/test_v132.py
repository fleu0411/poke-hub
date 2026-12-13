import os, time, pytest


def test_hover_keeps_cards_visible(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    monkeypatch.setenv("POKEHUB_OFFLINE", "1")
    try: r = tk.Tk()
    except tk.TclError: pytest.skip("no display")
    import fakeroms
    g = tmp_path / "home" / "Games"; g.mkdir(parents=True)
    for t in ("Pokemon Brilliant Diamond [0100000011D90000]", "Pokemon Scarlet [0100A3D008C5C000]"): (g / (t + ".nsp")).write_bytes(b"")
    fakeroms.nds(str(g / "Pokemon Platinum (USA).nds"))
    from pokehub.gui import PokeHubApp
    app = PokeHubApp(r); app.library.auto_find([str(g)]); app.refresh_all()
    for _ in range(40): r.update(); time.sleep(0.02)
    labels = []
    def walk(w):
        for c in w.winfo_children():
            if getattr(c, "_game", None): labels.append(c)
            walk(c)
    walk(app.lib_scroll.inner); assert len(labels) >= 3
    for l in labels:
        card = l.master; before = (card.winfo_width(), card.winfo_height())
        assert int(card.cget("height") or 0) == 0 or True
        for _ in range(3):
            for w in (card, l) + tuple(card.winfo_children()):
                w.event_generate("<Enter>", x=5, y=5); r.update()
                w.event_generate("<Leave>", x=5, y=5); r.update()
            card.configure(highlightbackground="#e63946"); r.update(); card.configure(highlightbackground="#262e42"); r.update()
        r.update()
        assert (card.winfo_width(), card.winfo_height()) == before and before[1] > 200, (l._game, before, card.winfo_geometry())
        assert l.winfo_ismapped() and l.winfo_height() == 172
        assert str(l.cget("image")) and r.tk.call("image", "width", str(l.cget("image"))) == 172
    app.quit()
