"""PokeHub window: Library | Randomizer | Mods & Profiles | Co-op | Saves | Settings."""
import os, queue, subprocess, sys, threading, time, traceback, webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import VERSION
from . import paths as P, library as LIB, launcher as LA, saves as SV, mods as MD, randomize as RZ, presets as PR, emulators as EM

BG, SURF, CARD, CARD2, LINE = "#121317", "#1b1d22", "#24262d", "#2e3139", "#3b3f49"
FG, MUTED, RED, RED_DK, TEAL, TEAL_DK = "#f5f6f8", "#b4b8c2", "#e60012", "#b0000e", "#00a6c8", "#00809b"
OK, WARN, ERR, GOLD = "#3fd17a", "#ffcc4d", "#ff6b78", "#ffd84a"
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
REASONS = {"before-play": "Before playing", "after-play": "After playing", "manual": "Manual backup",
           "before-restore": "Before a restore", "before-switch": "Before switching slots"}


def f(size=11, bold=False): return (FONT, size, "bold" if bold else "normal")


def open_path(p):
    if not p: return
    os.makedirs(p, exist_ok=True) if not os.path.exists(p) else None
    if sys.platform == "win32": os.startfile(p)  # noqa
    else: subprocess.Popen(["xdg-open", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class PokeHubApp:
    def __init__(self, root=None):
        self.settings = P.load_settings()
        try: P.autodetect(self.settings); P.save_settings(self.settings)
        except Exception: pass
        self.library = LIB.Library(); self.saves = SV.SaveManager(self.settings)
        self.q = queue.Queue(); self.selected = None; self.server = None; self.popup = None
        self.root = root or tk.Tk()
        r = self.root; r.title(f"PokeHub {VERSION}"); r.configure(bg=BG); r.geometry(f"{min(1240, r.winfo_screenwidth() - 40)}x{min(820, r.winfo_screenheight() - 80)}"); r.minsize(1000, 680)
        self._style()
        top = tk.Frame(r, bg=SURF, padx=20, pady=12); top.pack(fill="x")
        tk.Label(top, text="Poke", bg=SURF, fg=FG, font=f(22, True)).pack(side="left")
        tk.Label(top, text="Hub", bg=SURF, fg=RED, font=f(22, True)).pack(side="left")
        tk.Label(top, text=f"   Switch + DS games, randomizers & co-op  -  v{VERSION}", bg=SURF, fg=MUTED, font=f(11)).pack(side="left", pady=(6, 0))
        self.chips = tk.Frame(top, bg=SURF); self.chips.pack(side="right")
        self.nb = ttk.Notebook(r); self.nb.pack(fill="both", expand=True, padx=14, pady=(10, 4))
        self.tabs = {}
        for name in ("Library", "Randomizer", "Mods & Profiles", "Co-op", "Saves", "Settings"):
            fr = tk.Frame(self.nb, bg=BG, padx=16, pady=12); self.nb.add(fr, text=f"  {name}  "); self.tabs[name] = fr
        self.status = tk.Label(r, text="Ready.", bg=SURF, fg=MUTED, font=f(10), anchor="w", padx=16, pady=6); self.status.pack(fill="x", side="bottom")
        self.build_library(); self.build_randomizer(); self.build_mods(); self.build_coop(); self.build_saves(); self.build_settings()
        self._autowrap(r)
        self.refresh_all()
        r.bind("<Control-f>", lambda e: (self.nb.select(0), self.search.focus_set())); r.bind("<F5>", lambda e: self.rescan())
        r.protocol("WM_DELETE_WINDOW", self.quit); r.after(100, self._poll); r.after(1000, self._tick)

    # ------------------------------------------------------------ helpers
    def _style(self):
        st = ttk.Style(self.root); st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, font=f(11))
        st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
        st.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(16, 9), font=f(12, True), borderwidth=0)
        st.map("TNotebook.Tab", background=[("selected", RED), ("active", CARD2)], foreground=[("selected", "white"), ("active", FG)])
        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, rowheight=34, font=f(11), borderwidth=0)
        st.configure("Treeview.Heading", background=CARD2, foreground=FG, font=f(11, True), relief="flat", padding=(8, 6))
        st.map("Treeview", background=[("selected", RED_DK)], foreground=[("selected", "white")])
        st.map("Treeview.Heading", background=[("active", LINE)])
        st.configure("TCombobox", fieldbackground=CARD2, background=CARD2, foreground=FG, arrowcolor=FG, padding=6)
        st.map("TCombobox", fieldbackground=[("readonly", CARD2)], foreground=[("readonly", FG)], selectbackground=[("readonly", CARD2)])
        st.configure("Vertical.TScrollbar", background=CARD2, troughcolor=CARD, arrowcolor=FG, borderwidth=0)
        self.root.option_add("*TCombobox*Listbox.background", CARD2); self.root.option_add("*TCombobox*Listbox.foreground", FG)
        self.root.option_add("*TCombobox*Listbox.font", f(11)); self.root.option_add("*TCombobox*Listbox.selectBackground", RED_DK)

    def btn(self, parent, text, cmd, kind="secondary", big=False, **kw):
        colors = {"primary": (RED, RED_DK, "white"), "teal": (TEAL, TEAL_DK, "white"), "success": ("#1f9d55", "#17803f", "white"),
                  "secondary": (CARD2, LINE, FG)}[kind]
        b = tk.Button(parent, text=text, command=cmd, bg=colors[0], fg=colors[2], activebackground=colors[1], activeforeground=colors[2],
                      relief="flat", bd=0, cursor="hand2", font=f(14 if big else 11, True), padx=22 if big else 14, pady=10 if big else 6,
                      highlightthickness=2, highlightbackground=parent.cget("bg"), highlightcolor=GOLD, **kw)
        b.bind("<Enter>", lambda e: b.configure(bg=colors[1])); b.bind("<Leave>", lambda e: b.configure(bg=colors[0]))
        return b

    def card(self, parent, title=None, helper=None, **pack):
        c = tk.Frame(parent, bg=CARD, padx=16, pady=12)
        if pack is not None: c.pack(**({"fill": "x", "pady": (0, 10)} | pack))
        if title: tk.Label(c, text=title, bg=CARD, fg=FG, font=f(13, True), anchor="w").pack(fill="x")
        if helper: tk.Label(c, text=helper, bg=CARD, fg=MUTED, font=f(10), anchor="w", justify="left", wraplength=520).pack(fill="x", pady=(2, 8))
        return c

    def header(self, tab, title, helper):
        h = tk.Frame(tab, bg=BG); h.pack(fill="x", pady=(0, 10))
        tk.Label(h, text=title, bg=BG, fg=FG, font=f(20, True), anchor="w").pack(fill="x")
        tk.Label(h, text=helper, bg=BG, fg=MUTED, font=f(11), anchor="w", justify="left").pack(fill="x")
        return h

    def entry(self, parent, var, width=40, **kw):
        return tk.Entry(parent, textvariable=var, width=width, bg=CARD2, fg=FG, insertbackground=FG, relief="flat", font=f(11),
                        highlightthickness=1, highlightbackground=LINE, highlightcolor=TEAL, disabledbackground=CARD, disabledforeground=MUTED, **kw)

    def check(self, parent, text, var, bg=CARD, **kw):
        return tk.Checkbutton(parent, text=text, variable=var, bg=bg, fg=FG, selectcolor=BG, activebackground=bg, activeforeground=FG,
                              font=f(11, True), anchor="w", highlightthickness=0, **kw)

    def radio(self, parent, text, var, value, bg=CARD, **kw):
        return tk.Radiobutton(parent, text=text, variable=var, value=value, bg=bg, fg=FG, selectcolor=BG, activebackground=bg,
                              activeforeground=FG, font=f(11, True), anchor="w", highlightthickness=0, **kw)

    def _autowrap(self, w):
        """Labels with wraplength re-wrap to the space they actually get, so nothing is ever clipped."""
        for c in w.winfo_children():
            if isinstance(c, tk.Label) and int(str(c.cget("wraplength")) or 0) > 0:
                c.bind("<Configure>", lambda e, l=c: l.configure(wraplength=max(120, e.width - 8)), add="+")
            self._autowrap(c)

    def say(self, text, color=MUTED): self.status.configure(text=text, fg=color)

    def call(self, fn, *a): self.q.put((fn, a))

    def _poll(self):
        try:
            while True:
                fn, a = self.q.get_nowait(); fn(*a)
        except queue.Empty: pass
        self.root.after(100, self._poll)

    def bg(self, work, done=None, fail=None):
        def run():
            try: res = work()
            except Exception as e:  # noqa: BLE001
                traceback.print_exc(); self.call(fail or (lambda ex: self.error(str(ex))), e); return
            if done: self.call(done, res)
        threading.Thread(target=run, daemon=True).start()

    def error(self, msg, title="Oops"):
        self.say(msg, ERR); messagebox.showerror(title, msg, parent=self.root)

    def ryu_dir(self): return P.ryujinx_data_dir(self.settings)

    def save_settings(self): P.save_settings(self.settings)

    def refresh_all(self):
        self.refresh_chips(); self.refresh_library(); self.refresh_mods(); self.refresh_saves_games(); self.refresh_settings()

    def status_items(self):
        s = self.settings; keys, fw = P.nintendo_files_status(self.ryu_dir())
        ds = bool(s.get("melonds_exe") or s.get("desmume_exe"))
        return [("Ryujinx", bool(s.get("ryujinx_exe"))), ("DS emulator", ds), ("Switch keys", keys), ("Firmware", fw)]

    def refresh_chips(self):
        for w in self.chips.winfo_children(): w.destroy()
        for name, ok in self.status_items():
            l = tk.Label(self.chips, text=("\u2713 " if ok else "\u2717 ") + name, bg=("#173d27" if ok else "#4a1c22"), fg=(OK if ok else ERR),
                         font=f(10, True), padx=10, pady=4, cursor="hand2")
            l.pack(side="left", padx=4); l.bind("<Button-1>", lambda e: self.nb.select(5))

    # ------------------------------------------------------------ Library
    def build_library(self):
        t = self.tabs["Library"]
        self.header(t, "Your Games", "All your Switch and DS games in one place. Pick a game, then press the big Play button.")
        g = tk.Frame(t, bg=CARD, padx=16, pady=12); g.pack(fill="x", pady=(0, 10)); self.guide = g
        steps = tk.Frame(g, bg=CARD); steps.pack(fill="x")
        for i, (a, b) in enumerate((("Add your games", "Auto-Find or pick the folder with your .nsp / .xci / .nds files"),
                                    ("Pick a game", "Click it in the list"),
                                    ("Press Play", "Saves are backed up automatically"))):
            s = tk.Frame(steps, bg=CARD); s.pack(side="left", padx=(0, 22))
            tk.Label(s, text=str(i + 1), bg=RED, fg="white", font=f(13, True), width=2).pack(side="left", padx=(0, 8))
            tx = tk.Frame(s, bg=CARD); tx.pack(side="left")
            tk.Label(tx, text=a, bg=CARD, fg=FG, font=f(12, True), anchor="w").pack(anchor="w")
            tk.Label(tx, text=b, bg=CARD, fg=MUTED, font=f(9), anchor="w").pack(anchor="w")
        bb = tk.Frame(g, bg=CARD); bb.pack(fill="x", pady=(10, 0))
        self.btn(bb, "Auto-Find My Games", self.auto_find, "primary").pack(side="left", padx=4)
        self.btn(bb, "Add Games Folder...", self.add_folder).pack(side="left", padx=4)
        self.btn(bb, "Add One Game...", self.add_one).pack(side="left", padx=4)
        self.emu_banner = tk.Frame(t, bg="#3a2a10", padx=16, pady=8)
        self.emu_banner_lbl = tk.Label(self.emu_banner, bg="#3a2a10", fg=WARN, font=f(11, True), anchor="w")
        self.emu_banner_lbl.pack(side="left")
        self.btn(self.emu_banner, "Set Up Emulators (1 click)", lambda: self.nb.select(5), "teal").pack(side="right")
        body = tk.Frame(t, bg=BG); body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=BG); left.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(left, bg=BG); bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text="Search", bg=BG, fg=MUTED, font=f(11)).pack(side="left")
        self.q_var = tk.StringVar(); self.q_var.trace_add("write", lambda *a: self.refresh_library())
        self.search = self.entry(bar, self.q_var, 28); self.search.pack(side="left", padx=8, ipady=4)
        self.plat_var = tk.StringVar(value="All systems")
        cb = ttk.Combobox(bar, textvariable=self.plat_var, values=["All systems", "Switch only", "DS only"], state="readonly", width=13, font=f(11))
        cb.pack(side="left", padx=4); cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_library())
        self.fav_var = tk.BooleanVar(); self.check(bar, "Favorites only", self.fav_var, bg=BG, command=self.refresh_library).pack(side="left", padx=10)
        self.btn(bar, "Rescan", self.rescan).pack(side="right")
        tf = tk.Frame(left, bg=BG); tf.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tf, columns=("fav", "title", "sys", "time", "last"), show="headings", selectmode="browse")
        for c, txt, w, anc in (("fav", "\u2605", 40, "center"), ("title", "Game", 330, "w"), ("sys", "System", 90, "center"),
                               ("time", "Played", 90, "center"), ("last", "Last played", 150, "center")):
            self.tree.heading(c, text=txt); self.tree.column(c, width=w, anchor=anc, stretch=(c == "title"))
        self.tree.tag_configure("switch", foreground="#ff8a8a"); self.tree.tag_configure("ds", foreground="#7fdcf0")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview); self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select()); self.tree.bind("<Double-1>", lambda e: self.play())
        self.tree.bind("<Return>", lambda e: self.play())
        self.empty_lbl = tk.Label(tf, text="No games yet - click  Auto-Find My Games  above.", bg=CARD, fg=MUTED, font=f(12))
        right = tk.Frame(body, bg=CARD, padx=18, pady=16, width=380); right.pack(side="right", fill="y", padx=(12, 0)); right.pack_propagate(False)
        self.d_badge = tk.Label(right, text="", bg=CARD, fg="white", font=f(10, True), padx=8, pady=2); self.d_badge.pack(anchor="w")
        self.d_title = tk.Label(right, text="Pick a game", bg=CARD, fg=FG, font=f(16, True), wraplength=340, justify="left", anchor="w")
        self.d_title.pack(fill="x", pady=(8, 4))
        self.d_info = tk.Label(right, text="Your selected game shows up here.", bg=CARD, fg=MUTED, font=f(10), wraplength=340, justify="left", anchor="w")
        self.d_info.pack(fill="x")
        self.play_btn = self.btn(right, "\u25B6  PLAY", self.play, "success", big=True); self.play_btn.pack(fill="x", pady=(16, 10))
        grid = tk.Frame(right, bg=CARD); grid.pack(fill="x")
        for i, (txt, cmd) in enumerate((("Randomize", self.goto_randomize), ("Mods", self.goto_mods), ("Saves", self.goto_saves),
                                        ("Open Folder", self.open_game_folder))):
            self.btn(grid, txt, cmd).grid(row=i // 2, column=i % 2, sticky="ew", padx=3, pady=3)
        grid.columnconfigure(0, weight=1); grid.columnconfigure(1, weight=1)
        self.fav_btn = self.btn(right, "\u2606  Add to Favorites", self.toggle_fav); self.fav_btn.pack(fill="x", pady=(6, 0))
        tk.Label(right, text="Tip: double-click a game to play. Ctrl+F searches.", bg=CARD, fg=MUTED, font=f(9)).pack(side="bottom", anchor="w")

    def refresh_library(self):
        plat = {"Switch only": "switch", "DS only": "ds"}.get(self.plat_var.get())
        games = self.library.list(self.q_var.get(), self.fav_var.get(), plat)
        sel = self.selected
        self.tree.delete(*self.tree.get_children())
        for gm in games:
            self.tree.insert("", "end", iid=gm["path"], tags=(gm["platform"],),
                             values=("\u2605" if gm["favorite"] else "", gm["title"], gm["platform"].upper(), LIB.fmt_playtime(gm["playtime"]), LIB.fmt_when(gm["last_played"])))
        if self.library.games: self.empty_lbl.place_forget()
        else: self.empty_lbl.place(relx=0.5, rely=0.4, anchor="center")
        if sel and self.tree.exists(sel): self.tree.selection_set(sel)
        s = self.settings; miss = [n for n, k in (("Ryujinx (Switch)", "ryujinx_exe"),) if not s.get(k)]
        if not (s.get("melonds_exe") or s.get("desmume_exe")): miss.append("a DS emulator")
        if miss:
            self.emu_banner_lbl.configure(text="Not installed yet: " + " and ".join(miss) + ".  PokeHub can download it for you.")
            self.emu_banner.pack(fill="x", pady=(0, 10), after=self.guide)
        else: self.emu_banner.pack_forget()
        self.on_select()

    def game(self): return self.library.games.get(self.selected) if self.selected else None

    def on_select(self):
        s = self.tree.selection(); self.selected = s[0] if s else self.selected
        gm = self.game()
        if not gm:
            self.d_badge.configure(text="", bg=CARD); self.d_title.configure(text="Pick a game"); return
        sw = gm["platform"] == "switch"
        self.d_badge.configure(text="SWITCH" if sw else "DS", bg=RED if sw else TEAL)
        self.d_title.configure(text=gm["title"])
        saves = SV.save_sources(gm, self.settings)
        emu = "Ryujinx" if sw else (LA.ds_emulator(self.settings)[0] or "no DS emulator").replace("melonds", "melonDS").replace("desmume", "DeSmuME")
        self.d_info.configure(text=f"Plays with: {emu}\nPlaytime: {LIB.fmt_playtime(gm['playtime'])}   Last played: {LIB.fmt_when(gm['last_played'])}\n"
                                   f"Save file: {'found' if saves else 'none yet'}\nFile: {os.path.basename(gm['path'])}")
        self.fav_btn.configure(text=("\u2605  Remove from Favorites" if gm["favorite"] else "\u2606  Add to Favorites"))

    def auto_find(self):
        self.say("Looking for games in Downloads, Desktop, Documents, Games and ROMs...", WARN)
        self.bg(self.library.auto_find, lambda n: (self.refresh_library(), self.refresh_saves_games(),
                self.say(f"Found {n} new game(s)." if n else "No new games found - try 'Add Games Folder...'.", OK if n else WARN)))

    def add_folder(self):
        d = filedialog.askdirectory(title="Pick the folder with your games (.nsp / .xci / .nds)", parent=self.root)
        if d: self.bg(lambda: self.library.add_folder(d), lambda n: (self.refresh_library(), self.refresh_saves_games(), self.say(f"Added {n} game(s) from {d}", OK)))

    def add_one(self):
        p = filedialog.askopenfilename(title="Pick a game", filetypes=[("Games", "*.nsp *.xci *.nds"), ("All files", "*.*")], parent=self.root)
        if p and self.library.add_game(p): self.library.save(); self.refresh_library(); self.refresh_saves_games(); self.say("Game added.", OK)

    def rescan(self):
        self.bg(self.library.rescan, lambda n: (self.refresh_library(), self.say(f"Rescanned - {n} new game(s).", OK)))

    def toggle_fav(self):
        if self.game(): self.library.toggle_favorite(self.selected); self.refresh_library()

    def open_game_folder(self):
        if self.game(): open_path(os.path.dirname(self.selected))

    def play(self):
        gm = self.game()
        if not gm: self.say("Pick a game in the list first.", WARN); return
        try:
            LA.play(gm, self.settings, self.library, self.saves, on_exit=lambda g, s: self.call(self._played, g, s))
        except LA.LaunchError as e:
            if messagebox.askyesno("Emulator needed", f"{e}\n\nOpen Settings now?", parent=self.root): self.nb.select(5)
            return
        except OSError as e:
            self.error(f"Couldn't start the emulator: {e}"); return
        self.say(f"Playing {gm['title']} - your save was backed up first.", OK)

    def _played(self, g, secs):
        self.refresh_library(); self.refresh_saves(); self.say(f"Welcome back! Played {g['title']} for {LIB.fmt_playtime(secs)}. Save backed up.", OK)

    def goto_randomize(self):
        gm = self.game()
        if gm:
            self.sys_var.set("switch" if gm["platform"] == "switch" else "ds")
            if gm["platform"] == "ds": self.nds_var.set(gm["path"])
            self.on_sys()
        self.nb.select(1)

    def goto_mods(self):
        gm = self.game()
        if gm and gm.get("title_id"): self.refresh_mods(gm["title_id"].lower())
        self.nb.select(2)

    def goto_saves(self):
        gm = self.game()
        if gm: self.sv_game.set(self._game_label(gm)); self.refresh_saves()
        self.nb.select(4)

    # ------------------------------------------------------------ Randomizer
    def build_randomizer(self):
        t = self.tabs["Randomizer"]; rs = self.settings["randomizer"]
        self.header(t, "Randomizer", "Make a brand-new adventure: new starters, surprise wild Pokemon, tougher trainers. Same seed = same game for your brother.")
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = tk.Frame(cols, bg=BG); left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        right = tk.Frame(cols, bg=BG); right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        c1 = self.card(left, "1. Which game?")
        self.sys_var = tk.StringVar(value="switch")
        self.radio(c1, "Switch  -  Pokemon Brilliant Diamond", self.sys_var, "switch", command=self.on_sys).pack(anchor="w")
        self.radio(c1, "DS  -  a .nds Pokemon game (Black 2, Platinum, HeartGold...)", self.sys_var, "ds", command=self.on_sys).pack(anchor="w")
        c2 = self.card(left, "2. Point to your game"); self.src_card = c2
        self.src_lbl = tk.Label(c2, bg=CARD, fg=MUTED, font=f(10), anchor="w", justify="left", wraplength=520); self.src_lbl.pack(fill="x", pady=(2, 6))
        row = tk.Frame(c2, bg=CARD); row.pack(fill="x")
        self.dump_var = tk.StringVar(value=self.settings.get("bdsp_dump", "")); self.nds_var = tk.StringVar(value=self.settings.get("last_nds", ""))
        self.src_entry = self.entry(row, self.dump_var, 44); self.src_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.btn(row, "Browse...", self.pick_source).pack(side="left", padx=(8, 0))
        self.src_ok = tk.Label(c2, text="", bg=CARD, font=f(10, True), anchor="w", justify="left", wraplength=520); self.src_ok.pack(fill="x", pady=(6, 0))
        c4 = self.card(left, "4. Seed", "The seed decides everything. Send it to your brother and you both get the exact same randomized game.")
        sr = tk.Frame(c4, bg=CARD); sr.pack(fill="x")
        self.seed_var = tk.StringVar(value=str(rs.get("seed") or RZ.random_seed()))
        self.entry(sr, self.seed_var, 14).pack(side="left", ipady=4)
        self.btn(sr, "New Random Seed", lambda: self.seed_var.set(str(RZ.random_seed()))).pack(side="left", padx=6)
        self.btn(sr, "Copy Seed for Brother", self.copy_seed, "teal").pack(side="left", padx=6)
        self.btn(sr, "Paste Brother's Seed", self.paste_seed).pack(side="left", padx=6)
        self.rand_btn = self.btn(left, "Randomize & Apply", self.do_randomize, "primary", big=True); self.rand_btn.pack(fill="x", pady=(4, 0))
        c3 = self.card(right, "3. What should be random?", "Tick what you want shuffled. Not sure? The defaults are a great first run.")
        grid = tk.Frame(c3, bg=CARD); grid.pack(fill="x")
        self.opt_vars = {}
        saved = {**RZ.DEFAULT_SIMPLE, **rs.get("options", {})}
        for i, (k, name, helptext) in enumerate(RZ.SIMPLE):
            cell = tk.Frame(grid, bg=CARD); cell.grid(row=i // 3, column=i % 3, sticky="nw", padx=(0, 14), pady=3)
            v = tk.BooleanVar(value=saved.get(k, False)); self.opt_vars[k] = v
            self.check(cell, name, v).pack(anchor="w")
            tk.Label(cell, text=helptext, bg=CARD, fg=MUTED, font=f(9), wraplength=165, justify="left").pack(anchor="w", padx=(24, 0))
        dr = tk.Frame(c3, bg=CARD); dr.pack(fill="x", pady=(10, 0))
        tk.Label(dr, text="Difficulty", bg=CARD, fg=FG, font=f(11, True)).pack(side="left")
        self.diff_var = tk.StringVar(value=rs.get("difficulty", "normal").capitalize())
        ttk.Combobox(dr, textvariable=self.diff_var, values=[d.capitalize() for d in RZ.DIFFICULTIES], state="readonly", width=10, font=f(11)).pack(side="left", padx=8)
        tk.Label(c3, text="Easy = chill, Normal = the real game, Hard / Brutal = tough trainers", bg=CARD, fg=MUTED, font=f(9), anchor="w", justify="left", wraplength=400).pack(fill="x")
        lc = self.card(right, "Progress", fill="both", expand=True)
        self.rlog = tk.Text(lc, height=7, bg=BG, fg=FG, font=(("Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"), 10), relief="flat", wrap="word")
        self.rlog.pack(fill="both", expand=True)
        self.on_sys()

    def on_sys(self):
        if self.sys_var.get() == "switch":
            self.src_entry.configure(textvariable=self.dump_var)
            self.src_lbl.configure(text="Your Brilliant Diamond game dump folder.  How: in Ryujinx right-click Brilliant Diamond > Extract Data > RomFS, "
                                        "then ExeFS. Pick the folder that holds both. PokeHub remembers it.")
        else:
            self.src_entry.configure(textvariable=self.nds_var)
            self.src_lbl.configure(text="Your original .nds game file. Your original stays untouched - the new random version is saved next to it and added to your Library.")
        self.check_source()

    def check_source(self):
        if self.sys_var.get() == "switch":
            d = self.dump_var.get().strip()
            if not d: self.src_ok.configure(text="No folder picked yet.", fg=WARN); return
            self.src_ok.configure(text="Checking your dump...", fg=MUTED)
            self.bg(lambda: RZ.check_bdsp_dump(d), lambda r: self.src_ok.configure(
                text=("\u2713 Game files found - ready!" + ("" if "main" in r[0] else "  (no ExeFS 'main': wild/starters/60 FPS need it)")) if not r[1]
                else "\u2717 Missing: " + ", ".join(r[1]) + " - pick the folder with your RomFS dump.", fg=OK if not r[1] else ERR))
        else:
            p = self.nds_var.get().strip()
            ok = p.lower().endswith(".nds") and os.path.isfile(p)
            self.src_ok.configure(text="\u2713 ROM found - ready!" if ok else ("No .nds picked yet." if not p else "\u2717 That file wasn't found."), fg=OK if ok else WARN)

    def pick_source(self):
        if self.sys_var.get() == "switch":
            d = filedialog.askdirectory(title="Pick your Brilliant Diamond dump folder (RomFS + ExeFS)", parent=self.root)
            if d: self.dump_var.set(d); self.settings["bdsp_dump"] = d
        else:
            p = filedialog.askopenfilename(title="Pick your original .nds game", filetypes=[("DS games", "*.nds")], parent=self.root)
            if p: self.nds_var.set(p); self.settings["last_nds"] = p
        self.save_settings(); self.check_source()

    def rand_state(self):
        return {"seed": self.seed_var.get().strip(), "difficulty": self.diff_var.get().lower(), "options": {k: v.get() for k, v in self.opt_vars.items()}}

    def copy_seed(self):
        st = self.rand_state()
        txt = RZ.share_text("BDSP" if self.sys_var.get() == "switch" else "DS", st["seed"], st["options"], st["difficulty"])
        self.root.clipboard_clear(); self.root.clipboard_append(txt); self.say("Copied! Paste it to your brother: " + txt, OK)

    def paste_seed(self):
        try: txt = self.root.clipboard_get()
        except tk.TclError: txt = ""
        r = RZ.parse_share_text(txt)
        if r is None and txt.strip().isdigit(): r = (int(txt.strip()), None, None)
        if r is None: self.error("Copy your brother's PokeHub seed first (it starts with 'PokeHub seed').", "No seed on clipboard"); return
        seed, opts, diff = r; self.seed_var.set(str(seed))
        for k, v in (opts or {}).items(): self.opt_vars[k].set(v)
        if diff: self.diff_var.set(diff.capitalize())
        self.say(f"Loaded seed {seed} from your brother.", OK)

    def rlog_add(self, m): self.rlog.insert("end", str(m) + "\n"); self.rlog.see("end")

    def do_randomize(self):
        st = self.rand_state()
        try: seed = int(st["seed"])
        except ValueError: self.error("The seed has to be a number. Click 'New Random Seed'."); return
        self.settings["randomizer"] = st; self.save_settings()
        self.rlog.delete("1.0", "end"); self.rand_btn.configure(state="disabled", text="Randomizing... (about a minute)")
        log = lambda m: self.call(self.rlog_add, m)
        if self.sys_var.get() == "switch":
            dump = self.dump_var.get().strip(); self.settings["bdsp_dump"] = dump
            work = lambda: RZ.run_bdsp(dump, st["options"], seed, self.ryu_dir(), st["difficulty"], progress=log)
        else:
            rom = self.nds_var.get().strip(); self.settings["last_nds"] = rom
            if not os.path.isfile(rom): self.rand_btn.configure(state="normal", text="Randomize & Apply"); self.error("Pick your .nds file in step 2 first."); return
            work = lambda: RZ.run_nds(rom, st["options"], seed, st["difficulty"], log=log)
        self.bg(work, self._rand_done, self._rand_fail)

    def _rand_done(self, res):
        self.rand_btn.configure(state="normal", text="Randomize & Apply")
        out, code = res
        if self.sys_var.get() == "switch":
            msg = f"Done! The mod is installed in Ryujinx as BDSP_Randomizer.\nStart a NEW save to play it.\n{out}"
        else:
            self.library.add_game(out); self.library.save(); self.refresh_library(); self.refresh_saves_games()
            msg = f"Done! Your randomized game was added to the Library:\n{os.path.basename(out)}"
        self.rlog_add(msg); self.refresh_mods(); self.say(msg.splitlines()[0], OK); messagebox.showinfo("Randomized!", msg, parent=self.root)

    def _rand_fail(self, e):
        self.rand_btn.configure(state="normal", text="Randomize & Apply"); self.rlog_add(f"ERROR: {e}"); self.error(str(e), "Randomizer")

    # ------------------------------------------------------------ Mods
    def build_mods(self):
        t = self.tabs["Mods & Profiles"]
        self.header(t, "Mods & Profiles", "Turn Ryujinx mods on or off, or switch your whole setup with one click.")
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = self.card(cols, "Mods for this game", "Double-click a mod (or press the button) to turn it on or off.", side="left", fill="both", expand=True, padx=(0, 6))
        row = tk.Frame(left, bg=CARD); row.pack(fill="x", pady=(0, 8))
        self.mod_game = tk.StringVar()
        self.mod_cb = ttk.Combobox(row, textvariable=self.mod_game, state="readonly", width=48, font=f(11)); self.mod_cb.pack(side="left")
        self.mod_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_mod_list())
        self.mod_tree = ttk.Treeview(left, columns=("on", "name"), show="headings", height=10, selectmode="browse")
        self.mod_tree.heading("on", text="Status"); self.mod_tree.column("on", width=90, anchor="center", stretch=False)
        self.mod_tree.heading("name", text="Mod"); self.mod_tree.column("name", width=300, anchor="w")
        self.mod_tree.tag_configure("on", foreground=OK); self.mod_tree.tag_configure("off", foreground=MUTED)
        self.mod_tree.pack(fill="both", expand=True); self.mod_tree.bind("<Double-1>", lambda e: self.toggle_mod()); self.mod_tree.bind("<Return>", lambda e: self.toggle_mod())
        br = tk.Frame(left, bg=CARD); br.pack(fill="x", pady=(8, 0))
        self.btn(br, "Turn On / Off", self.toggle_mod, "teal").pack(side="left")
        self.btn(br, "Open Mods Folder", lambda: open_path(os.path.join(self.ryu_dir(), "mods", "contents"))).pack(side="left", padx=8)
        self.mod_msg = tk.Label(left, text="", bg=CARD, fg=MUTED, font=f(10), anchor="w", wraplength=520, justify="left"); self.mod_msg.pack(fill="x", pady=(6, 0))
        right = tk.Frame(cols, bg=BG); right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        pc = self.card(right, "Profiles", "A profile remembers which mods are on. 'Co-op' = just co-op, 'Randomized + Co-op' = both.")
        self.prof_list = tk.Listbox(pc, height=6, bg=CARD2, fg=FG, font=f(12), selectbackground=RED_DK, relief="flat", highlightthickness=0, activestyle="none")
        self.prof_list.pack(fill="x"); self.prof_list.bind("<Double-1>", lambda e: self.apply_profile())
        pr = tk.Frame(pc, bg=CARD); pr.pack(fill="x", pady=(8, 0))
        self.btn(pr, "Use This Profile", self.apply_profile, "primary").pack(side="left")
        self.btn(pr, "Delete", self.delete_profile).pack(side="left", padx=8)
        nr = tk.Frame(pc, bg=CARD); nr.pack(fill="x", pady=(8, 0))
        self.prof_name = tk.StringVar(); self.entry(nr, self.prof_name, 20).pack(side="left", ipady=4)
        self.btn(nr, "+ Save Current Mods as Profile", self.new_profile).pack(side="left", padx=8)
        bc = self.card(right, "Share your setup with your brother", "Makes a tiny .zip with your mod profile, randomizer seed and co-op room. No games, firmware or keys - ever.")
        bb = tk.Frame(bc, bg=CARD); bb.pack(fill="x")
        self.btn(bb, "Export Setup for Brother (.zip)", self.export_bundle, "teal").pack(side="left")
        self.btn(bb, "Import Setup from Brother", self.import_bundle).pack(side="left", padx=8)

    def mm(self): return MD.ModManager(self.ryu_dir())

    def _tid_label(self, tid):
        name = LIB.KNOWN_TITLES.get(tid.upper()) or next((g["title"] for g in self.library.games.values() if g.get("title_id", "").lower() == tid), None)
        return f"{name or 'Game'}  ({tid})"

    def refresh_mods(self, want=None):
        m = self.mm(); tids = m.titles()
        if P.BD_TID not in tids: tids = [P.BD_TID] + tids
        self.mod_tids = tids; labels = [self._tid_label(x) for x in tids]; self.mod_cb.configure(values=labels)
        cur = want or (self.mod_tids[labels.index(self.mod_game.get())] if self.mod_game.get() in labels else P.BD_TID)
        if cur in tids: self.mod_game.set(labels[tids.index(cur)])
        self.refresh_mod_list(); self.refresh_profiles()

    def cur_tid(self):
        labels = [self._tid_label(x) for x in self.mod_tids]
        return self.mod_tids[labels.index(self.mod_game.get())] if self.mod_game.get() in labels else P.BD_TID

    def refresh_mod_list(self):
        self.mod_tree.delete(*self.mod_tree.get_children())
        mods = self.mm().list_mods(self.cur_tid())
        for x in mods: self.mod_tree.insert("", "end", iid=x["name"], values=("\u25CF ON" if x["enabled"] else "\u25CB OFF", x["name"]), tags=("on" if x["enabled"] else "off",))
        self.mod_msg.configure(text="" if mods else "No mods for this game yet. Install Co-op on the Co-op tab or run the Randomizer to add some.")

    def toggle_mod(self):
        s = self.mod_tree.selection()
        if not s: self.say("Pick a mod first.", WARN); return
        name = s[0]; on = "ON" in self.mod_tree.item(name)["values"][0]
        self.mm().set_enabled(self.cur_tid(), name, not on); self.refresh_mod_list(); self.mod_tree.selection_set(name)
        self.say(f"{name} is now {'OFF' if on else 'ON'}.", OK)

    def refresh_profiles(self):
        profs, active = self.mm().profiles(); self.prof_names = list(profs)
        self.prof_list.delete(0, "end")
        for n in self.prof_names: self.prof_list.insert("end", ("\u25CF  " if n == active else "     ") + n + ("   (active)" if n == active else ""))

    def sel_profile(self):
        s = self.prof_list.curselection(); return self.prof_names[s[0]] if s else None

    def apply_profile(self):
        n = self.sel_profile()
        if not n: self.say("Pick a profile first.", WARN); return
        on, missing = self.mm().apply_profile(n); self.refresh_mods()
        self.say(f"Profile '{n}' is on." + (f"  Not installed yet: {', '.join(missing)}" if missing else ""), WARN if missing else OK)

    def new_profile(self):
        try: self.mm().save_profile(self.prof_name.get()); self.prof_name.set(""); self.refresh_profiles(); self.say("Profile saved.", OK)
        except ValueError as e: self.error(str(e))

    def delete_profile(self):
        n = self.sel_profile()
        if n and messagebox.askyesno("Delete profile", f"Delete the profile '{n}'? (Your mods stay installed.)", parent=self.root):
            self.mm().delete_profile(n); self.refresh_profiles()

    def export_bundle(self):
        p = filedialog.asksaveasfilename(title="Save setup for your brother", defaultextension=".zip", initialfile="PokeHub_Setup_for_Brother.zip",
                                         filetypes=[("Zip", "*.zip")], parent=self.root)
        if not p: return
        m = self.mm(); _, active = m.profiles()
        MD.export_bundle(p, m.enabled_mods(), active, {**self.rand_state(), "system": self.sys_var.get()}, self.coop_values())
        self.say(f"Saved {os.path.basename(p)} - send it to your brother!", OK); open_path(os.path.dirname(p))

    def import_bundle(self):
        p = filedialog.askopenfilename(title="Pick the setup .zip from your brother", filetypes=[("Zip", "*.zip")], parent=self.root)
        if not p: return
        try: d = MD.import_bundle(p)
        except Exception as e: self.error(f"Couldn't read that file: {e}"); return
        r = d.get("randomizer") or {}
        if r.get("seed"): self.seed_var.set(str(r["seed"]))
        for k, v in (r.get("options") or {}).items():
            if k in self.opt_vars: self.opt_vars[k].set(v)
        if r.get("difficulty"): self.diff_var.set(r["difficulty"].capitalize())
        c = d.get("coop") or {}
        if c.get("room"): self.c_vars["room"].set(c["room"])
        if c.get("mode") == "host": self.c_mode.set("join"); self.on_cmode()
        prof = d.get("profile"); m = self.mm(); profs, _ = m.profiles()
        if prof and prof not in profs and d.get("enabled_mods"):
            profs[prof] = d["enabled_mods"]; m._save_profiles(profs, None)
        self.refresh_profiles()
        self.say("Imported your brother's setup: seed, options, room" + (f" and profile '{prof}'" if prof else "") + ".", OK)

    # ------------------------------------------------------------ Co-op
    def build_coop(self):
        from . import coop as C
        self.C = C; t = self.tabs["Co-op"]; cs = self.settings["coop"]
        self.header(t, f"BDSP Co-op  (v{C.VERSION})", "Play Brilliant Diamond together. One of you hosts, the other joins - then Install and launch the game.")
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = tk.Frame(cols, bg=BG); left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        c1 = self.card(left, "1. Who are you?")
        self.c_mode = tk.StringVar(value=cs.get("mode", "host"))
        mr = tk.Frame(c1, bg=CARD); mr.pack(fill="x", pady=(4, 8))
        self.radio(mr, "I'm hosting", self.c_mode, "host", command=self.on_cmode).pack(side="left", padx=(0, 20))
        self.radio(mr, "I'm joining my brother", self.c_mode, "join", command=self.on_cmode).pack(side="left")
        form = tk.Frame(c1, bg=CARD); form.pack(fill="x"); self.c_vars = {}
        for i, (lbl, key, hint) in enumerate((("Your name", "name", "Must be different from your brother's"), ("Room code", "room", "Same for both of you, up to 8 letters"),
                                              ("Host's IP", "ip", "Joining? Type the IP your brother reads to you"), ("Port", "port", "Leave at 27015"))):
            tk.Label(form, text=lbl, bg=CARD, fg=FG, font=f(11, True)).grid(row=i, column=0, sticky="w", pady=4)
            v = tk.StringVar(value=str(cs.get(key, ""))); self.c_vars[key] = v
            e = self.entry(form, v, 22); e.grid(row=i, column=1, sticky="w", padx=10, ipady=3)
            if key == "ip": self.ip_entry = e
            tk.Label(form, text=hint, bg=CARD, fg=MUTED, font=f(9)).grid(row=i, column=2, sticky="w")
        self.lan = C.lan_ip()
        tk.Label(c1, text=f"Your IP:  {self.lan}   (hosting? read this to your brother)", bg=CARD, fg=OK, font=f(12, True), anchor="w").pack(fill="x", pady=(10, 0))
        c2 = self.card(left, "2. Go!")
        self.srv_btn = self.btn(c2, "Start Host Server", self.toggle_server, "teal"); self.srv_btn.pack(fill="x", pady=(0, 6))
        self.btn(c2, "Install Co-op to Ryujinx", self.install_coop, "primary", big=True).pack(fill="x", pady=(0, 6))
        self.btn(c2, "Open Live Co-op Dashboard", self.open_dashboard).pack(fill="x")
        self.c_status = tk.Label(c2, text="Server stopped.", bg=CARD, fg=MUTED, font=f(10), anchor="w", justify="left", wraplength=540); self.c_status.pack(fill="x", pady=(8, 0))
        self.c_warn = tk.Label(c2, text="", bg=CARD, fg=WARN, font=f(10, True), anchor="w", justify="left", wraplength=540); self.c_warn.pack(fill="x")
        right = self.card(cols, "What you get", side="left", fill="both", expand=True, padx=(6, 0))
        for a, b in (("See each other", "Your brother walks around in your game, live"), ("Live Party & Feed", "Both teams, HP and shinies in real time"),
                     ("Sinnoh Map", "Where each of you is right now"), ("Shared PC Box", "Drop a Pokemon in, your brother takes it out"),
                     ("Gift & Trade", "Send items or money, trade Pokemon safely"), ("Warp", "Teleport to your brother"),
                     ("Soul-Link", "Link catches for a Soul-Link Nuzlocke")):
            row = tk.Frame(right, bg=CARD); row.pack(fill="x", pady=3)
            tk.Label(row, text="\u2713", bg=CARD, fg=OK, font=f(12, True)).pack(side="left", anchor="n", padx=(0, 10))
            tx = tk.Frame(row, bg=CARD); tx.pack(side="left", fill="x", expand=True)
            tk.Label(tx, text=a, bg=CARD, fg=FG, font=f(11, True), anchor="w").pack(fill="x")
            tk.Label(tx, text=b, bg=CARD, fg=MUTED, font=f(9), anchor="w", justify="left", wraplength=400).pack(fill="x")
        tk.Label(right, text="How to play:\n1. Host clicks Start Host Server, then Install.\n2. Brother picks 'I'm joining', types the host's IP, then Install.\n"
                             "3. Both launch Brilliant Diamond from the Library.", bg=CARD, fg=FG, font=f(10), justify="left", anchor="w", wraplength=400).pack(fill="x", pady=(14, 0))
        try:
            info = C.payload_info()
            tk.Label(right, text="Co-op files: " + ", ".join(f"{n} ({s // 1024} KB)" for n, s, _ in info), bg=CARD, fg=MUTED, font=f(9), anchor="w").pack(fill="x", side="bottom")
        except OSError: pass
        self.on_cmode()

    def coop_values(self): return {k: v.get().strip() for k, v in self.c_vars.items()} | {"mode": self.c_mode.get()}

    def on_cmode(self):
        if self.c_mode.get() == "host":
            self.c_vars["ip"].set("127.0.0.1"); self.ip_entry.configure(state="disabled")
        else:
            self.ip_entry.configure(state="normal")
            if self.c_vars["ip"].get() == "127.0.0.1": self.c_vars["ip"].set("")
            if self.c_vars["name"].get().strip().lower() == "connor": self.c_vars["name"].set("Brother")

    def toggle_server(self):
        if self.server:
            self.server.stop(); self.server = None
            if self.popup: self.popup.server = None
        else:
            try: self.server = self.C.start_server(self.c_vars["port"].get(), P.data_path("trade_backups"))
            except (OSError, ValueError) as e: self.error(f"Couldn't start the server: {e}\n(Is another PokeHub or BDSPCoop already hosting?)"); return
            if self.popup: self.popup.server = self.server
        self._tick(once=True)

    def install_coop(self):
        v = self.coop_values(); self.settings["coop"] = v; self.save_settings()
        try: mod = self.C.install_coop(v["ip"], v["port"], v["room"], v["name"], self.ryu_dir())
        except Exception as e: self.error(str(e), "Co-op install"); return
        self.refresh_mods()
        extra = "\nNow also click 'Start Host Server'." if v["mode"] == "host" and not self.server else ""
        self.say("Co-op installed into Ryujinx!", OK)
        messagebox.showinfo("Co-op installed", f"Done! Co-op is installed and turned on.\nLaunch Brilliant Diamond from the Library to play together.{extra}\n\n{mod}", parent=self.root)

    def open_dashboard(self):
        if self.popup:
            try: self.popup.w.deiconify(); self.popup.w.lift(); return
            except tk.TclError: self.popup = None
        v = self.coop_values()
        self.popup = self.C.setup.App(master=self.root, defaults=v)
        self.popup.w.title(f"PokeHub - Live Co-op Dashboard (BDSP Co-op {self.C.VERSION})")
        if self.server: self.popup.server = self.server

        def close():
            if self.popup:
                self.server = self.popup.server; self.popup.server = None
                try: self.popup.quit()
                except tk.TclError: pass
                self.popup = None
        self.popup.w.protocol("WM_DELETE_WINDOW", close)

    def _tick(self, once=False):
        if self.popup:
            try: self.server = self.popup.server
            except Exception: pass
        if self.server:
            ps = self.server.players()
            self.srv_btn.configure(text="Stop Host Server")
            names = ", ".join(n for _r, _s, n in ps) or "nobody yet"
            self.c_status.configure(text=f"Server running on {self.lan}:{self.server.port} - keep PokeHub open.\nPlayers connected: {len(ps)} ({names})", fg=OK)
            self.c_warn.configure(text=self.C.duplicate_warning(ps))
        else:
            self.srv_btn.configure(text="Start Host Server"); self.c_status.configure(text="Server stopped.", fg=MUTED); self.c_warn.configure(text="")
        if not once: self.root.after(1000, self._tick)

    # ------------------------------------------------------------ Saves
    def build_saves(self):
        t = self.tabs["Saves"]
        self.header(t, "Saves & Backups", "Your save is backed up automatically every time you play. Restore an old one, or keep separate save slots.")
        row = tk.Frame(t, bg=BG); row.pack(fill="x", pady=(0, 10))
        tk.Label(row, text="Game", bg=BG, fg=FG, font=f(12, True)).pack(side="left")
        self.sv_game = tk.StringVar()
        self.sv_cb = ttk.Combobox(row, textvariable=self.sv_game, state="readonly", width=50, font=f(11)); self.sv_cb.pack(side="left", padx=10)
        self.sv_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_saves())
        self.sv_where = tk.Label(t, text="", bg=BG, fg=MUTED, font=f(10), anchor="w", justify="left", wraplength=1100); self.sv_where.pack(fill="x", pady=(0, 8))
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = self.card(cols, "Backups", "Newest first. Restoring always backs up your current save first.", side="left", fill="both", expand=True, padx=(0, 6))
        self.bk_tree = ttk.Treeview(left, columns=("when", "why", "size"), show="headings", height=9, selectmode="browse")
        for c, txt, w in (("when", "When", 200), ("why", "Why", 180), ("size", "Size", 90)):
            self.bk_tree.heading(c, text=txt); self.bk_tree.column(c, width=w, anchor="w" if c != "size" else "e")
        self.bk_tree.pack(fill="both", expand=True)
        br = tk.Frame(left, bg=CARD); br.pack(fill="x", pady=(8, 0))
        self.btn(br, "Back Up Now", self.backup_now, "teal").pack(side="left")
        self.btn(br, "Restore Selected", self.restore_backup, "primary").pack(side="left", padx=8)
        self.btn(br, "Open Backups Folder", lambda: open_path(self.saves.root)).pack(side="left")
        right = self.card(cols, "Save slots", "Keep different runs for the same game (e.g. 'Main Run' and 'Soul-Link with Bro').", side="left", fill="both", expand=True, padx=(6, 0))
        self.slot_list = tk.Listbox(right, height=7, bg=CARD2, fg=FG, font=f(12), selectbackground=RED_DK, relief="flat", highlightthickness=0, activestyle="none")
        self.slot_list.pack(fill="x")
        self.btn(right, "Switch to Selected Slot", self.switch_slot, "primary").pack(fill="x", pady=(8, 0))
        nr = tk.Frame(right, bg=CARD); nr.pack(fill="x", pady=(8, 0))
        self.slot_name = tk.StringVar(value="Main Run"); self.entry(nr, self.slot_name, 20).pack(side="left", ipady=4)
        self.btn(nr, "Save Current Game as Slot", self.new_slot).pack(side="left", padx=8)
        tk.Label(right, text="Switching saves your current progress into its slot first, then loads the other one. Close the game before switching.",
                 bg=CARD, fg=MUTED, font=f(9), wraplength=480, justify="left").pack(fill="x", pady=(8, 0))

    def _game_label(self, g): return f"[{g['platform'].upper()}]  {g['title']}"

    def refresh_saves_games(self):
        gs = sorted(self.library.games.values(), key=lambda g: g["title"].lower())
        self.sv_map = {self._game_label(g): g for g in gs}; self.sv_cb.configure(values=list(self.sv_map))
        if self.sv_game.get() not in self.sv_map and gs: self.sv_game.set(self._game_label(gs[0]))
        self.refresh_saves()

    def sv_cur(self): return getattr(self, "sv_map", {}).get(self.sv_game.get())

    def refresh_saves(self):
        g = self.sv_cur(); self.bk_tree.delete(*self.bk_tree.get_children()); self.slot_list.delete(0, "end")
        if not g: self.sv_where.configure(text="Add games on the Library tab first."); return
        src = SV.save_sources(g, self.settings)
        self.sv_where.configure(text=("Save found: " + "  |  ".join(src)) if src else "No save found for this game yet - play it once and it will show up here.", fg=OK if src else WARN)
        for b in self.saves.list_backups(g):
            self.bk_tree.insert("", "end", iid=b["id"], values=(time.strftime("%b %d %Y, %I:%M %p", time.localtime(b["time"])), REASONS.get(b["reason"], b["reason"]), f"{max(1, b['size'] // 1024)} KB"))
        names, active = self.saves.slots(g); self.slot_names = names
        for n in names: self.slot_list.insert("end", ("\u25CF  " if n == active else "     ") + n + ("   (playing now)" if n == active else ""))

    def backup_now(self):
        g = self.sv_cur()
        if not g: return
        self.say("Backed up!" if self.saves.snapshot(g, "manual") else "No save found to back up yet.", OK); self.refresh_saves()

    def restore_backup(self):
        g = self.sv_cur(); s = self.bk_tree.selection()
        if not (g and s): self.say("Pick a backup first.", WARN); return
        if messagebox.askyesno("Restore backup", "Put this backup back? Your current save gets backed up first, so you can undo.", parent=self.root):
            try: self.saves.restore(g, s[0]); self.say("Restored! (Your previous save is in the list as 'Before a restore'.)", OK)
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
        t = self.tabs["Settings"]
        self.header(t, "Settings", "PokeHub finds your emulators by itself. Anything with a red X can be fixed with one click.")
        cols = tk.Frame(t, bg=BG); cols.pack(fill="both", expand=True)
        left = tk.Frame(cols, bg=BG); left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        right = tk.Frame(cols, bg=BG); right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        c = self.card(left, "Emulators", EM.NOTE)
        self.set_rows = {}
        for key, label, kind in (("ryujinx_exe", "Ryujinx (Switch)", "ryujinx"), ("melonds_exe", "melonDS (DS)", "melonds"),
                                 ("desmume_exe", "DeSmuME (DS, optional)", None), ("ryujinx_data", "Ryujinx data folder", "dir")):
            r = tk.Frame(c, bg=CARD); r.pack(fill="x", pady=5)
            top = tk.Frame(r, bg=CARD); top.pack(fill="x")
            tk.Label(top, text=label, bg=CARD, fg=FG, font=f(11, True)).pack(side="left")
            badge = tk.Label(top, text="", font=f(9, True), padx=8, pady=1); badge.pack(side="left", padx=8)
            if kind in ("ryujinx", "melonds"): self.btn(top, "Download & Install", lambda k=kind: self.install_emu(k), "teal").pack(side="right")
            self.btn(top, "Browse...", lambda k=key: self.browse(k)).pack(side="right", padx=6)
            pl = tk.Label(r, text="", bg=CARD, fg=MUTED, font=f(9), anchor="w", wraplength=540, justify="left"); pl.pack(fill="x")
            self.set_rows[key] = (badge, pl)
        ar = tk.Frame(c, bg=CARD); ar.pack(fill="x", pady=(8, 0))
        self.btn(ar, "Auto-Detect Everything", self.autodetect, "primary").pack(side="left")
        tk.Label(ar, text="  DS games open with:", bg=CARD, fg=FG, font=f(10, True)).pack(side="left")
        self.ds_pref = tk.StringVar(value=self.settings.get("ds_emulator", "auto"))
        for v, txt in (("auto", "Auto"), ("melonds", "melonDS"), ("desmume", "DeSmuME")):
            self.radio(ar, txt, self.ds_pref, v, command=self.set_ds_pref).pack(side="left", padx=4)
        self.emu_msg = tk.Label(c, text="", bg=CARD, fg=MUTED, font=f(10, True), anchor="w"); self.emu_msg.pack(fill="x", pady=(6, 0))
        n = self.card(right, "Your Switch keys & firmware", "These come from your own Switch. PokeHub never includes or downloads them - it only checks that Ryujinx already has them.")
        self.nf_lbl = tk.Label(n, text="", bg=CARD, fg=FG, font=f(10, True), anchor="w", justify="left", wraplength=400); self.nf_lbl.pack(fill="x")
        gcard = self.card(right, "Graphics (Ryujinx)", "One click to set great-looking, smooth settings. Your old settings are backed up first.")
        self.res_var = tk.IntVar(value=2)
        for name, val in PR.PRESETS.items(): self.radio(gcard, name, self.res_var, val).pack(anchor="w")
        self.vsync_var = tk.BooleanVar(value=True); self.check(gcard, "VSync (no screen tearing)", self.vsync_var).pack(anchor="w", pady=(4, 0))
        gr = tk.Frame(gcard, bg=CARD); gr.pack(fill="x", pady=(8, 0))
        self.btn(gr, "Apply Graphics Preset", self.apply_gfx, "primary").pack(side="left")
        self.btn(gr, "Undo", self.undo_gfx).pack(side="left", padx=8)
        self.gfx_lbl = tk.Label(gcard, text="", bg=CARD, fg=MUTED, font=f(9), anchor="w", wraplength=540, justify="left"); self.gfx_lbl.pack(fill="x", pady=(6, 0))
        tk.Label(gcard, text="PS4 controller: plug it in, then in Ryujinx go to Options > Settings > Input > Player 1 and pick your DualShock 4.",
                 bg=CARD, fg=FG, font=f(9), anchor="w", wraplength=540, justify="left").pack(fill="x", pady=(6, 0))
        self.btn(right, "Open PokeHub Data Folder", lambda: open_path(P.home())).pack(anchor="w")

    def refresh_settings(self):
        s = self.settings
        for key, (badge, pl) in self.set_rows.items():
            p = self.ryu_dir() if key == "ryujinx_data" else s.get(key, "")
            ok = os.path.isdir(p) if key == "ryujinx_data" else bool(p and os.path.isfile(p))
            badge.configure(text="Found" if ok else "Not installed" if key != "ryujinx_data" else "Not found", bg="#173d27" if ok else "#4a1c22", fg=OK if ok else ERR)
            pl.configure(text=p or "Not set")
        keys, fw = P.nintendo_files_status(self.ryu_dir())
        self.nf_lbl.configure(text=("\u2713" if keys else "\u2717") + "  prod.keys" + ("" if keys else "  - add in Ryujinx: File > Install Keys") + "\n" +
                              ("\u2713" if fw else "\u2717") + "  Firmware" + ("" if fw else "  - add in Ryujinx: Tools > Install Firmware"))
        self.gfx_lbl.configure(text=PR.describe(self.ryu_dir()))
        self.refresh_chips()

    def browse(self, key):
        if key == "ryujinx_data": p = filedialog.askdirectory(title="Pick your Ryujinx data folder", parent=self.root)
        else: p = filedialog.askopenfilename(title="Pick the emulator program", filetypes=[("Programs", "*.exe"), ("All files", "*")], parent=self.root)
        if p: self.settings[key] = p; self.save_settings(); self.refresh_settings(); self.refresh_library()

    def set_ds_pref(self): self.settings["ds_emulator"] = self.ds_pref.get(); self.save_settings(); self.on_select()

    def autodetect(self):
        self.say("Looking for emulators...", WARN)
        def done(found):
            self.save_settings(); self.refresh_settings(); self.refresh_library(); self.refresh_mods()
            self.say(f"Found: {', '.join(k.replace('_exe', '') for k in found)}" if found else "Nothing new found - use Download & Install or Browse.", OK if found else WARN)
        self.bg(lambda: P.autodetect(self.settings), done)

    def install_emu(self, kind):
        name = EM.EMULATORS[kind]["name"]
        if not messagebox.askyesno("Download emulator", f"Download the official free {name} from its open-source release page and set it up?\n\n{EM.NOTE}", parent=self.root): return
        self.emu_msg.configure(text=f"Downloading {name}...", fg=WARN)
        prog = lambda m: self.call(lambda: self.emu_msg.configure(text=m, fg=WARN))
        def done(exe):
            self.settings[kind + "_exe"] = exe; self.save_settings(); self.refresh_settings(); self.refresh_library()
            self.emu_msg.configure(text=f"\u2713 {name} is ready!", fg=OK); self.say(f"{name} installed: {exe}", OK)
        def fail(e):
            page = e.args[1] if isinstance(e, LookupError) and len(e.args) > 1 else EM.EMULATORS[kind]["page"]
            self.emu_msg.configure(text=f"Couldn't download automatically - opening the official page.", fg=ERR)
            if messagebox.askyesno("Download", f"{e.args[0] if e.args else e}\n\nOpen the official download page instead?", parent=self.root): webbrowser.open(page)
        self.bg(lambda: EM.install(kind, prog), done, fail)

    def apply_gfx(self):
        try: b = PR.apply_graphics(self.ryu_dir(), self.res_var.get(), self.vsync_var.get())
        except Exception as e: self.error(str(e)); return
        self.refresh_settings(); self.say(f"Graphics preset applied. Backup saved: {os.path.basename(b)}", OK)

    def undo_gfx(self):
        try: n = PR.restore_latest(self.ryu_dir()); self.refresh_settings(); self.say(f"Restored {n}.", OK)
        except Exception as e: self.error(str(e))

    def quit(self):
        try:
            if self.popup: self.popup.server = None; self.popup.quit()
        except Exception: pass
        if self.server:
            try: self.server.stop()
            except Exception: pass
        self.root.destroy()


def main():
    if sys.platform == "win32":
        try:
            import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception: pass
    app = PokeHubApp(); app.root.mainloop()
