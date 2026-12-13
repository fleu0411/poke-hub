"""PokeHub window: sidebar + Library | Randomizer | Mods & Profiles | Co-op | Saves | Settings | Now Playing."""
import os, queue, subprocess, sys, threading, time, traceback, webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import VERSION
from . import paths as P, library as LIB, launcher as LA, saves as SV, mods as MD, randomize as RZ, emulators as EM
from . import art, emusettings as ES, embedder as EMB, discord_rpc as DRPC, roomcoop as RC, crashlog as CL
from .ui import *  # noqa: F401,F403  (palette + widgets)
from . import ui as U

REASONS = {"before-play": "Before playing", "after-play": "After playing", "manual": "Manual backup",
           "before-restore": "Before a restore", "before-switch": "Before switching slots"}
CARD_W, COVER = 196, 172
NAV = [("library", "Library", "\u25A6"), ("randomizer", "Randomizer", "\u2684"), ("mods", "Mods & Profiles", "\u2726"),
       ("coop", "Co-op", "\u21C4"), ("saves", "Saves", "\u2B07"), ("settings", "Settings", "\u2699")]


def open_path(p):
    if not p: return
    if not os.path.exists(p): os.makedirs(p, exist_ok=True)
    if sys.platform == "win32": os.startfile(p)  # noqa
    else: subprocess.Popen(["xdg-open", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class PokeHubApp:
    def __init__(self, root=None):
        self.settings = P.load_settings()
        try: P.autodetect(self.settings); P.save_settings(self.settings)
        except Exception: pass
        self.library = LIB.Library(); self.saves = SV.SaveManager(self.settings)
        self.q = queue.Queue(); self.server = None; self.popup = None; self.room_server = None; self.room_client = None
        self.photos, self.loading, self.fetched = {}, set(), set(); self.session = None; self.cols = 0
        self.presence = DRPC.Presence(self.settings.get("discord_client_id"), self.settings.get("discord_rpc_enabled"))
        self.root = root or tk.Tk(); r = self.root
        r.title(f"PokeHub {VERSION}"); r.configure(bg=BG)
        r.geometry(f"{min(1320, r.winfo_screenwidth() - 40)}x{min(860, r.winfo_screenheight() - 80)}"); r.minsize(1040, 680)
        U.style(r)
        CL.install(r, lambda text, path: r.after(0, lambda: self.crash_dialog(text, path)))
        self.side = tk.Frame(r, bg=SIDEBAR, width=212); self.side.pack(side="left", fill="y"); self.side.pack_propagate(False)
        logo = tk.Frame(self.side, bg=SIDEBAR, pady=22, padx=20); logo.pack(fill="x")
        tk.Label(logo, text="Poke", bg=SIDEBAR, fg=FG, font=f(21, True)).pack(side="left")
        tk.Label(logo, text="Hub", bg=SIDEBAR, fg=SWITCH, font=f(21, True)).pack(side="left")
        tk.Label(self.side, text=f"v{VERSION}  \u00B7  Switch \u00B7 DS \u00B7 GBA", bg=SIDEBAR, fg=DIM, font=f(9), anchor="w", padx=22).pack(fill="x", pady=(0, 14))
        self.nav = {}
        for key, text, icon in NAV + [("playing", "Now Playing", "\u25B6")]:
            b = tk.Frame(self.side, bg=SIDEBAR, cursor="hand2"); bar = tk.Frame(b, bg=SIDEBAR, width=4); bar.pack(side="left", fill="y")
            l = tk.Label(b, text=f"  {icon}   {text}", bg=SIDEBAR, fg=MUTED, font=f(11, True), anchor="w", pady=11, padx=12); l.pack(side="left", fill="x", expand=True)
            for w in (b, l): w.bind("<Button-1>", lambda e, k=key: self.show(k))
            self.nav[key] = (b, bar, l)
            if key != "playing": b.pack(fill="x", padx=(0, 10))
        self.chips = tk.Frame(self.side, bg=SIDEBAR, padx=16, pady=16); self.chips.pack(side="bottom", fill="x")
        main = tk.Frame(r, bg=BG); main.pack(side="left", fill="both", expand=True)
        self.status = tk.Label(main, text="Ready.", bg=SIDEBAR, fg=MUTED, font=f(9), anchor="w", padx=18, pady=7); self.status.pack(side="bottom", fill="x")
        self.content = tk.Frame(main, bg=BG); self.content.pack(fill="both", expand=True)
        self.pages = {}
        for key, *_ in NAV + [("playing", "", "")]:
            pg = tk.Frame(self.content, bg=BG, padx=28 if key != "playing" else 0, pady=22 if key != "playing" else 0)
            pg.place(relx=0, rely=0, relwidth=1, relheight=1); self.pages[key] = pg
        self.build_library(); self.build_randomizer(); self.build_mods(); self.build_coop(); self.build_saves(); self.build_settings(); self.build_playing()
        self.refresh_all(); self.show("library")
        r.bind("<Control-f>", lambda e: (self.show("library"), self.search.focus_set())); r.bind("<F5>", lambda e: self.rescan())
        r.bind("<Escape>", lambda e: self.exit_fullscreen())
        r.protocol("WM_DELETE_WINDOW", self.quit); r.after(100, self._poll); r.after(1000, self._tick)

    # ------------------------------------------------------------ helpers
    def show(self, key):
        if key == "playing" and not self.session: return
        self.page = key; CL.context["tab"] = key
        for k, (b, bar, l) in self.nav.items():
            on = k == key
            for w in (b, l): w.configure(bg=CARD if on else SIDEBAR)
            bar.configure(bg=(SWITCH if on else SIDEBAR)); l.configure(fg=FG if on else MUTED)
        self.pages[key].tkraise()
        if key != "playing": self.presence_update()

    def say(self, text, color=MUTED): self.status.configure(text=text, fg=color)
    def call(self, fn, *a): self.q.put((fn, a))

    def _poll(self):
        try:
            while True:
                fn, a = self.q.get_nowait(); fn(*a)
        except queue.Empty: pass
        self.root.after(80, self._poll)

    def bg(self, work, done=None, fail=None):
        def run():
            try: res = work()
            except Exception as e:  # noqa: BLE001
                traceback.print_exc(); self.call(fail or (lambda ex: self.error(str(ex))), e); return
            if done: self.call(done, res)
        threading.Thread(target=run, daemon=True).start()

    def error(self, msg, title="Oops"): self.say(msg, ERR); messagebox.showerror(title, msg, parent=self.root)
    def ryu_dir(self): return P.ryujinx_data_dir(self.settings)
    def save_settings(self): P.save_settings(self.settings)

    def refresh_all(self):
        self.refresh_chips(); self.refresh_library(); self.refresh_mods(); self.refresh_saves_games(); self.refresh_settings()

    def refresh_chips(self):
        for w in self.chips.winfo_children(): w.destroy()
        s = self.settings; keys, fw = P.nintendo_files_status(self.ryu_dir())
        tk.Label(self.chips, text="SETUP", bg=SIDEBAR, fg=DIM, font=f(8, True), anchor="w").pack(fill="x", pady=(0, 4))
        for name, ok in (("Ryujinx", bool(s.get("ryujinx_exe"))), ("DS emulator", bool(s.get("melonds_exe") or s.get("desmume_exe"))),
                         ("GBA emulator", bool(s.get("mgba_exe") or s.get("vbam_exe"))), ("Switch keys", keys), ("Firmware", fw)):
            l = tk.Label(self.chips, text=("\u25CF  " if ok else "\u25CB  ") + name, bg=SIDEBAR, fg=OK if ok else ERR, font=f(9, True), anchor="w", cursor="hand2")
            l.pack(fill="x", pady=1); l.bind("<Button-1>", lambda e: self.show("settings"))

    # ------------------------------------------------------------ Library
    def build_library(self):
        t = self.pages["library"]
        top = tk.Frame(t, bg=BG); top.pack(fill="x")
        h = tk.Frame(top, bg=BG); h.pack(side="left", fill="x", expand=True)
        tk.Label(h, text="Library", bg=BG, fg=FG, font=f(22, True), anchor="w").pack(fill="x")
        tk.Label(h, text="Your Switch, DS and GBA games. Pick one and press Play.", bg=BG, fg=MUTED, font=f(11), anchor="w").pack(fill="x")
        acts = tk.Frame(top, bg=BG); acts.pack(side="right")
        button(acts, "Auto-Find Games", self.auto_find, "primary").pack(side="left", padx=4)
        button(acts, "+ Folder", self.add_folder).pack(side="left", padx=4)
        button(acts, "+ Game", self.add_one).pack(side="left", padx=4)
        self.emu_banner = tk.Frame(t, bg="#2a2210", padx=16, pady=10, highlightthickness=1, highlightbackground="#5a4a1c")
        self.emu_lbl = tk.Label(self.emu_banner, bg="#2a2210", fg=WARN, font=f(10, True), anchor="w"); self.emu_lbl.pack(side="left")
        button(self.emu_banner, "Set Up Emulators", lambda: (self.show("settings"), self.set_tab.set("general", True)), "primary", "sm").pack(side="right")
        bar = tk.Frame(t, bg=BG); bar.pack(fill="x", pady=(16, 10)); self.lib_bar = bar
        sb = tk.Frame(bar, bg=CARD2, highlightthickness=1, highlightbackground=LINE); sb.pack(side="left")
        tk.Label(sb, text=" \u2315 ", bg=CARD2, fg=MUTED, font=f(12)).pack(side="left")
        self.q_var = tk.StringVar(); self.q_var.trace_add("write", lambda *a: self.refresh_library())
        self.search = tk.Entry(sb, textvariable=self.q_var, width=26, bg=CARD2, fg=FG, insertbackground=FG, relief="flat", font=f(11)); self.search.pack(side="left", ipady=6, padx=(0, 8))
        self.filter = Segmented(bar, [("all", "All"), ("switch", "Switch"), ("ds", "DS"), ("gba", "GBA"), ("fav", "\u2605 Favorites")],
                                lambda k: self.refresh_library(), colors={"switch": SWITCH, "ds": DS, "gba": GBA, "fav": "#b45309"})
        self.filter.pack(side="left", padx=16)
        button(bar, "\u21BB Rescan", self.rescan, "ghost", "sm").pack(side="right")
        self.lib_scroll = Scroll(t); self.lib_scroll.pack(fill="both", expand=True)
        self._rz_job = None; self._blank = tk.PhotoImage(master=self.root, width=COVER, height=COVER)
        self.lib_scroll.canvas.bind("<Configure>", lambda e: self._lib_resize(e.width), add="+")

    def _lib_resize(self, w):
        """Debounced; only rebuilds when the number of columns really changes (never on every pixel)."""
        if self._rz_job: self.root.after_cancel(self._rz_job)
        self._rz_job = self.root.after(120, lambda: self._apply_cols(w))

    def _apply_cols(self, w):
        self._rz_job = None
        cols = max(1, (w - 10) // (CARD_W + 14))
        if cols != self.cols: self.cols = cols; self.refresh_library()

    def refresh_library(self):
        inner = self.lib_scroll.inner
        for w in inner.winfo_children(): w.destroy()
        self.lib_scroll.canvas.yview_moveto(0)
        k = self.filter.value
        games = self.library.list(self.q_var.get(), k == "fav", k if k in ("switch", "ds", "gba") else None)
        s = self.settings; miss = []
        if not s.get("ryujinx_exe"): miss.append("Ryujinx (Switch)")
        if not (s.get("melonds_exe") or s.get("desmume_exe")): miss.append("melonDS (DS)")
        if not (s.get("mgba_exe") or s.get("vbam_exe")): miss.append("mGBA (GBA)")
        if miss:
            self.emu_lbl.configure(text="Not installed yet: " + ", ".join(miss) + "  -  PokeHub can set these up for you.")
            self.emu_banner.pack(fill="x", pady=(14, 0), before=self.lib_bar)
        else: self.emu_banner.pack_forget()
        if not self.library.games:
            c = card(inner, "Let's add your games", "PokeHub looks in Downloads, Desktop, Documents, Games and ROMs for .nsp / .xci / .nds / .gba files.")
            c.pack(fill="x", pady=10, padx=2)
            st = tk.Frame(c, bg=CARD); st.pack(fill="x")
            for i, (a, b) in enumerate((("Add your games", "Auto-Find, or pick your games folder"), ("Pick a game", "Click its card"), ("Press Play", "It opens right inside PokeHub"))):
                s1 = tk.Frame(st, bg=CARD); s1.pack(side="left", padx=(0, 30))
                tk.Label(s1, text=str(i + 1), bg=SWITCH, fg="white", font=f(13, True), width=2).pack(side="left", padx=(0, 10))
                tx = tk.Frame(s1, bg=CARD); tx.pack(side="left")
                tk.Label(tx, text=a, bg=CARD, fg=FG, font=f(11, True), anchor="w").pack(anchor="w")
                tk.Label(tx, text=b, bg=CARD, fg=MUTED, font=f(9), anchor="w").pack(anchor="w")
            button(c, "Auto-Find My Games", self.auto_find, "primary", "lg").pack(anchor="w", pady=(16, 0))
            return
        if not games:
            tk.Label(inner, text="No games match.", bg=BG, fg=MUTED, font=f(12)).pack(pady=40); return
        cols = max(1, self.cols or 4)
        for plat, label, gs in LIB.sections(games):
            tag, color, _ = PLAT[plat]
            sec = tk.Frame(inner, bg=BG); sec.pack(fill="x", pady=(6, 18))
            hd = tk.Frame(sec, bg=BG); hd.pack(fill="x")
            tk.Frame(hd, bg=color, width=5, height=26).pack(side="left", padx=(0, 10))
            tk.Label(hd, text=label, bg=BG, fg=FG, font=f(15, True)).pack(side="left")
            pill(hd, tag, color).pack(side="left", padx=10)
            tk.Label(hd, text=f"{len(gs)} game{'s' if len(gs) != 1 else ''}", bg=CARD2, fg=MUTED, font=f(9, True), padx=8, pady=1).pack(side="left")
            tk.Frame(sec, bg=LINE, height=1).pack(fill="x", pady=(10, 14))
            grid = tk.Frame(sec, bg=BG); grid.pack(fill="x")
            for i, g in enumerate(gs): self.game_card(grid, g, color).grid(row=i // cols, column=i % cols, padx=(0, 14), pady=(0, 14), sticky="n")

    def game_card(self, parent, g, color):
        c = tk.Frame(parent, bg=CARD, width=CARD_W, highlightthickness=1, highlightbackground=LINE, padx=12, pady=12)
        img = tk.Label(c, bg=CARD2, image=self._blank, compound="center", cursor="hand2", bd=0, highlightthickness=0)   # pixel-sized from the start
        ph = self.photos.get(g["path"])
        if ph: img.configure(image=ph); img.image = ph
        else: img.configure(text="Loading\u2026", fg=DIM, font=f(9)); self.load_cover(g)
        img.pack(); img._game = g["path"]
        tf = tk.Frame(c, bg=CARD, width=COVER, height=40); tf.pack(fill="x", pady=(10, 0)); tf.pack_propagate(False)
        tk.Label(tf, text=g["title"], bg=CARD, fg=FG, font=f(10, True), anchor="nw", justify="left", wraplength=COVER).pack(fill="both")
        meta = tk.Frame(c, bg=CARD); meta.pack(fill="x", pady=(2, 8))
        tk.Label(meta, text=("\u2605 " if g["favorite"] else "") + (LIB.fmt_playtime(g["playtime"]) if g["playtime"] else "Not played yet"),
                 bg=CARD, fg=GOLD if g["favorite"] else MUTED, font=f(9), anchor="w").pack(side="left")
        button(c, "\u25B6  PLAY", lambda: self.play(g), "play").pack(fill="x")
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=(6, 0))
        button(row, "Randomize", lambda: self.goto_randomize(g), "secondary", "sm").pack(side="left", fill="x", expand=True)
        button(row, "Saves", lambda: self.goto_saves(g), "secondary", "sm").pack(side="left", fill="x", expand=True, padx=4)
        button(row, "\u22EF", lambda: self.card_menu(g, row), "secondary", "sm").pack(side="left")
        for w in (c, img): w.bind("<Button-3>", lambda e: self.card_menu(g, None, e)); w.bind("<Enter>", lambda e: c.configure(highlightbackground=color)); w.bind("<Leave>", lambda e: c.configure(highlightbackground=LINE))
        img.bind("<Double-1>", lambda e: self.play(g))
        return c

    def card_menu(self, g, anchor=None, event=None):
        m = tk.Menu(self.root, tearoff=0, bg=CARD2, fg=FG, activebackground=ACCENT, activeforeground="white", font=f(10), bd=0)
        m.add_command(label="\u25B6  Play", command=lambda: self.play(g))
        m.add_command(label=("Remove from Favorites" if g["favorite"] else "\u2605  Add to Favorites"), command=lambda: (self.library.toggle_favorite(g["path"]), self.refresh_library()))
        m.add_command(label="Randomize", command=lambda: self.goto_randomize(g))
        if g["platform"] == "switch": m.add_command(label="Mods", command=lambda: self.goto_mods(g))
        m.add_command(label="Saves & Backups", command=lambda: self.goto_saves(g))
        m.add_command(label="Open Folder", command=lambda: open_path(os.path.dirname(g["path"])))
        m.add_separator(); m.add_command(label="Set Custom Picture\u2026", command=lambda: self.custom_picture(g))
        x, y = (event.x_root, event.y_root) if event else (anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height())
        m.tk_popup(x, y)

    def custom_picture(self, g):
        p = filedialog.askopenfilename(title="Pick a picture for this game", filetypes=[("Pictures", "*.png *.jpg *.jpeg *.webp")], parent=self.root)
        if p: art.set_custom(g["path"], p); self.photos.pop(g["path"], None); self.refresh_library()

    def load_cover(self, g):
        if g["path"] in self.loading: return
        self.loading.add(g["path"])
        def work():
            im = art.cover(g, (COVER, COVER))
            if g["platform"] in ("ds", "gba") and g["path"] not in self.fetched and not art.custom_map().get(os.path.abspath(g["path"])):
                self.fetched.add(g["path"])
                if os.environ.get("POKEHUB_OFFLINE") != "1" and art.fetch_boxart(g): im = art.cover(g, (COVER, COVER))
            return im
        def done(im):
            from PIL import ImageTk
            self.loading.discard(g["path"]); self.photos[g["path"]] = ImageTk.PhotoImage(im, master=self.root)
            self._apply_cover(self.lib_scroll.inner, g["path"])
        self.bg(work, done, lambda e: self.loading.discard(g["path"]))

    def _apply_cover(self, w, path):
        for c in w.winfo_children():
            try:
                if not c.winfo_exists(): continue
                if getattr(c, "_game", None) == path: c.configure(image=self.photos[path], text=""); c.image = self.photos[path]
                else: self._apply_cover(c, path)
            except tk.TclError: pass

    def auto_find(self):
        self.say("Looking for games...", WARN)
        self.bg(self.library.auto_find, lambda n: (self.refresh_library(), self.refresh_saves_games(),
                self.say(f"Found {n} new game(s)." if n else "No new games found - try '+ Folder'.", OK if n else WARN)))

    def add_folder(self):
        d = filedialog.askdirectory(title="Pick the folder with your games", parent=self.root)
        if d: self.bg(lambda: self.library.add_folder(d), lambda n: (self.refresh_library(), self.refresh_saves_games(), self.say(f"Added {n} game(s).", OK)))

    def add_one(self):
        p = filedialog.askopenfilename(title="Pick a game", filetypes=[("Games", "*.nsp *.xci *.nds *.gba"), ("All files", "*.*")], parent=self.root)
        if p and self.library.add_game(p): self.library.save(); self.refresh_library(); self.refresh_saves_games(); self.say("Game added.", OK)

    def rescan(self): self.bg(self.library.rescan, lambda n: (self.refresh_library(), self.say(f"Rescanned - {n} new game(s).", OK)))

    def goto_randomize(self, g):
        self.rplat.set(g["platform"], True)
        if g["platform"] in ("ds", "gba"): self.src_vars[g["platform"]].set(g["path"]); self.check_source()
        self.show("randomizer")

    def goto_mods(self, g):
        if g.get("title_id"): self.refresh_mods(g["title_id"].lower())
        self.show("mods")

    def goto_saves(self, g): self.sv_game.set(self._game_label(g)); self.refresh_saves(); self.show("saves")

    # ------------------------------------------------------------ Now Playing
    def build_playing(self):
        t = self.pages["playing"]
        self.np_bar = tk.Frame(t, bg=SIDEBAR, padx=16, pady=10); self.np_bar.pack(fill="x")
        left = tk.Frame(self.np_bar, bg=SIDEBAR); left.pack(side="left")
        self.np_badge = pill(left, "", SWITCH); self.np_badge.pack(side="left")
        self.np_title = tk.Label(left, text="", bg=SIDEBAR, fg=FG, font=f(13, True)); self.np_title.pack(side="left", padx=10)
        self.np_timer = tk.Label(left, text="00:00", bg=SIDEBAR, fg=MUTED, font=f(11, True)); self.np_timer.pack(side="left")
        button(self.np_bar, "\u25A0  Stop Emulation", self.stop_game, "danger", "sm").pack(side="right")
        right = tk.Frame(t, bg=SIDEBAR, padx=12, pady=(0)); right.pack(fill="x")
        button(right, "\u2699 Settings & Controls", self.np_settings, "secondary", "sm").pack(side="left", padx=3)
        button(right, "\u2B07 Backup Save", self.np_backup, "secondary", "sm").pack(side="left", padx=3)
        self.np_coop_btn = button(right, "\u21C4 Co-op Sidebar", self.toggle_sidebar, "secondary", "sm"); self.np_coop_btn.pack(side="left", padx=3)
        button(right, "\u26F6 Fullscreen", self.toggle_fullscreen, "secondary", "sm").pack(side="left", padx=3)
        self.np_dock_btn = button(right, "Pop Out", self.toggle_dock, "secondary", "sm"); self.np_dock_btn.pack(side="left", padx=3)
        tk.Frame(right, bg=SIDEBAR, height=6).pack(side="bottom")
        self.np_pane = tk.PanedWindow(t, orient="horizontal", bg=LINE, sashwidth=6, sashrelief="flat", bd=0, opaqueresize=True)
        self.np_pane.pack(fill="both", expand=True)
        self.viewport = tk.Frame(self.np_pane, bg="black")
        self.np_msg = tk.Label(self.viewport, text="", bg="black", fg=MUTED, font=f(13, True), justify="center", wraplength=460)
        self.np_msg.place(relx=0.5, rely=0.5, anchor="center")
        self.viewport.bind("<Configure>", lambda e: self.emb and self.emb.resize(e.width, e.height))
        self.viewport.bind("<Button-1>", lambda e: self.emb and self.emb.focus())
        self.sidebar = tk.Frame(self.np_pane, bg=CARD, padx=14, pady=14)
        self.np_pane.add(self.viewport, stretch="always", minsize=320)
        self.emb = None

    def play(self, g):
        if self.session:
            if not messagebox.askyesno("Already playing", f"Stop {self.session['game']['title']} and start {g['title']}?", parent=self.root): return
            self.stop_game()
        try: proc = LA.start(g, self.settings, self.saves)
        except LA.LaunchError as e:
            if messagebox.askyesno("Emulator needed", f"{e}\n\nOpen Settings now?", parent=self.root): self.show("settings")
            return
        except OSError as e: self.error(f"Couldn't start the emulator: {e}"); return
        emu = LA.emulator_name(g, self.settings)
        self.session = {"game": g, "proc": proc, "start": time.time(), "emu": emu, "tries": 0}
        tag, color, _ = PLAT[g["platform"]]
        self.np_badge.configure(text=f" {tag} ", bg=color); self.np_title.configure(text=g["title"])
        self.emb = EMB.Embedder(proc, self.viewport.winfo_id()) if self.settings.get("embed", True) else None
        self.np_msg.configure(text=f"Starting {emu}\u2026" if self.emb and self.emb.supported else
                              f"{g['title']} is running in its own {emu} window.\nClick  Stop Emulation  when you're done.")
        self.nav["playing"][0].pack(fill="x", padx=(0, 10), after=self.nav["settings"][0])
        self.build_sidebar(); self.set_sidebar(self.settings.get("coop_sidebar", True) and self.coop_active())
        self.show("playing"); self.presence_update(); self.say(f"Playing {g['title']} - your save was backed up first.", OK)
        self.root.after(400, self._dock_poll)

    def coop_active(self): return bool(self.server or self.room_client or self.room_server)

    def _dock_poll(self):
        s = self.session
        if not s or not self.emb or not self.emb.supported: return
        now = time.time()
        if self.emb.docked and self.emb.hwnd and self.emb.api.is_window(self.emb.hwnd):
            if now < s.get("watch_until", 0):                     # ~10s after docking: a bigger real window may still appear
                if self.emb.upgrade(): self.emb.resize(self.viewport.winfo_width(), self.viewport.winfo_height()); self.emb.focus()
                self.root.after(500, self._dock_poll)
            else: self.root.after(1500, self._dock_poll)
            return
        self.emb.docked = False; self.emb.hwnd = None
        if self.emb.dock():
            s["watch_until"] = now + 10
            self.np_msg.configure(text=""); self.emb.resize(self.viewport.winfo_width(), self.viewport.winfo_height()); self.emb.focus()
            self.np_dock_btn.configure(text="Pop Out"); self.root.after(500, self._dock_poll); return
        s["tries"] += 1
        if s["tries"] < 50: self.root.after(400, self._dock_poll)             # keep trying ~20s (Ryujinx opens its game window late)
        else: self.np_msg.configure(text=f"{s['emu']} is running in its own window.\nClick  Dock  to try again, or  Stop Emulation  when you're done.")

    def toggle_dock(self):
        if not (self.emb and self.emb.supported and self.session): self.say("Docking works on Windows only.", WARN); return
        if self.emb.docked:
            self.emb.undock(); self.np_dock_btn.configure(text="Dock"); self.np_msg.configure(text="Playing in a separate window.\nClick  Dock  to bring it back.")
        else:
            self.session["tries"] = 0; self._dock_poll()

    def toggle_fullscreen(self):
        fs = not bool(self.root.attributes("-fullscreen")); self.root.attributes("-fullscreen", fs)
        if fs: self.side.pack_forget(); self.status.pack_forget()
        else: self.exit_fullscreen()

    def exit_fullscreen(self):
        self.root.attributes("-fullscreen", False)
        if not self.side.winfo_ismapped(): self.side.pack(side="left", fill="y", before=self.content.master)
        if not self.status.winfo_ismapped(): self.status.pack(side="bottom", fill="x", before=self.content)

    def np_backup(self):
        if self.session: self.say("Save backed up!" if self.saves.snapshot(self.session["game"], "manual") else "No save file yet - save in-game first.", OK)

    def np_settings(self):
        if not self.session: return
        plat = self.session["game"]["platform"]; d = tk.Toplevel(self.root); d.title("Settings & Controls"); d.configure(bg=BG); d.geometry("720x640"); d.transient(self.root)
        sc = Scroll(d); sc.pack(fill="both", expand=True, padx=16, pady=16)
        self.emu_panel(sc.inner, plat, restart=True, dialog=d)

    def stop_game(self):
        s = self.session
        if not s: return
        self.np_msg.configure(text="Stopping\u2026 (saving your game)"); self.root.update_idletasks()
        try:
            self.kill_emulator()
        except Exception: pass
        self._finish()

    def kill_emulator(self):
        """Close the emulator whether docked, popped out, never docked or embedding is off."""
        s = self.session
        if not s: return
        em = self.emb or EMB.Embedder(s["proc"], 0)
        em.stop()

    def _finish(self):
        s, self.session = self.session, None
        if not s: return
        secs = time.time() - s["start"]; LA.finish(s["game"], secs, self.library, self.saves)
        self.emb = None; self.exit_fullscreen(); self.nav["playing"][0].pack_forget()
        self.refresh_library(); self.refresh_saves(); self.show("library")
        self.say(f"Welcome back! Played {s['game']['title']} for {LIB.fmt_playtime(secs)}. Save backed up.", OK)

    def toggle_sidebar(self):
        on = str(self.sidebar) not in [str(p) for p in self.np_pane.panes()]
        self.set_sidebar(on); self.settings["coop_sidebar"] = on; self.save_settings()

    def set_sidebar(self, on):
        panes = [str(p) for p in self.np_pane.panes()]
        if on and str(self.sidebar) not in panes:
            self.np_pane.add(self.sidebar, minsize=240, width=self.settings.get("sidebar_width", 340))
        elif not on and str(self.sidebar) in panes:
            try: self.settings["sidebar_width"] = self.sidebar.winfo_width(); self.save_settings()
            except tk.TclError: pass
            self.np_pane.forget(self.sidebar)

    def build_sidebar(self):
        sb = self.sidebar
        for w in sb.winfo_children(): w.destroy()
        top = tk.Frame(sb, bg=CARD); top.pack(fill="x")
        tk.Label(top, text="Live Co-op", bg=CARD, fg=FG, font=f(13, True)).pack(side="left")
        button(top, "Pop Out", self.coop_popout, "secondary", "sm").pack(side="right")
        tk.Frame(sb, bg=LINE, height=1).pack(fill="x", pady=10)
        self.sb_status = wrap(tk.Label(sb, text="", bg=CARD, fg=MUTED, font=f(9), anchor="w", justify="left", wraplength=280)); self.sb_status.pack(fill="x")
        tk.Label(sb, text="ACTIVITY", bg=CARD, fg=DIM, font=f(8, True), anchor="w").pack(fill="x", pady=(12, 4))
        self.sb_feed = tk.Listbox(sb, bg=CARD2, fg=FG, font=f(9), relief="flat", highlightthickness=0, height=10, activestyle="none"); self.sb_feed.pack(fill="both", expand=True)
        pr = tk.Frame(sb, bg=CARD); pr.pack(fill="x", pady=(10, 0))
        for i, p in enumerate(RC.PINGS[:4]):
            button(pr, p, lambda p=p: self.room_ping(p), "secondary", "sm").grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        pr.columnconfigure(0, weight=1); pr.columnconfigure(1, weight=1)

    def coop_popout(self):
        if self.session and self.session["game"]["platform"] == "switch": self.open_dashboard()
        else: self.show("coop")

    def update_sidebar(self):
        if not self.session or not hasattr(self, "sb_status"): return
        try:
            if self.session["game"]["platform"] == "switch":
                ps = self.server.players() if self.server else []
                txt = (f"Hosting on {self.lan}:{self.server.port}\nPlayers: " + (", ".join(n for _r, _s, n in ps) or "waiting...")) if self.server else \
                      "Switch BDSP overworld co-op.\nStart hosting on the Co-op page (or Pop Out for the full dashboard: party, map, box, gifts, trades)."
                feed = []
                if self.popup:
                    try: feed = self.popup.dash.feed[-60:]
                    except Exception: feed = []
            else:
                stt = self.room_client.state if self.room_client else {}
                mem = stt.get("members", {})
                txt = ("Room " + self.room_client.room + "\n" + "\n".join(f"{n}: {m.get('game', '?')}  {m.get('trainer', '')} {('badges ' + str(m.get('badges'))) if m.get('badges') else ''}" for n, m in mem.items())) if self.room_client else \
                      "Not in a co-op room. Join one on the Co-op page to see your partner here."
                feed = stt.get("feed", [])[-60:] + [("\u2620 " if p["dead"] else "\u21C4 ") + f"{p['a']} / {p['b']} ({p['route']})" for p in stt.get("pairs", [])]
            self.sb_status.configure(text=txt)
            if list(self.sb_feed.get(0, "end")) != feed:
                self.sb_feed.delete(0, "end")
                for x in feed: self.sb_feed.insert("end", x)
                self.sb_feed.see("end")
        except tk.TclError: pass

    def _tick(self):
        s = self.session
        if s:
            el = int(time.time() - s["start"]); self.np_timer.configure(text=f"{el // 3600:d}:{el // 60 % 60:02d}:{el % 60:02d}" if el >= 3600 else f"{el // 60:02d}:{el % 60:02d}")
            if s["proc"].poll() is not None: self._finish()
            else: self.update_sidebar()
        self.coop_tick()
        self.root.after(1000, self._tick)

    def presence_update(self):
        s = self.session
        if s:
            tag = "Co-op" if self.coop_active() else ("Randomized" if "[Random" in s["game"]["path"] else None)
            self.presence.update(DRPC.activity("playing", s["game"]["title"], s["game"]["platform"], tag, s["start"]))
        else: self.presence.update(DRPC.activity("library"))

    # ------------------------------------------------------------ Randomizer
    def build_randomizer(self):
        t = self.pages["randomizer"]; rs = self.settings["randomizer"]
        header(t, "Randomizer", "Shuffle your game into a brand-new adventure. Every setting from the real randomizer engines is here - or pick a preset.")
        topbar = tk.Frame(t, bg=BG); topbar.pack(fill="x")
        self.rplat = Segmented(topbar, [("switch", "Switch \u00B7 BDSP"), ("ds", "DS \u00B7 Gen 4/5"), ("gba", "GBA \u00B7 Gen 3")], lambda k: self.on_rplat(),
                               rs.get("platform", "switch"), {"switch": SWITCH, "ds": DS, "gba": GBA})
        self.rplat.pack(side="left")
        self.preset_bar = tk.Frame(topbar, bg=BG); self.preset_bar.pack(side="right")
        # sticky bottom bar
        bot = tk.Frame(t, bg=CARD, padx=16, pady=12, highlightthickness=1, highlightbackground=LINE); bot.pack(side="bottom", fill="x", pady=(12, 0))
        tk.Label(bot, text="Seed", bg=CARD, fg=FG, font=f(10, True)).pack(side="left")
        self.seed_var = tk.StringVar(value=str(rs.get("seed") or RZ.random_seed()))
        entry(bot, self.seed_var, 12).pack(side="left", padx=8, ipady=4)
        button(bot, "\u21BB", lambda: self.seed_var.set(str(RZ.random_seed())), "secondary", "sm").pack(side="left")
        button(bot, "Copy Seed", self.copy_seed, "secondary", "sm").pack(side="left", padx=(8, 3))
        button(bot, "Paste Shared Seed", self.paste_seed, "secondary", "sm").pack(side="left", padx=3)
        self.rand_btn = button(bot, "Randomize & Apply", self.do_randomize, "primary", "lg"); self.rand_btn.pack(side="right")
        self.r_state = tk.Label(bot, text="", bg=CARD, fg=MUTED, font=f(9), anchor="e"); self.r_state.pack(side="right", padx=12)
        self.r_scroll = Scroll(t); self.r_scroll.pack(fill="both", expand=True, pady=(12, 0))
        self.ropts = {p: {**RZ.defaults(p), **(rs.get("all", {}).get(p, {}))} for p in RZ.PLATFORMS}
        self.src_vars = {"switch": tk.StringVar(value=self.settings.get("bdsp_dump", "")), "ds": tk.StringVar(value=self.settings.get("last_nds", "")),
                         "gba": tk.StringVar(value=self.settings.get("last_gba", ""))}
        self.on_rplat()

    def on_rplat(self):
        p = self.rplat.value
        for w in self.preset_bar.winfo_children(): w.destroy()
        tk.Label(self.preset_bar, text="Presets", bg=BG, fg=MUTED, font=f(9, True)).pack(side="left", padx=(0, 6))
        for name in RZ.presets(p): button(self.preset_bar, name, lambda n=name: self.apply_preset(n), "secondary", "sm").pack(side="left", padx=2)
        inner = self.r_scroll.inner
        for w in inner.winfo_children(): w.destroy()
        row = tk.Frame(inner, bg=BG); row.pack(fill="x", pady=(0, 12))
        src = card(row, "Your game", {"switch": "Your Brilliant Diamond dump folder (in Ryujinx: right-click the game > Extract Data > RomFS, then ExeFS).",
                                     "ds": "Your original .nds file. It's never changed - the random copy is saved next to it and added to your Library.",
                                     "gba": "Your original .gba file. It's never changed - the random copy is saved next to it and added to your Library."}[p])
        src.pack(side="left", fill="both", expand=True, padx=(0, 6))
        r = tk.Frame(src, bg=CARD); r.pack(fill="x")
        entry(r, self.src_vars[p], 40).pack(side="left", fill="x", expand=True, ipady=4)
        button(r, "Browse\u2026", self.pick_source, "secondary", "sm").pack(side="left", padx=(8, 0))
        self.src_ok = tk.Label(src, text="", bg=CARD, font=f(9, True), anchor="w"); self.src_ok.pack(fill="x", pady=(8, 0))
        sup = card(row, "Supported games", "Only games this randomizer really supports.")
        sup.pack(side="left", fill="both", expand=True, padx=(6, 0))
        tag, color, _ = PLAT[p]; sup_labels = []
        sup.bind("<Configure>", lambda e: [x.configure(wraplength=max(120, e.width - 70)) for x in sup_labels if x.winfo_exists()])
        for name, state in RZ.SUPPORTED[p]:
            l = tk.Frame(sup, bg=CARD); l.pack(fill="x", pady=1)
            ok = state in ("supported", "tested")
            tk.Label(l, text="\u25CF" if ok else "\u25CB", bg=CARD, fg=OK if ok else (WARN if "not supported" not in state else ERR), font=f(9)).pack(side="left")
            sl = tk.Label(l, text=f" {name}  \u2014  {state}", bg=CARD, fg=FG, font=f(9, True), anchor="w", justify="left", wraplength=200)
            sl.pack(side="left", fill="x", expand=True); sup_labels.append(sl)
        grid = tk.Frame(inner, bg=BG); grid.pack(fill="x"); grid.columnconfigure(0, weight=1, uniform="g"); grid.columnconfigure(1, weight=1, uniform="g")
        self.rwidgets = {}; meta = RZ.options_meta(p); vals = self.ropts[p]; n = 0
        for gname in RZ.GROUPS:
            items = [m for m in meta if m["group"] == gname]
            if not items: continue
            c = card(grid, gname, f"{len(items)} setting{'s' if len(items) != 1 else ''}"); c.grid(row=n // 2, column=n % 2, sticky="nsew", padx=(0 if n % 2 == 0 else 6, 6 if n % 2 == 0 else 0), pady=6); n += 1
            body = tk.Frame(c, bg=CARD); body.pack(fill="x"); body.columnconfigure(0, weight=1, uniform="o"); body.columnconfigure(1, weight=1, uniform="o")
            for i, m in enumerate(items):
                fr, get, set_ = option_widget(body, m, vals.get(m["key"]))
                fr.grid(row=i // 2, column=i % 2, sticky="nw", padx=(0, 10), pady=5); self.rwidgets[m["key"]] = (get, set_)
        lc = card(inner, "Progress"); lc.pack(fill="x", pady=(6, 0))
        self.rlog = tk.Text(lc, height=6, bg=BG, fg=FG, font=("Consolas" if sys.platform == "win32" else "DejaVu Sans Mono", 9), relief="flat", wrap="word"); self.rlog.pack(fill="x")
        self.r_scroll.canvas.yview_moveto(0); self.check_source()

    def collect(self):
        p = self.rplat.value; d = dict(self.ropts[p])
        for k, (get, _s) in self.rwidgets.items(): d[k] = get()
        self.ropts[p] = d; return d

    def apply_preset(self, name):
        p = self.rplat.value; vals = RZ.presets(p)[name]
        for k, v in vals.items():
            if k in self.rwidgets: self.rwidgets[k][1](v)
        self.ropts[p].update(vals); self.say(f"Preset '{name}' loaded - tweak anything you like.", OK)

    def check_source(self):
        p = self.rplat.value; v = self.src_vars[p].get().strip()
        if p == "switch":
            if not v: self.src_ok.configure(text="No folder picked yet.", fg=WARN); return
            self.src_ok.configure(text="Checking\u2026", fg=MUTED)
            self.bg(lambda: RZ.check_bdsp_dump(v), lambda r: self.src_ok.configure(text=("\u2713 Game files found - ready!" if not r[1] else "\u2717 Missing: " + ", ".join(r[1])), fg=OK if not r[1] else ERR))
        elif p == "gba" and os.path.isfile(v):
            from . import gba
            try: h = gba.read_header(v)
            except OSError: h = {"supported": False, "code": "?"}
            self.src_ok.configure(text=f"\u2713 {h['name']} - ready!" if h["supported"] else f"\u2717 Game code {h['code']} isn't supported", fg=OK if h["supported"] else ERR)
        else:
            ok = os.path.isfile(v)
            self.src_ok.configure(text="\u2713 Game found - ready!" if ok else ("No file picked yet." if not v else "\u2717 File not found."), fg=OK if ok else WARN)

    def pick_source(self):
        p = self.rplat.value
        if p == "switch": v = filedialog.askdirectory(title="Pick your Brilliant Diamond dump folder", parent=self.root)
        else: v = filedialog.askopenfilename(title="Pick your original game", filetypes=[("Game", "*.nds" if p == "ds" else "*.gba")], parent=self.root)
        if v: self.src_vars[p].set(v); self.settings[{"switch": "bdsp_dump", "ds": "last_nds", "gba": "last_gba"}[p]] = v; self.save_settings()
        self.check_source()

    def rand_state(self):
        return {"seed": self.seed_var.get().strip(), "platform": self.rplat.value, "options": self.collect(), "all": self.ropts}

    def copy_seed(self):
        try: code = RZ.share_code(self.rplat.value, int(self.seed_var.get()), self.collect())
        except ValueError: self.error("The seed has to be a number."); return
        self.root.clipboard_clear(); self.root.clipboard_append(code); self.say("Copied! Send it to your friend - it holds the seed and every setting.", OK)

    def paste_seed(self):
        try: txt = self.root.clipboard_get()
        except tk.TclError: txt = ""
        r = RZ.parse_share_code(txt)
        if r is None and txt.strip().isdigit(): self.seed_var.set(txt.strip()); return
        if r is None: self.error("Copy a PokeHub seed code first (it starts with PHR1-).", "No seed code"); return
        plat, seed, opts = r; self.rplat.set(plat); self.ropts[plat].update(opts); self.on_rplat(); self.seed_var.set(str(seed))
        self.say(f"Loaded the shared seed {seed} with all its settings.", OK)

    def rlog_add(self, m): self.rlog.insert("end", str(m) + "\n"); self.rlog.see("end")

    def do_randomize(self):
        st = self.rand_state(); p = st["platform"]
        try: seed = int(st["seed"])
        except ValueError: self.error("The seed has to be a number."); return
        self.settings["randomizer"] = st; self.save_settings()
        src = self.src_vars[p].get().strip()
        if p != "switch" and not os.path.isfile(src): self.error("Pick your game file first (top left)."); return
        self.rlog.delete("1.0", "end"); self.rand_btn.configure(state="disabled", text="Randomizing\u2026"); self.r_state.configure(text="This can take a minute.")
        log = lambda m: self.call(self.rlog_add, m)
        work = {"switch": lambda: RZ.run_bdsp(src, st["options"], seed, self.ryu_dir(), progress=log),
                "ds": lambda: RZ.run_nds(src, st["options"], seed, log=log), "gba": lambda: RZ.run_gba(src, st["options"], seed, log=log)}[p]
        self.bg(work, self._rand_done, self._rand_fail)

    def _rand_done(self, res):
        self.rand_btn.configure(state="normal", text="Randomize & Apply"); self.r_state.configure(text="")
        out, _code = res
        if self.rplat.value == "switch": msg = f"Done! Installed in Ryujinx as BDSP_Randomizer. Start a NEW save to play it."
        else:
            self.library.add_game(out); self.library.save(); self.refresh_library(); self.refresh_saves_games()
            msg = f"Done! Added to your Library: {os.path.basename(out)}"
        self.rlog_add(msg); self.refresh_mods(); self.say(msg, OK); messagebox.showinfo("Randomized!", msg, parent=self.root)

    def _rand_fail(self, e):
        self.rand_btn.configure(state="normal", text="Randomize & Apply"); self.r_state.configure(text=""); self.rlog_add(f"ERROR: {e}"); self.error(str(e), "Randomizer")

    # ------------------------------------------------------------ Mods
    def build_mods(self):
        t = self.pages["mods"]
        header(t, "Mods & Profiles", "Turn Ryujinx mods on or off, or switch your whole setup with one click.")
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = card(cols, "Mods for this game", "Double-click a mod to turn it on or off."); left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.mod_game = tk.StringVar()
        self.mod_cb = ttk.Combobox(left, textvariable=self.mod_game, state="readonly", font=f(10)); self.mod_cb.pack(fill="x", pady=(0, 10))
        self.mod_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_mod_list())
        self.mod_tree = ttk.Treeview(left, columns=("on", "name"), show="headings", height=10, selectmode="browse")
        self.mod_tree.heading("on", text="STATUS"); self.mod_tree.column("on", width=100, anchor="center", stretch=False)
        self.mod_tree.heading("name", text="MOD"); self.mod_tree.column("name", width=300, anchor="w")
        self.mod_tree.tag_configure("on", foreground=OK); self.mod_tree.tag_configure("off", foreground=MUTED)
        self.mod_tree.pack(fill="both", expand=True); self.mod_tree.bind("<Double-1>", lambda e: self.toggle_mod())
        br = tk.Frame(left, bg=CARD); br.pack(fill="x", pady=(10, 0))
        button(br, "Turn On / Off", self.toggle_mod, "primary").pack(side="left")
        button(br, "Open Mods Folder", lambda: open_path(os.path.join(self.ryu_dir(), "mods", "contents"))).pack(side="left", padx=8)
        self.mod_msg = wrap(tk.Label(left, text="", bg=CARD, fg=MUTED, font=f(9), anchor="w", justify="left", wraplength=400)); self.mod_msg.pack(fill="x", pady=(8, 0))
        right = tk.Frame(cols, bg=BG); right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        pc = card(right, "Profiles", "A profile remembers which mods are on."); pc.pack(fill="x")
        self.prof_list = tk.Listbox(pc, height=6, bg=CARD2, fg=FG, font=f(11), selectbackground=ACCENT, relief="flat", highlightthickness=0, activestyle="none")
        self.prof_list.pack(fill="x"); self.prof_list.bind("<Double-1>", lambda e: self.apply_profile())
        pr = tk.Frame(pc, bg=CARD); pr.pack(fill="x", pady=(10, 0))
        button(pr, "Use This Profile", self.apply_profile, "primary").pack(side="left")
        button(pr, "Delete", self.delete_profile, "ghost").pack(side="left", padx=8)
        nr = tk.Frame(pc, bg=CARD); nr.pack(fill="x", pady=(10, 0))
        self.prof_name = tk.StringVar(); entry(nr, self.prof_name, 18).pack(side="left", ipady=4)
        button(nr, "+ Save Current Mods as Profile", self.new_profile).pack(side="left", padx=8)
        bc = card(right, "Setup bundle", "A tiny .zip with your mod profile, randomizer seed + settings and co-op room. No games, firmware or keys - ever."); bc.pack(fill="x", pady=(14, 0))
        bb = tk.Frame(bc, bg=CARD); bb.pack(fill="x")
        button(bb, "Export Setup Bundle", self.export_bundle, "primary").pack(side="left")
        button(bb, "Import Setup Bundle", self.import_bundle).pack(side="left", padx=8)

    def mm(self): return MD.ModManager(self.ryu_dir())

    def _tid_label(self, tid):
        name = LIB.KNOWN_TITLES.get(tid.upper()) or next((g["title"] for g in self.library.games.values() if g.get("title_id", "").lower() == tid), None)
        return f"{name or 'Game'}  ({tid})"

    def refresh_mods(self, want=None):
        m = self.mm(); tids = m.titles()
        if P.BD_TID not in tids: tids = [P.BD_TID] + tids
        self.mod_tids = tids; labels = [self._tid_label(x) for x in tids]; self.mod_cb.configure(values=labels)
        cur = want or (tids[labels.index(self.mod_game.get())] if self.mod_game.get() in labels else P.BD_TID)
        if cur in tids: self.mod_game.set(labels[tids.index(cur)])
        self.refresh_mod_list(); self.refresh_profiles()

    def cur_tid(self):
        labels = [self._tid_label(x) for x in self.mod_tids]
        return self.mod_tids[labels.index(self.mod_game.get())] if self.mod_game.get() in labels else P.BD_TID

    def refresh_mod_list(self):
        self.mod_tree.delete(*self.mod_tree.get_children()); mods = self.mm().list_mods(self.cur_tid())
        for x in mods: self.mod_tree.insert("", "end", iid=x["name"], values=("\u25CF ON" if x["enabled"] else "\u25CB OFF", x["name"]), tags=("on" if x["enabled"] else "off",))
        self.mod_msg.configure(text="" if mods else "No mods for this game yet. Install Co-op or run the Randomizer to add some.")

    def toggle_mod(self):
        s = self.mod_tree.selection()
        if not s: self.say("Pick a mod first.", WARN); return
        name = s[0]; on = "ON" in self.mod_tree.item(name)["values"][0]
        self.mm().set_enabled(self.cur_tid(), name, not on); self.refresh_mod_list(); self.mod_tree.selection_set(name)

    def refresh_profiles(self):
        profs, active = self.mm().profiles(); self.prof_names = list(profs); self.prof_list.delete(0, "end")
        for n in self.prof_names: self.prof_list.insert("end", ("  \u25CF  " if n == active else "       ") + n)

    def sel_profile(self):
        s = self.prof_list.curselection(); return self.prof_names[s[0]] if s else None

    def apply_profile(self):
        n = self.sel_profile()
        if not n: self.say("Pick a profile first.", WARN); return
        _on, missing = self.mm().apply_profile(n); self.refresh_mods()
        self.say(f"Profile '{n}' is on." + (f"  Not installed yet: {', '.join(missing)}" if missing else ""), WARN if missing else OK)

    def new_profile(self):
        try: self.mm().save_profile(self.prof_name.get()); self.prof_name.set(""); self.refresh_profiles()
        except ValueError as e: self.error(str(e))

    def delete_profile(self):
        n = self.sel_profile()
        if n and messagebox.askyesno("Delete profile", f"Delete '{n}'? (Mods stay installed.)", parent=self.root): self.mm().delete_profile(n); self.refresh_profiles()

    def export_bundle(self):
        p = filedialog.asksaveasfilename(title="Save setup bundle", defaultextension=".zip", initialfile="PokeHub_Setup_Bundle.zip", filetypes=[("Zip", "*.zip")], parent=self.root)
        if not p: return
        m = self.mm(); _, active = m.profiles(); st = self.rand_state(); st.pop("all", None)
        MD.export_bundle(p, m.enabled_mods(), active, st, self.coop_values()); self.say(f"Saved {os.path.basename(p)}.", OK)

    def import_bundle(self):
        p = filedialog.askopenfilename(title="Pick a PokeHub setup bundle", filetypes=[("Zip", "*.zip")], parent=self.root)
        if not p: return
        try: d = MD.import_bundle(p)
        except Exception as e: self.error(f"Couldn't read that file: {e}"); return
        r = d.get("randomizer") or {}
        if r.get("platform") in RZ.PLATFORMS:
            self.ropts[r["platform"]].update(r.get("options") or {}); self.rplat.set(r["platform"]); self.on_rplat()
        if r.get("seed"): self.seed_var.set(str(r["seed"]))
        c = d.get("coop") or {}
        if c.get("room"): self.c_vars["room"].set(c["room"])
        if c.get("mode") == "host": self.c_mode.set("join"); self.on_cmode()
        prof = d.get("profile"); m = self.mm(); profs, _ = m.profiles()
        if prof and prof not in profs and d.get("enabled_mods"): profs[prof] = d["enabled_mods"]; m._save_profiles(profs, None)
        self.refresh_profiles(); self.say("Imported the setup bundle: seed, settings, room" + (f" and profile '{prof}'" if prof else "") + ".", OK)

    # ------------------------------------------------------------ Co-op
    def build_coop(self):
        from . import coop as C
        self.C = C; t = self.pages["coop"]; cs = self.settings["coop"]
        header(t, "Co-op", "Play with a friend. Pick your platform, then one of you hosts and the other joins.")
        self.cplat = Segmented(t, [("switch", "Switch \u00B7 BDSP Live Overworld"), ("ds", "DS \u00B7 Co-op & Soul-Link"), ("gba", "GBA \u00B7 Co-op & Soul-Link")],
                               lambda k: self.on_cplat(), cs.get("platform", "switch"), {"switch": SWITCH, "ds": DS, "gba": GBA})
        self.cplat.pack(anchor="w", pady=(0, 14))
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = tk.Frame(cols, bg=BG); left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        c1 = card(left, "1. Who are you?"); c1.pack(fill="x")
        self.c_mode = tk.StringVar(value=cs.get("mode", "host"))
        mr = tk.Frame(c1, bg=CARD); mr.pack(fill="x", pady=(0, 8))
        radio(mr, "I'm hosting", self.c_mode, "host", command=self.on_cmode).pack(side="left", padx=(0, 20))
        radio(mr, "I'm joining", self.c_mode, "join", command=self.on_cmode).pack(side="left")
        form = tk.Frame(c1, bg=CARD); form.pack(fill="x"); self.c_vars = {}
        for i, (lbl, key, hint) in enumerate((("Your name", "name", "Different from your partner's"), ("Room code", "room", "Same for both, up to 8 letters"),
                                              ("Host's IP", "ip", "Joining? The IP your partner reads to you"), ("Port", "port", "Leave as is"))):
            tk.Label(form, text=lbl, bg=CARD, fg=FG, font=f(10, True)).grid(row=i, column=0, sticky="w", pady=4)
            v = tk.StringVar(value=str(cs.get(key, ""))); self.c_vars[key] = v
            e = entry(form, v, 20); e.grid(row=i, column=1, sticky="w", padx=10, ipady=3)
            if key == "ip": self.ip_entry = e
            tk.Label(form, text=hint, bg=CARD, fg=MUTED, font=f(8)).grid(row=i, column=2, sticky="w")
        self.lan = C.lan_ip()
        tk.Label(c1, text=f"Your IP:  {self.lan}", bg=CARD, fg=OK, font=f(12, True), anchor="w").pack(fill="x", pady=(10, 0))
        c2 = card(left, "2. Go!"); c2.pack(fill="x", pady=(14, 0)); self.c_actions = c2
        self.c_status = wrap(tk.Label(c2, text="", bg=CARD, fg=MUTED, font=f(9), anchor="w", justify="left", wraplength=400))
        self.c_warn = wrap(tk.Label(c2, text="", bg=CARD, fg=WARN, font=f(9, True), anchor="w", justify="left", wraplength=400))
        self.c_right = tk.Frame(cols, bg=BG); self.c_right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.on_cplat()

    def on_cplat(self):
        p = self.cplat.value; self.settings["coop"]["platform"] = p
        if p != "switch" and self.c_vars["port"].get() == "27015": self.c_vars["port"].set("27016")
        if p == "switch" and self.c_vars["port"].get() == "27016": self.c_vars["port"].set("27015")
        for w in list(self.c_actions.winfo_children())[2:]: w.pack_forget()
        for w in self.c_right.winfo_children(): w.destroy()
        a = self.c_actions
        if p == "switch":
            self.srv_btn = button(a, "Start Host Server", self.toggle_server, "secondary"); self.srv_btn.pack(fill="x", pady=(0, 6))
            button(a, "Install Co-op to Ryujinx", self.install_coop, "switch", "lg").pack(fill="x", pady=(0, 6))
            button(a, "Open Live Co-op Dashboard", self.open_dashboard).pack(fill="x")
            info = card(self.c_right, "BDSP Live Overworld Co-op", f"v{self.C.VERSION} plugin - you see each other walking around Sinnoh in real time.")
            info.pack(fill="both", expand=True)
            for x, y in (("See each other", "Live avatars in the overworld"), ("Live Party & Feed", "Both teams, HP and shinies"), ("Sinnoh Map", "Where you both are"),
                         ("Shared PC Box", "Pass Pokemon to each other"), ("Gift, Trade & Warp", "Items, safe trades, teleport to your partner"), ("Soul-Link", "Linked catches for Nuzlockes")):
                r = tk.Frame(info, bg=CARD); r.pack(fill="x", pady=3)
                tk.Label(r, text="\u2713", bg=CARD, fg=OK, font=f(11, True)).pack(side="left", anchor="n", padx=(0, 8))
                tx = tk.Frame(r, bg=CARD); tx.pack(side="left", fill="x")
                tk.Label(tx, text=x, bg=CARD, fg=FG, font=f(10, True), anchor="w").pack(fill="x"); tk.Label(tx, text=y, bg=CARD, fg=MUTED, font=f(9), anchor="w").pack(fill="x")
        else:
            self.room_srv_btn = button(a, "Start Room Server", self.toggle_room_server, "secondary"); self.room_srv_btn.pack(fill="x", pady=(0, 6))
            self.room_btn = button(a, "Join Room", self.toggle_room, p, "lg"); self.room_btn.pack(fill="x", pady=(0, 6))
            button(a, "Multiplayer Helper (" + ("melonDS local wireless" if p == "ds" else "mGBA link cable") + ")", lambda: self.mp_helper(p)).pack(fill="x")
            info = card(self.c_right, "Live Save-Sync, Soul-Link & Partner Feed",
                        "Keeps two runs connected: see your partner's game, trainer and save updates live, share a Soul-Link list and send pings. "
                        "(Walking around together in one world is the Switch BDSP co-op.)")
            info.pack(fill="both", expand=True)
            self.room_members = wrap(tk.Label(info, text="Not in a room yet.", bg=CARD, fg=FG, font=f(9), anchor="w", justify="left", wraplength=380)); self.room_members.pack(fill="x")
            tk.Label(info, text="SOUL-LINK PAIRS", bg=CARD, fg=DIM, font=f(8, True), anchor="w").pack(fill="x", pady=(10, 2))
            self.pair_list = tk.Listbox(info, bg=CARD2, fg=FG, font=f(9), height=5, relief="flat", highlightthickness=0, activestyle="none"); self.pair_list.pack(fill="x")
            pr = tk.Frame(info, bg=CARD); pr.pack(fill="x", pady=(6, 0)); self.pair_vars = []
            for ph in ("Route", "Mine", "Partner's"):
                v = tk.StringVar(); self.pair_vars.append(v); e = entry(pr, v, 8); e.pack(side="left", padx=(0, 4), ipady=2, fill="x", expand=True)
            pb = tk.Frame(info, bg=CARD); pb.pack(fill="x", pady=(4, 0))
            button(pb, "+ Link pair", self.add_pair, "secondary", "sm").pack(side="left")
            button(pb, "\u2620 Mark selected fainted", self.pair_dead, "danger", "sm").pack(side="left", padx=6)
            tk.Label(info, text="(Route, your Pokemon, partner's Pokemon)", bg=CARD, fg=MUTED, font=f(8), anchor="w").pack(fill="x")
            tk.Label(info, text="FEED", bg=CARD, fg=DIM, font=f(8, True), anchor="w").pack(fill="x", pady=(10, 2))
            self.room_feed = tk.Listbox(info, bg=CARD2, fg=FG, font=f(9), height=6, relief="flat", highlightthickness=0, activestyle="none"); self.room_feed.pack(fill="both", expand=True)
            pg = tk.Frame(info, bg=CARD); pg.pack(fill="x", pady=(6, 0))
            for i, x in enumerate(RC.PINGS): button(pg, x, lambda x=x: self.room_ping(x), "secondary", "sm").grid(row=i // 3, column=i % 3, sticky="ew", padx=2, pady=2)
            for i in range(3): pg.columnconfigure(i, weight=1)
        self.c_status.pack(fill="x", pady=(8, 0)); self.c_warn.pack(fill="x")
        self.on_cmode()

    def coop_values(self): return {k: v.get().strip() for k, v in self.c_vars.items()} | {"mode": self.c_mode.get(), "platform": self.cplat.value}

    def on_cmode(self):
        if self.c_mode.get() == "host":
            self.c_vars["ip"].set("127.0.0.1"); self.ip_entry.configure(state="disabled")
            if self.c_vars["name"].get().strip() == "Player 2": self.c_vars["name"].set("Player 1")
        else:
            self.ip_entry.configure(state="normal")
            if self.c_vars["ip"].get() == "127.0.0.1": self.c_vars["ip"].set("")
            if self.c_vars["name"].get().strip() in ("Player 1", ""): self.c_vars["name"].set("Player 2")

    def toggle_server(self):
        if self.server:
            self.server.stop(); self.server = None
            if self.popup: self.popup.server = None
        else:
            try: self.server = self.C.start_server(self.c_vars["port"].get(), P.data_path("trade_backups"))
            except (OSError, ValueError) as e: self.error(f"Couldn't start the server: {e}"); return
            if self.popup: self.popup.server = self.server
        self.coop_tick()

    def install_coop(self):
        v = self.coop_values(); self.settings["coop"] = v; self.save_settings()
        try: mod = self.C.install_coop(v["ip"], v["port"], v["room"], v["name"], self.ryu_dir())
        except Exception as e: self.error(str(e), "Co-op install"); return
        self.refresh_mods(); extra = "\nNow also click 'Start Host Server'." if v["mode"] == "host" and not self.server else ""
        messagebox.showinfo("Co-op installed", f"Co-op is installed and turned on. Launch Brilliant Diamond from the Library.{extra}\n\n{mod}", parent=self.root)

    def open_dashboard(self):
        if self.popup:
            try: self.popup.w.deiconify(); self.popup.w.lift(); return
            except tk.TclError: self.popup = None
        self.popup = self.C.setup.App(master=self.root, defaults=self.coop_values())
        self.popup.w.title(f"PokeHub - Live Co-op Dashboard (BDSP Co-op {self.C.VERSION})")
        if self.server: self.popup.server = self.server
        def close():
            if self.popup:
                self.server = self.popup.server; self.popup.server = None
                try: self.popup.quit()
                except tk.TclError: pass
                self.popup = None
        self.popup.w.protocol("WM_DELETE_WINDOW", close)

    def toggle_room_server(self):
        if self.room_server: self.room_server.stop(); self.room_server = None
        else:
            try: self.room_server = RC.RoomServer().start(int(self.c_vars["port"].get()))
            except (OSError, ValueError) as e: self.error(f"Couldn't start the room server: {e}"); return
        self.coop_tick()

    def toggle_room(self):
        if self.room_client: self.room_client.stop(); self.room_client = None
        else:
            v = self.coop_values(); err = self.C.validate(v["ip"] or "127.0.0.1", v["port"], v["room"], v["name"])
            if err: self.error(err); return
            self.room_client = RC.RoomClient(v["ip"] or "127.0.0.1", v["port"], v["room"], v["name"]).start()
            self.settings["coop"] = v; self.save_settings()
        self.coop_tick(); self.presence_update()

    def add_pair(self):
        route, a, b = (x.get().strip() for x in self.pair_vars)
        if not (self.room_client and route and a and b): self.say("Join a room and fill in route, your Pokemon and your partner's.", WARN); return
        self.room_client.send("pair_add", route=route, a=a, b=b)
        for x in self.pair_vars: x.set("")

    def pair_dead(self):
        s = self.pair_list.curselection() if hasattr(self, "pair_list") else ()
        if self.room_client and s: self.room_client.send("pair_dead", index=s[0])

    def room_ping(self, text):
        if self.room_client: self.room_client.send("ping", text=text); self.say(f"Sent: {text}", OK)
        else: self.say("Join a DS/GBA co-op room first (Co-op page).", WARN)

    def mp_helper(self, p):
        g = self.session["game"] if self.session else None
        if p == "ds":
            exe = self.settings.get("melonds_exe")
            if not exe: self.error("Install melonDS first (Settings)."); return
            rom = g["path"] if g and g["platform"] == "ds" else filedialog.askopenfilename(title="Pick the DS game", filetypes=[("DS", "*.nds")], parent=self.root)
            if rom:
                subprocess.Popen([exe, rom], cwd=os.path.dirname(exe)); subprocess.Popen([exe, rom], cwd=os.path.dirname(exe))
                messagebox.showinfo("Local wireless", "Two melonDS windows were opened. In each game go to the Union Room / trade or battle centre - "
                                    "melonDS links its windows with local wireless automatically.\nFor online play, set the Wi-Fi DNS to a WFC replacement in the game's Nintendo WFC settings.", parent=self.root)
        else:
            exe = self.settings.get("mgba_exe")
            if not exe: self.error("Install mGBA first (Settings)."); return
            rom = g["path"] if g and g["platform"] == "gba" else filedialog.askopenfilename(title="Pick the GBA game", filetypes=[("GBA", "*.gba")], parent=self.root)
            if rom:
                subprocess.Popen([exe, rom], cwd=os.path.dirname(exe))
                messagebox.showinfo("Link cable", "mGBA is open. In mGBA click File > New multiplayer window and load the second game there - "
                                    "the two windows are linked like a real Link Cable. Then use the Cable Club in a Pokemon Center to trade or battle.", parent=self.root)

    def coop_tick(self):
        if self.popup:
            try: self.server = self.popup.server
            except Exception: pass
        p = self.cplat.value
        if p == "switch" and hasattr(self, "srv_btn"):
            try:
                if self.server:
                    ps = self.server.players(); self.srv_btn.configure(text="Stop Host Server")
                    self.c_status.configure(text=f"Server running on {self.lan}:{self.server.port}. Players: {len(ps)} ({', '.join(n for _r, _s, n in ps) or 'nobody yet'})", fg=OK)
                    self.c_warn.configure(text=self.C.duplicate_warning(ps))
                else: self.srv_btn.configure(text="Start Host Server"); self.c_status.configure(text="Server stopped.", fg=MUTED); self.c_warn.configure(text="")
            except tk.TclError: pass
        elif p != "switch" and hasattr(self, "room_btn"):
            try:
                self.room_srv_btn.configure(text="Stop Room Server" if self.room_server else "Start Room Server")
                self.room_btn.configure(text="Leave Room" if self.room_client else "Join Room")
                if self.room_client:
                    g = self.session["game"] if self.session and self.session["game"]["platform"] == p else None
                    sav = (SV.save_sources(g, self.settings) or [None])[0] if g else None
                    self.room_client.send("status", status=RC.save_status(sav, p, g["title"] if g else "In menu"))
                    stt = self.room_client.state; mem = stt.get("members", {})
                    self.room_members.configure(text="\n".join(f"\u25CF {n}  -  {m.get('game', '?')}" + (f"  \u00B7 {m['trainer']}" if m.get("trainer") else "") + (f"  \u00B7 {m['playtime']}" if m.get("playtime") else "") for n, m in mem.items()) or "Connecting\u2026")
                    pairs = [("\u2620 " if x["dead"] else "\u21C4 ") + f"{x['route']}: {x['a']} / {x['b']}" for x in stt.get("pairs", [])]
                    if list(self.pair_list.get(0, "end")) != pairs:
                        self.pair_list.delete(0, "end"); [self.pair_list.insert("end", x) for x in pairs]
                    feed = stt.get("feed", [])
                    if list(self.room_feed.get(0, "end")) != feed:
                        self.room_feed.delete(0, "end"); [self.room_feed.insert("end", x) for x in feed]; self.room_feed.see("end")
                    self.c_warn.configure(text=self.C.duplicate_warning([(self.room_client.room, 0, n) for n in mem]))
                self.c_status.configure(text=(f"Room server running on {self.lan}:{self.room_server.port}. " if self.room_server else "") +
                                        (f"In room {self.room_client.room}." if self.room_client else "Not in a room."), fg=OK if self.room_client else MUTED)
            except tk.TclError: pass

    # ------------------------------------------------------------ Saves
    def build_saves(self):
        t = self.pages["saves"]
        header(t, "Saves & Backups", "Saves are backed up every time you play. Restore an old one, or keep separate runs in save slots.")
        row = tk.Frame(t, bg=BG); row.pack(fill="x", pady=(0, 8))
        tk.Label(row, text="Game", bg=BG, fg=FG, font=f(11, True)).pack(side="left")
        self.sv_game = tk.StringVar()
        self.sv_cb = ttk.Combobox(row, textvariable=self.sv_game, state="readonly", width=56, font=f(10)); self.sv_cb.pack(side="left", padx=10)
        self.sv_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_saves())
        self.sv_where = wrap(tk.Label(t, text="", bg=BG, fg=MUTED, font=f(9), anchor="w", justify="left", wraplength=900)); self.sv_where.pack(fill="x", pady=(0, 12))
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = card(cols, "Backups", "Newest first. Restoring backs up your current save first."); left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.bk_tree = ttk.Treeview(left, columns=("when", "why", "size"), show="headings", height=9, selectmode="browse")
        for c, txt, w in (("when", "WHEN", 200), ("why", "WHY", 160), ("size", "SIZE", 80)):
            self.bk_tree.heading(c, text=txt); self.bk_tree.column(c, width=w, anchor="w" if c != "size" else "e")
        self.bk_tree.pack(fill="both", expand=True)
        br = tk.Frame(left, bg=CARD); br.pack(fill="x", pady=(10, 0))
        button(br, "Back Up Now", self.backup_now, "primary").pack(side="left")
        button(br, "Restore Selected", self.restore_backup).pack(side="left", padx=8)
        button(br, "Open Folder", lambda: open_path(self.saves.root), "ghost").pack(side="left")
        right = card(cols, "Save slots", "Keep separate runs for one game (e.g. 'Main Run' and 'Soul-Link')."); right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.slot_list = tk.Listbox(right, height=7, bg=CARD2, fg=FG, font=f(11), selectbackground=ACCENT, relief="flat", highlightthickness=0, activestyle="none"); self.slot_list.pack(fill="x")
        button(right, "Switch to Selected Slot", self.switch_slot, "primary").pack(fill="x", pady=(10, 0))
        nr = tk.Frame(right, bg=CARD); nr.pack(fill="x", pady=(10, 0))
        self.slot_name = tk.StringVar(value="Main Run"); entry(nr, self.slot_name, 16).pack(side="left", ipady=4)
        button(nr, "Save Current Game as Slot", self.new_slot).pack(side="left", padx=8)
        wrap(tk.Label(right, text="Switching saves your progress into its slot first, then loads the other one. Close the game before switching.",
                      bg=CARD, fg=MUTED, font=f(8), wraplength=380, justify="left", anchor="w")).pack(fill="x", pady=(10, 0))

    def _game_label(self, g): return f"[{PLAT[g['platform']][0]}]  {g['title']}"

    def refresh_saves_games(self):
        gs = sorted(self.library.games.values(), key=lambda g: (g["platform"], g["title"].lower()))
        self.sv_map = {self._game_label(g): g for g in gs}; self.sv_cb.configure(values=list(self.sv_map))
        if self.sv_game.get() not in self.sv_map and gs: self.sv_game.set(self._game_label(gs[0]))
        self.refresh_saves()

    def sv_cur(self): return getattr(self, "sv_map", {}).get(self.sv_game.get())

    def refresh_saves(self):
        g = self.sv_cur(); self.bk_tree.delete(*self.bk_tree.get_children()); self.slot_list.delete(0, "end")
        if not g: self.sv_where.configure(text="Add games in the Library first."); return
        src = SV.save_sources(g, self.settings)
        self.sv_where.configure(text=("Save found: " + "  |  ".join(src)) if src else "No save found for this game yet - play and save once.", fg=OK if src else WARN)
        for b in self.saves.list_backups(g):
            self.bk_tree.insert("", "end", iid=b["id"], values=(time.strftime("%b %d %Y, %I:%M %p", time.localtime(b["time"])), REASONS.get(b["reason"], b["reason"]), f"{max(1, b['size'] // 1024)} KB"))
        names, active = self.saves.slots(g); self.slot_names = names
        for n in names: self.slot_list.insert("end", ("  \u25CF  " if n == active else "       ") + n + ("   (current)" if n == active else ""))

    def backup_now(self):
        g = self.sv_cur()
        if g: self.say("Backed up!" if self.saves.snapshot(g, "manual") else "No save found to back up yet.", OK); self.refresh_saves()

    def restore_backup(self):
        g = self.sv_cur(); s = self.bk_tree.selection()
        if not (g and s): self.say("Pick a backup first.", WARN); return
        if messagebox.askyesno("Restore backup", "Put this backup back? Your current save is backed up first.", parent=self.root):
            try: self.saves.restore(g, s[0]); self.say("Restored!", OK)
            except Exception as e: self.error(str(e))
            self.refresh_saves()

    def new_slot(self):
        g = self.sv_cur()
        if not g: return
        try: self.saves.save_to_slot(g, self.slot_name.get()); self.say(f"Saved slot '{self.slot_name.get()}'.", OK)
        except Exception as e: self.error(str(e))
        self.refresh_saves()

    def switch_slot(self):
        g = self.sv_cur(); s = self.slot_list.curselection()
        if not (g and s): self.say("Pick a slot first.", WARN); return
        try: self.saves.switch_slot(g, self.slot_names[s[0]]); self.say(f"Switched to '{self.slot_names[s[0]]}'.", OK)
        except Exception as e: self.error(str(e))
        self.refresh_saves()

    # ------------------------------------------------------------ Settings
    def build_settings(self):
        t = self.pages["settings"]
        header(t, "Settings", "Emulators are found or installed for you. Every emulator setting is right here too.")
        self.set_tab = Segmented(t, [("general", "General & Emulators"), ("switch", "Switch \u00B7 Ryujinx"), ("ds", "DS \u00B7 melonDS"), ("gba", "GBA \u00B7 mGBA")],
                                 lambda k: self.show_settings_tab(k), "general", {"switch": SWITCH, "ds": DS, "gba": GBA})
        self.set_tab.pack(anchor="w", pady=(0, 12))
        self.set_scroll = Scroll(t); self.set_scroll.pack(fill="both", expand=True)
        self.show_settings_tab("general")

    def show_settings_tab(self, k):
        inner = self.set_scroll.inner
        for w in inner.winfo_children(): w.destroy()
        if k == "general": self.build_general(inner); self.refresh_settings()
        else: self.emu_panel(inner, k)
        self.set_scroll.canvas.yview_moveto(0)

    def build_general(self, inner):
        cols = tk.Frame(inner, bg=BG); cols.pack(fill="both", expand=True)
        cols.columnconfigure(0, weight=3, uniform="s"); cols.columnconfigure(1, weight=2, uniform="s")
        c = card(cols, "Emulators", EM.NOTE); c.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=(0, 8))
        self.set_rows = {}
        for key, label, kind in (("ryujinx_exe", "Ryujinx (Switch)", "ryujinx"), ("melonds_exe", "melonDS (DS)", "melonds"), ("mgba_exe", "mGBA (GBA)", "mgba"),
                                 ("desmume_exe", "DeSmuME (DS, optional)", None), ("vbam_exe", "VisualBoyAdvance-M (GBA, optional)", None), ("ryujinx_data", "Ryujinx data folder", "dir")):
            r = tk.Frame(c, bg=CARD); r.pack(fill="x", pady=6)
            top = tk.Frame(r, bg=CARD); top.pack(fill="x")
            tk.Label(top, text=label, bg=CARD, fg=FG, font=f(10, True)).pack(side="left")
            badge = tk.Label(top, text="", font=f(8, True), padx=8, pady=1); badge.pack(side="left", padx=8)
            if kind in ("ryujinx", "melonds", "mgba"): button(top, "Download & Install", lambda k=kind: self.install_emu(k), "primary", "sm").pack(side="right")
            button(top, "Browse\u2026", lambda k=key: self.browse(k), "secondary", "sm").pack(side="right", padx=6)
            pl = tk.Label(r, text="", bg=CARD, fg=DIM, font=f(8), anchor="w"); pl.pack(fill="x")
            self.set_rows[key] = (badge, pl)
        ar = tk.Frame(c, bg=CARD); ar.pack(fill="x", pady=(10, 0))
        button(ar, "Auto-Detect Everything", self.autodetect, "primary").pack(side="left")
        self.emu_msg = tk.Label(ar, text="", bg=CARD, fg=MUTED, font=f(9, True), anchor="w"); self.emu_msg.pack(side="left", padx=10)
        pr = tk.Frame(c, bg=CARD); pr.pack(fill="x", pady=(10, 0))
        tk.Label(pr, text="DS games open with", bg=CARD, fg=FG, font=f(9, True)).pack(side="left")
        self.ds_pref = tk.StringVar(value=self.settings.get("ds_emulator", "auto"))
        for v, txt in (("auto", "Auto"), ("melonds", "melonDS"), ("desmume", "DeSmuME")): radio(pr, txt, self.ds_pref, v, command=self.set_prefs).pack(side="left", padx=4)
        pr2 = tk.Frame(c, bg=CARD); pr2.pack(fill="x", pady=(6, 0))
        tk.Label(pr2, text="GBA games open with", bg=CARD, fg=FG, font=f(9, True)).pack(side="left")
        self.gba_pref = tk.StringVar(value=self.settings.get("gba_emulator", "auto"))
        for v, txt in (("auto", "Auto"), ("mgba", "mGBA"), ("vbam", "VBA-M")): radio(pr2, txt, self.gba_pref, v, command=self.set_prefs).pack(side="left", padx=4)
        self.embed_var = tk.BooleanVar(value=self.settings.get("embed", True))
        check(c, "Play games inside PokeHub (Windows) - turn off if an emulator misbehaves", self.embed_var, command=self.set_prefs, wraplength=380, justify="left").pack(anchor="w", pady=(10, 0))
        n = card(cols, "Switch keys & firmware", "From your own Switch. PokeHub never includes or downloads them."); n.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.nf_lbl = wrap(tk.Label(n, text="", bg=CARD, fg=FG, font=f(10, True), anchor="w", justify="left", wraplength=260)); self.nf_lbl.pack(fill="x")
        d = card(cols, "Discord Rich Presence", "Create an app named PokeHub in the Discord Developer Portal and paste its Application ID here to show your live game on Discord.")
        d.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(12, 0))
        self.drpc_on = tk.BooleanVar(value=self.settings.get("discord_rpc_enabled", False)); check(d, "Show what I'm playing on Discord", self.drpc_on, command=self.set_discord).pack(anchor="w")
        self.drpc_id = tk.StringVar(value=self.settings.get("discord_client_id", ""))
        rr = tk.Frame(d, bg=CARD); rr.pack(fill="x", pady=(8, 0))
        entry(rr, self.drpc_id, 22).pack(side="left", ipady=3)
        button(rr, "Save", self.set_discord, "secondary", "sm").pack(side="left", padx=6)
        rr2 = tk.Frame(d, bg=CARD); rr2.pack(fill="x", pady=(8, 0))
        button(rr2, "Open Developer Portal", lambda: webbrowser.open("https://discord.com/developers/applications"), "ghost", "sm").pack(side="left")
        button(rr2, "Test Presence", lambda: (self.presence_update(), self.root.after(1500, self.refresh_discord)), "secondary", "sm").pack(side="left", padx=6)
        self.drpc_badge = tk.Label(rr2, text="", font=f(8, True), padx=8); self.drpc_badge.pack(side="left")
        o = card(cols, "PokeHub"); o.grid(row=2, column=1, sticky="nsew", padx=(8, 0), pady=(12, 0))
        button(o, "Open PokeHub Data Folder", lambda: open_path(P.home()), "secondary", "sm").pack(anchor="w")
        bb = tk.Frame(o, bg=CARD); bb.pack(anchor="w", pady=(8, 0))
        button(bb, "Open Logs Folder", lambda: open_path(CL.logs_dir()), "secondary", "sm").pack(side="left")
        button(bb, "Report a Bug", lambda: webbrowser.open(CL.REPO_ISSUES + "?labels=bug"), "secondary", "sm").pack(side="left", padx=6)
        wrap(tk.Label(o, text="Crash logs are saved in PokeHub/logs and reported automatically so they can be fixed (your user name and home folder are removed).",
                      bg=CARD, fg=MUTED, font=f(8), anchor="w", justify="left", wraplength=260)).pack(fill="x", pady=(6, 0))

    def crash_dialog(self, text, path):
        try:
            d = tk.Toplevel(self.root); d.title("PokeHub"); d.configure(bg=BG, padx=22, pady=18); d.transient(self.root); d.resizable(False, False)
            tk.Label(d, text="PokeHub ran into an unexpected error", bg=BG, fg=FG, font=f(13, True), anchor="w").pack(fill="x")
            tk.Label(d, text="A crash log has been saved and automatically reported.", bg=BG, fg=MUTED, font=f(10), anchor="w",
                     justify="left", wraplength=420).pack(fill="x", pady=(6, 14))
            row = tk.Frame(d, bg=BG); row.pack(fill="x")
            button(row, "OK", d.destroy, "primary", "md").pack(side="right")
            button(row, "Open Logs Folder", lambda: open_path(os.path.dirname(path)), "secondary", "md").pack(side="right", padx=6)
        except Exception:
            pass

    def refresh_discord(self):
        if hasattr(self, "drpc_badge"):
            st = self.presence.status
            try: self.drpc_badge.configure(text=st, bg={"Connected": "#14532d"}.get(st, CARD2), fg={"Connected": OK, "Off": MUTED}.get(st, WARN))
            except tk.TclError: pass

    def set_discord(self):
        self.settings["discord_rpc_enabled"] = self.drpc_on.get(); self.settings["discord_client_id"] = self.drpc_id.get().strip(); self.save_settings()
        self.presence.enabled, self.presence.client_id = self.drpc_on.get(), self.drpc_id.get().strip()
        if not self.presence.enabled: self.presence.close(); self.presence.status = "Off"
        self.presence_update(); self.root.after(1500, self.refresh_discord)

    def set_prefs(self):
        self.settings["ds_emulator"] = self.ds_pref.get(); self.settings["gba_emulator"] = self.gba_pref.get(); self.settings["embed"] = self.embed_var.get(); self.save_settings()

    def refresh_settings(self):
        self.refresh_chips(); self.refresh_discord()
        if not getattr(self, "set_rows", None) or not self.nf_lbl.winfo_exists(): return
        s = self.settings
        for key, (badge, pl) in self.set_rows.items():
            p = self.ryu_dir() if key == "ryujinx_data" else s.get(key, "")
            ok = os.path.isdir(p) if key == "ryujinx_data" else bool(p and os.path.isfile(p))
            badge.configure(text="Found" if ok else ("Not installed" if key != "ryujinx_data" else "Not found"), bg="#14532d" if ok else "#4c1d1d", fg=OK if ok else ERR)
            pl.configure(text=p or "Not set")
        keys, fw = P.nintendo_files_status(self.ryu_dir())
        self.nf_lbl.configure(text=("\u2713" if keys else "\u2717") + "  prod.keys" + ("" if keys else "  (Ryujinx: File > Install Keys)") + "\n" +
                              ("\u2713" if fw else "\u2717") + "  Firmware" + ("" if fw else "  (Ryujinx: Tools > Install Firmware)"))

    def browse(self, key):
        p = filedialog.askdirectory(title="Pick the folder", parent=self.root) if key == "ryujinx_data" else \
            filedialog.askopenfilename(title="Pick the emulator program", filetypes=[("Programs", "*.exe"), ("All files", "*")], parent=self.root)
        if p: self.settings[key] = p; self.save_settings(); self.refresh_settings(); self.refresh_library()

    def autodetect(self):
        def done(found):
            self.save_settings(); self.refresh_settings(); self.refresh_library(); self.refresh_mods()
            self.say(f"Found: {', '.join(k.replace('_exe', '') for k in found)}" if found else "Nothing new found - use Download & Install or Browse.", OK if found else WARN)
        self.bg(lambda: P.autodetect(self.settings), done)

    def install_emu(self, kind):
        name = EM.EMULATORS[kind]["name"]
        if not messagebox.askyesno("Download emulator", f"Download the official free {name} and set it up?\n\n{EM.NOTE}", parent=self.root): return
        prog = lambda m: self.call(lambda: self.emu_msg.configure(text=m, fg=WARN) if self.emu_msg.winfo_exists() else None)
        prog(f"Downloading {name}\u2026")
        def done(exe):
            self.settings[kind + "_exe"] = exe; self.save_settings(); self.refresh_settings(); self.refresh_library(); self.say(f"{name} is ready!", OK)
        def fail(e):
            page = e.args[1] if isinstance(e, LookupError) and len(e.args) > 1 else EM.EMULATORS[kind]["page"]
            if messagebox.askyesno("Download", f"{e.args[0] if e.args else e}\n\nOpen the official download page instead?", parent=self.root): webbrowser.open(page)
        self.bg(lambda: EM.install(kind, prog), done, fail)

    def emu_panel(self, parent, plat, restart=False, dialog=None):
        """Native settings for one emulator (also used by the Now Playing 'Settings & Controls' dialog)."""
        if plat == "switch": cfg, groups, name = ES.Ryujinx(self.ryu_dir()), ES.RYU_FIELDS, "Ryujinx"
        elif plat == "ds": cfg, groups, name = ES.MelonDS(self.settings.get("melonds_exe")), [(g, [x[:4] for x in fs]) for g, fs in ES.MEL_FIELDS], "melonDS"
        else: cfg, groups, name = ES.MGBA(self.settings.get("mgba_exe")), ES.MGBA_FIELDS, "mGBA"
        vals = cfg.read(); widgets = {}
        hdr = tk.Frame(parent, bg=BG); hdr.pack(fill="x", pady=(0, 10))
        tk.Label(hdr, text=f"{name} settings", bg=BG, fg=FG, font=f(15, True)).pack(side="left")
        tk.Label(hdr, text=f"  {cfg.path}", bg=BG, fg=DIM, font=f(8)).pack(side="left")
        if plat == "switch":
            pb = tk.Frame(parent, bg=BG); pb.pack(fill="x", pady=(0, 10))
            tk.Label(pb, text="GPU presets", bg=BG, fg=MUTED, font=f(9, True)).pack(side="left", padx=(0, 8))
            for pn, pv in ES.RYU_PRESETS.items():
                button(pb, pn, lambda pv=pv: [widgets[k][1](v) for k, v in pv.items() if k in widgets], "secondary", "sm").pack(side="left", padx=3)
            if not cfg.load(): tk.Label(parent, text="Ryujinx's Config.json wasn't found yet - open Ryujinx once, then come back.", bg=BG, fg=WARN, font=f(10, True), anchor="w").pack(fill="x", pady=(0, 8))
        grid = tk.Frame(parent, bg=BG); grid.pack(fill="x")
        for i, (g, fs) in enumerate(groups):
            c = card(grid, g); c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 6) if i % 2 == 0 else (6, 0), pady=6)
            grid.columnconfigure(i % 2, weight=1, uniform="e")
            body = tk.Frame(c, bg=CARD); body.pack(fill="x")
            for j, (k, label, kind, ch) in enumerate(fs):
                default = {"bool": False, "pct": 100, "int": (ch or (0, 0))[0] if kind == "int" else 0}.get(kind, (ch or [""])[0])
                v = vals.get(k, default)
                if kind == "pct" and plat == "switch": v = int(round(float(v) * 100)) if isinstance(v, (int, float)) and v <= 1 else v
                meta = {"label": label, "type": "bool" if kind == "bool" else "int" if kind in ("int", "pct") else "str", "choices": ch if kind == "choice" else None,
                        "help": "0 - 100 %" if kind == "pct" else (f"{ch[0]} - {ch[1]}" if kind == "int" and ch else "")}
                fr, get, set_ = option_widget(body, meta, v); fr.grid(row=j // 2, column=j % 2, sticky="nw", padx=(0, 10), pady=4)
                widgets[k] = (get, set_, kind)
        def collect():
            out = {}
            for k, (get, _s, kind) in widgets.items():
                v = get()
                if kind == "pct" and plat == "switch": v = max(0, min(100, int(v))) / 100
                if k in vals or vals or plat != "switch": out[k] = v
            return out
        def save(and_restart=False):
            try: cfg.write(collect())
            except Exception as e: self.error(str(e)); return
            self.say(f"{name} settings saved (backup made).", OK)
            if and_restart and self.session:
                g = self.session["game"]; self.stop_game(); self.play(g)
                if dialog: dialog.destroy()
        def undo():
            try: ES.undo(cfg.tag, cfg.path); self.say("Restored the previous settings.", OK)
            except Exception as e: self.error(str(e)); return
            if dialog: dialog.destroy()
            else: self.show_settings_tab(plat)
        bar = tk.Frame(parent, bg=BG); bar.pack(fill="x", pady=(12, 0))
        button(bar, "Save Settings", save, "primary").pack(side="left")
        if restart: button(bar, "Apply & Restart Game", lambda: save(True), "play").pack(side="left", padx=8)
        button(bar, "Undo Last Save", undo, "ghost").pack(side="left", padx=8)
        tk.Label(bar, text="Emulators read settings when they start - restart the game to apply." if not restart else "", bg=BG, fg=MUTED, font=f(9)).pack(side="left", padx=8)

    def quit(self):
        if self.session:
            try:
                self.kill_emulator()
            except Exception: pass
            try: self._finish()
            except Exception: pass
        for x in (self.room_client, self.room_server, self.server):
            try:
                if x: x.stop()
            except Exception: pass
        try:
            if self.popup: self.popup.server = None; self.popup.quit()
        except Exception: pass
        try: self.presence.close()
        except Exception: pass
        self.root.destroy()


def main():
    if sys.platform == "win32":
        try:
            import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception: pass
    app = PokeHubApp(); app.root.mainloop()
