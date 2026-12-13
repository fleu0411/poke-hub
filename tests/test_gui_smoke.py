import os, pytest
tk = pytest.importorskip("tkinter")


def test_gui_builds_all_tabs(tmp_path):
    try: root = tk.Tk()
    except tk.TclError: pytest.skip("no display (run under xvfb-run)")
    g = tmp_path / "home" / "Games"; g.mkdir(parents=True); (g / "Pokemon Platinum (USA).nds").write_bytes(b"")
    from pokehub.gui import PokeHubApp
    app = PokeHubApp(root); app.library.auto_find([str(g)]); app.refresh_all()
    assert [app.nb.tab(t, "text").strip() for t in app.nb.tabs()] == ["Library", "Randomizer", "Mods & Profiles", "Co-op", "Saves", "Settings"]
    assert len(app.tree.get_children()) == 1
    app.tree.selection_set(app.tree.get_children()[0]); root.update(); app.on_select()
    assert app.d_badge.cget("text") == "DS"
    app.goto_randomize(); assert app.sys_var.get() == "ds" and app.nds_var.get().endswith(".nds")
    for i in range(6): app.nb.select(i); root.update()
    app.quit()
