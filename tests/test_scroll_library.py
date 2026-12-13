import pytest
tk = pytest.importorskip("tkinter")
import fakeroms
from pokehub import ui as U


def _root():
    try: return tk.Tk()
    except tk.TclError: pytest.skip("no display (run under xvfb-run)")


class Ev:
    def __init__(self, delta=0, num=None): self.delta, self.num = delta, num


def test_wheel_units():
    assert U.wheel_units(Ev(120)) == -3 and U.wheel_units(Ev(-120)) == 3 and U.wheel_units(Ev(num=4)) == -3 and U.wheel_units(Ev(num=5)) == 3
    assert U.wheel_units(Ev(-30)) == 3 and U.wheel_units(Ev(0)) == 0


def test_scroll_target_walks_up_and_skips_native_widgets():
    r = _root()
    sc = U.Scroll(r); sc.pack(fill="both", expand=True)
    card = tk.Frame(sc.inner); card.pack(); lbl = tk.Label(card, text="x"); lbl.pack(); btn = tk.Button(card, text="b"); btn.pack()
    lb = tk.Listbox(sc.inner); lb.pack(); txt = tk.Text(sc.inner, height=2); txt.pack()
    assert U.scroll_target(lbl) is sc and U.scroll_target(btn) is sc and U.scroll_target(card) is sc and U.scroll_target(sc.canvas) is sc
    assert U.scroll_target(lb) is None and U.scroll_target(txt) is None
    assert U.scroll_target(tk.Frame(r)) is None
    r.destroy()


def test_scroll_only_when_content_taller_and_region_accurate():
    r = _root(); r.geometry("400x300")
    sc = U.Scroll(r); sc.pack(fill="both", expand=True)
    tk.Label(sc.inner, text="short").pack(); r.update()
    assert not sc.can_scroll(); sc.scroll(3); r.update(); assert sc.canvas.yview()[0] == 0
    for i in range(60): tk.Label(sc.inner, text=f"row {i}").pack()
    r.update(); r.update()
    assert sc.can_scroll(); sc.scroll(5); r.update(); assert sc.canvas.yview()[0] > 0
    x0, y0, x1, y1 = [int(float(v)) for v in sc.canvas.cget("scrollregion").split()]
    assert y1 == sc.inner.winfo_reqheight()
    r.destroy()


def test_single_root_wheel_binding():
    r = _root(); U.Scroll(r); U.Scroll(r)
    assert r.bind_all("<MouseWheel>").count("on_wheel") == 1
    r.destroy()


def test_library_resize_debounced_and_images_retained(tmp_path, monkeypatch):
    monkeypatch.setenv("POKEHUB_OFFLINE", "1"); r = _root()
    g = tmp_path / "home" / "Games"; g.mkdir(parents=True)
    for n in ("Pokemon Brilliant Diamond [0100000011D90000].nsp", "Pokemon Shining Pearl [010018E011D92000].nsp"): (g / n).write_bytes(b"")
    fakeroms.nds(str(g / "Pokemon Platinum (USA).nds"))
    from pokehub.gui import PokeHubApp
    app = PokeHubApp(r); app.library.auto_find([str(g)]); app.refresh_all(); r.update()
    calls = []; orig = app.refresh_library; app.refresh_library = lambda: (calls.append(1), orig())[1]
    app.cols = 3
    for w in (800, 801, 802, 803, 805, 807): app._lib_resize(w)          # a resize storm...
    for _ in range(40): r.update(); r.after(10)
    import time; time.sleep(0.3); r.update()
    assert len(calls) <= 1                                              # ...1 rebuild at most (cols 3 -> 3 means none)
    n = len(calls); app._lib_resize(800); time.sleep(0.3); r.update(); assert len(calls) == n    # same columns: no rebuild
    app._lib_resize(1400); time.sleep(0.3); r.update(); assert len(calls) == n                    # columns changed: re-gridded in place, no rebuild
    time.sleep(0.5)
    for _ in range(50): r.update(); time.sleep(0.02)                    # let background covers arrive
    labels = []
    def walk(w):
        for c in w.winfo_children():
            if getattr(c, "_game", None): labels.append(c)
            walk(c)
    walk(app.lib_scroll.inner)
    assert len(labels) == 3 and all(l.image is app.photos[l._game] for l in labels if l._game in app.photos)
    assert all(int(l.cget("width")) == 0 or l.cget("image") for l in labels)   # pixel-sized, never "172 characters wide"
    app.quit()
