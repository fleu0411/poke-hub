"""Dark tabbed Tkinter UI (same layout and theme as fleu0411/nds-randomizer)."""
import json, random, threading, queue, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import VERSION, theme
from .constants import MOD_NAME
from .detect import detect
from .options import Options, PRESETS, preset
from . import difficulty as D
from .randomizer import Randomizer, ryujinx_mods_dir

SHINY = ["vanilla", "1/1024", "1/512", "1/256", "1/100"]
BADGES = [("masterdatas", "Dpr/masterdatas", True), ("personal_masterdatas", "Pml/personal_masterdatas", True),
          ("ev_script", "Dpr/ev_script", True), ("main", "exefs/main", False),
          ("encount", "FieldEncountTable (optional)", False), ("ugdata", "ugdata (optional)", False)]

class App(tk.Tk):
    def __init__(self):
        theme.dpi_aware()
        super().__init__()
        self.title("BDSP Randomizer v" + VERSION)
        fam = theme.apply(self)
        theme.banner(self, fam, "BDSP Randomizer", f"v{VERSION}  -  Pokemon Brilliant Diamond 1.0.0 (Switch) - Ryujinx / Atmosphere mod")
        self.q, self.v, self.files = queue.Queue(), {}, {}
        pad = dict(padx=6, pady=2)
        f = ttk.Frame(self); f.pack(fill="both", expand=True, padx=8, pady=8)
        self.src = tk.StringVar(); self.seed = tk.StringVar(); self.out = tk.StringVar()
        self.dest = tk.StringVar(value="ryujinx"); self.ryu = tk.StringVar()
        ttk.Button(f, text="Select RomFS / ExeFS Folder...", command=self.pick_src).grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.src, width=64).grid(row=0, column=1, columnspan=2, sticky="we", **pad)
        bf = ttk.Frame(f); bf.grid(row=1, column=0, columnspan=3, sticky="w")
        self.badges = {}
        for key, label, _ in BADGES:
            lb = ttk.Label(bf, text="o " + label); lb.pack(side="left", padx=6); self.badges[key] = lb
        self.refresh_badges()
        sf = ttk.Frame(f); sf.grid(row=2, column=0, columnspan=3, sticky="we")
        ttk.Label(sf, text="Seed:").pack(side="left", **pad)
        ttk.Entry(sf, textvariable=self.seed, width=12).pack(side="left", **pad)
        ttk.Button(sf, text="New", command=lambda: self.seed.set(str(random.randrange(1, 10**9)))).pack(side="left")
        ttk.Label(sf, text="Preset:").pack(side="left", **pad)
        self.pre = tk.StringVar(value="Standard")
        cb = ttk.Combobox(sf, textvariable=self.pre, values=list(PRESETS), state="readonly", width=10); cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.apply(preset(self.pre.get(), self.seed_val())))
        ttk.Button(sf, text="Defaults", command=lambda: self.apply(Options(seed=self.seed_val()))).pack(side="right", **pad)
        ttk.Button(sf, text="Paste code", command=self.paste_code).pack(side="right", **pad)
        ttk.Button(sf, text="Copy settings code", command=self.copy_code).pack(side="right", **pad)
        ttk.Button(sf, text="Load preset...", command=self.load_preset).pack(side="right", **pad)
        ttk.Button(sf, text="Save preset...", command=self.save_preset).pack(side="right", **pad)
        nb = ttk.Notebook(f); nb.grid(row=3, column=0, columnspan=3, sticky="nsew", **pad)
        def tab(name):
            t = ttk.Frame(nb, style="Card.TFrame", padding=8); nb.add(t, text=name); t.r = 0; return t
        def chk(t, key, text):
            var = self.v[key] = tk.BooleanVar(); ttk.Checkbutton(t, text=text, variable=var).grid(row=t.r, column=0, columnspan=4, sticky="w", **pad); t.r += 1
        def combo(t, key, text, values):
            var = self.v[key] = tk.StringVar(); ttk.Label(t, text=text, style="Card.TLabel").grid(row=t.r, column=0, sticky="w", **pad)
            ttk.Combobox(t, textvariable=var, values=values, state="readonly", width=14).grid(row=t.r, column=1, sticky="w", **pad); t.r += 1
        def spin(t, key, text, lo, hi, suffix=""):
            var = self.v[key] = tk.IntVar(); ttk.Label(t, text=text, style="Card.TLabel").grid(row=t.r, column=0, sticky="w", **pad)
            ttk.Spinbox(t, from_=lo, to=hi, textvariable=var, width=7).grid(row=t.r, column=1, sticky="w", **pad)
            if suffix: ttk.Label(t, text=suffix, style="Card.TLabel").grid(row=t.r, column=2, sticky="w")
            t.r += 1
        def entry(t, key, text):
            var = self.v[key] = tk.StringVar(); ttk.Label(t, text=text, style="Card.TLabel").grid(row=t.r, column=0, sticky="w", **pad)
            ttk.Entry(t, textvariable=var, width=20).grid(row=t.r, column=1, sticky="w", **pad); t.r += 1
        def note(t, text):
            ttk.Label(t, text=text, style="Card.TLabel", foreground=theme.MUTED, wraplength=640).grid(row=t.r, column=0, columnspan=4, sticky="w", **pad); t.r += 1
        w = tab("Wild")
        var = self.v["wild_true_random"] = tk.BooleanVar()
        tk.Checkbutton(w, text="Universal True-Random Wilds", variable=var, font=(fam, 12, "bold"), bg=theme.LIGHT,
                       activebackground=theme.LIGHT, fg=theme.RED_DK, selectcolor=theme.WHITE).grid(row=w.r, column=0, columnspan=4, sticky="w", **pad); w.r += 1
        note(w, "Every grass / cave / water / fishing / Sweet Scent / Poke Radar battle rolls a fresh species at the moment of the encounter (ExeFS code patch; needs exefs/main).")
        chk(w, "wild_exclude_legendaries", "Exclude legendaries / mythicals")
        combo(w, "wild_max_gen", "Generations:", ["1", "2", "3", "4"])
        chk(w, "wild_tables", "Also randomize FieldEncountTable / Grand Underground (ugdata) if those bundles are in the folder")
        s = tab("Starters/Statics")
        chk(s, "starters", "Randomize starters (Turtwig / Chimchar / Piplup)")
        combo(s, "starter_mode", "Mode:", ["random", "custom"])
        entry(s, "starter_custom", "Custom (3 dex #, e.g. 25,133,4):")
        chk(s, "starter_basic_only", "Basic (unevolved) Pokemon only")
        chk(s, "starter_legendaries", "Allow legendaries")
        chk(s, "rival_follows_starter", "Rival / partner teams follow the new starters")
        chk(s, "statics", "Randomize static encounters (legendary -> legendary, others similar strength) [untested in game]")
        chk(s, "statics_story_legendaries", "...including story legendaries (Dialga/Palkia/Giratina, lake trio)")
        chk(s, "gift_eggs", "Randomize gift eggs (Happiny / Riolu) [untested in game]")
        t = tab("Trainers")
        chk(t, "trainers", "Randomize trainer Pokemon")
        combo(t, "trainer_mode", "Mode:", ["similar", "random"])
        chk(t, "trainer_legendaries", "Allow legendaries")
        combo(t, "trainer_max_gen", "Generations:", ["1", "2", "3", "4"])
        spin(t, "trainer_full_evo_level", "Fully evolved at level (0 = off):", 0, 100)
        chk(t, "tower_trainers", "Randomize Battle Tower Pokemon")
        note(t, "Levels, IVs, extra Pokemon, AI and the other difficulty settings are on the Difficulty tab.")
        df = tab("Difficulty")
        self.build_difficulty(df, chk, combo, spin, note)
        p = tab("Pokemon/Stats/Types")
        chk(p, "random_abilities", "Random abilities")
        chk(p, "ability_ban_bad", "Ban Wonder Guard / Truant / Slow Start / Defeatist")
        chk(p, "random_types", "Random types (single stays single)")
        combo(p, "stats_mode", "Base stats:", ["off", "shuffle", "randomize"])
        spin(p, "stats_pct", "Randomize range +/-:", 0, 100, "%  (totals kept)")
        spin(p, "catch_mult", "Catch rate multiplier:", 1, 10, "x")
        spin(p, "catch_min", "Minimum catch rate (Route 201 mercy):", 0, 255)
        spin(p, "exp_mult", "EXP multiplier (give_exp):", 1, 10, "x")
        chk(p, "trade_evos", "Trade evolutions without trading (level 36 / use the item)")
        chk(p, "random_evos", "Random evolutions (similar strength)")
        m = tab("Moves/TMs")
        chk(m, "moves_levelup", "Random level-up moves")
        spin(m, "moves_stab_pct", "Same-type bias:", 0, 100, "%")
        chk(m, "moves_4_start", "4 moves at level 1")
        combo(m, "tm_compat", "TM compatibility:", ["off", "random", "full"])
        sh = tab("Shops/Items")
        chk(sh, "shops", "Random Poke Mart / fixed shop items")
        chk(sh, "shop_keep_essentials", "Keep Poke Balls and healing items")
        chk(sh, "zero_grind_mart", "Cheap Rare Candies & Ultra Balls in every mart (zero-grind)")
        chk(sh, "pickup", "Random Pickup items")
        chk(sh, "floor_items", "Random floor items (Poke Ball items on the ground + Dowsing Machine hidden items)")
        combo(sh, "floor_item_mode", "   Floor item mode:", ["shuffle", "random"])
        note(sh, "shuffle = the same items in new places; random = new items. Key items, HMs and the Odd Keystone always stay where they are. "
                 "Uses Dpr/ev_script, which this tool already needs - there is no extra file to add.")
        q = tab("QoL")
        chk(q, "fps60", "60 FPS unlock")
        combo(q, "shiny", "Shiny odds:", SHINY)
        chk(q, "no_affection", "Disable affection battle effects (endure, dodge, crits, status cure, EXP bonus)")
        combo(q, "game_speed", "Game Speed (music stays normal):", ["1x", "1.5x", "2x", "3x"])
        chk(q, "spoiler_log", "Write spoiler_log.txt")
        o = ttk.Frame(f); o.grid(row=4, column=0, columnspan=3, sticky="we")
        ttk.Radiobutton(o, text="Install into Ryujinx mods (Brilliant Diamond)", value="ryujinx", variable=self.dest).grid(row=0, column=0, sticky="w", **pad)
        ttk.Label(o, text="Custom Ryujinx folder (blank = default):").grid(row=0, column=1, sticky="e")
        ttk.Entry(o, textvariable=self.ryu, width=30).grid(row=0, column=2, **pad)
        ttk.Radiobutton(o, text="Output folder:", value="folder", variable=self.dest).grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(o, textvariable=self.out, width=48).grid(row=1, column=1, columnspan=2, sticky="we", **pad)
        ttk.Button(o, text="Browse...", command=lambda: self.out.set(filedialog.askdirectory() or self.out.get())).grid(row=1, column=3)
        self.btn = ttk.Button(f, text="Randomize!", style="Accent.TButton", command=self.go); self.btn.grid(row=5, column=0, columnspan=3, pady=6)
        self.status = tk.StringVar(value="Pick your RomFS / ExeFS folder to start.")
        ttk.Label(f, textvariable=self.status, wraplength=700).grid(row=6, column=0, columnspan=3, sticky="w", **pad)
        self.apply(Options(seed=random.randrange(1, 10**9)))
        self.enable_dnd()
        self.after(100, self.poll)

    def build_difficulty(self, t, chk, combo, spin, note):
        """Difficulty tab: a mode picker that fills the options below it (any of them can still be changed -> 'custom')."""
        var = self.v["difficulty"] = tk.StringVar(value="normal")
        ttk.Label(t, text="Difficulty mode:", style="Card.TLabel").grid(row=t.r, column=0, sticky="w", padx=6, pady=2)
        cb = ttk.Combobox(t, textvariable=var, values=list(D.MODES) + ["custom"], state="readonly", width=14)
        cb.grid(row=t.r, column=1, sticky="w", padx=6, pady=2); t.r += 1
        cb.bind("<<ComboboxSelected>>", lambda e: self.pick_mode())
        self.mode_desc = tk.StringVar()
        ttk.Label(t, textvariable=self.mode_desc, style="Card.TLabel", foreground=theme.MUTED, wraplength=660).grid(
            row=t.r, column=0, columnspan=4, sticky="w", padx=6, pady=2); t.r += 1
        chk(t, "boss_rush", "Boss rush: Gym Leaders / Rival / Galactic bosses / Elite Four / Champion at Brutal, everyone else at Easy (ignores the settings below)")
        chk(t, "rival_scaling", "Rival scaling: your rival brings 3, 4, 5, then 6 Pokemon in his successive battles")
        chk(t, "boss_natures", "Good natures for boss Pokemon (Jolly / Adamant / Timid / Modest ...)")
        note(t, "Fine tune (optional) - these are what the mode fills in:")
        spin(t, "trainer_level_pct", "Trainer levels:", -50, 100, "%")
        spin(t, "boss_level_pct", "Extra for Gym Leaders / Elite Four / Champion / Galactic bosses:", 0, 100, "%")
        spin(t, "trainer_iv", "Trainer IVs (-1 = vanilla, 0-31):", -1, 31)
        spin(t, "boss_iv", "Boss + rival IVs (-1 = same as trainers):", -1, 31)
        spin(t, "trainer_ev", "Trainer EVs per stat (-1 = vanilla, 0-85):", -1, 85)
        spin(t, "boss_ev", "Boss + rival EVs per stat (-1 = same as trainers):", -1, 85)
        spin(t, "trainer_team_add", "Extra Pokemon for normal trainers (max team 6):", 0, 5)
        spin(t, "boss_team_add", "Extra Pokemon for bosses + rival (max team 6):", 0, 5)
        combo(t, "boss_held", "Boss held items (fills empty slots):", ["keep", "good", "best"])
        combo(t, "trainer_battle_items", "Trainer battle items (potions...):", ["keep", "none"])
        spin(t, "boss_heal_items", "Extra Full Restores for bosses:", 0, 4)
        combo(t, "trainer_ai", "Smarter battle AI for:", ["keep", "bosses", "all"])
        chk(t, "trainer_remove_items", "Remove ALL trainer held items")
        for k in D.KNOBS + ("boss_rush",):
            self.v[k].trace_add("write", lambda *a: self.after_idle(self.sync_mode))
        self.mode_lock = False
        self.update_mode_text()

    def knob_values(self):
        out = {}
        for k in D.KNOBS:
            try: out[k] = self.v[k].get()
            except tk.TclError: return None          # half-typed spinbox
        return out

    def update_mode_text(self):
        if self.v["boss_rush"].get():
            self.mode_desc.set("Boss rush is on: bosses use Brutal and every other trainer uses Easy. The settings below are ignored while it is on.")
        else:
            self.mode_desc.set(D.DESCRIPTIONS.get(self.v["difficulty"].get(), D.DESCRIPTIONS["custom"]))

    def pick_mode(self):
        mode = self.v["difficulty"].get()
        if mode in D.MODE_VALUES:
            self.mode_lock = True
            try:
                for k, val in D.MODE_VALUES[mode].items(): self.v[k].set(val)
            finally:
                self.mode_lock = False
        self.update_mode_text()

    def sync_mode(self):
        """A single option was changed by hand: the mode label becomes 'custom' unless the values still match a mode."""
        if self.mode_lock: return
        vals = self.knob_values()
        if vals is not None:
            self.v["difficulty"].set(D.matching_mode(vals, self.v["boss_rush"].get()))
        self.update_mode_text()

    def enable_dnd(self):
        try:
            import tkinterdnd2
            tkinterdnd2.TkinterDnD._require(self)
            self.drop_target_register(tkinterdnd2.DND_FILES)
            self.dnd_bind("<<Drop>>", lambda e: self.set_src(self.tk.splitlist(e.data)[0]))
        except Exception:
            pass   # folder picker only

    def seed_val(self):
        try: return int(self.seed.get())
        except ValueError: return random.randrange(1, 10**9)

    def pick_src(self):
        d = filedialog.askdirectory(title="Select the folder with your extracted RomFS and/or ExeFS")
        if d: self.set_src(d)

    def set_src(self, d):
        self.src.set(d); self.status.set("Scanning folder...")
        self.update_idletasks()
        self.files = detect(d); self.refresh_badges()
        miss = [k for k in ("masterdatas", "personal_masterdatas", "ev_script") if k not in self.files]
        self.status.set("Ready." if not miss else "Missing: " + ", ".join(miss) + " (pick the folder with your extracted RomFS; floor items, difficulty and the rest all read these files)")

    def refresh_badges(self):
        for key, label, req in BADGES:
            ok = key in self.files
            self.badges[key].configure(text=("[OK] " if ok else "[--] ") + label,
                                       foreground=theme.OK if ok else (theme.ERR if req else theme.MUTED))

    def collect(self):
        d = {}
        for k, var in self.v.items():
            val = var.get(); d[k] = int(val) if k in ("wild_max_gen", "trainer_max_gen") else val
        d["seed"] = self.seed_val()
        return Options.from_dict(d)

    def apply(self, o):
        self.mode_lock = True
        try:
            for k, val in o.to_dict().items():
                if k == "seed": self.seed.set(str(val)); continue
                if k in self.v: self.v[k].set(str(val) if k in ("wild_max_gen", "trainer_max_gen") else val)
        finally:
            self.mode_lock = False
        self.update_mode_text()

    def copy_code(self):
        self.clipboard_clear(); self.clipboard_append(self.collect().code()); self.status.set("Settings code copied.")

    def paste_code(self):
        try: self.apply(Options.from_code(self.clipboard_get())); self.status.set("Settings code loaded.")
        except Exception as e: messagebox.showerror("Settings code", str(e))

    def save_preset(self):
        p = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Preset", "*.json")])
        if p:
            with open(p, "w") as f: json.dump(self.collect().to_dict(), f, indent=1)

    def load_preset(self):
        p = filedialog.askopenfilename(filetypes=[("Preset", "*.json")])
        if p:
            with open(p) as f: self.apply(Options.from_dict(json.load(f)))

    def go(self):
        if not self.files:
            return messagebox.showerror("BDSP Randomizer", "Select your RomFS / ExeFS folder first.")
        o = self.collect()
        out = ryujinx_mods_dir(self.ryu.get() or None) if self.dest.get() == "ryujinx" else self.out.get()
        if not out:
            return messagebox.showerror("BDSP Randomizer", "Choose an output folder.")
        self.btn.state(["disabled"])
        def work():
            try:
                mod, written = Randomizer(self.files, o, lambda s: self.q.put(("status", s))).run(out)
                self.q.put(("done", mod))
            except Exception as e:
                traceback.print_exc(); self.q.put(("error", str(e)))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, msg = self.q.get_nowait()
                if kind == "status": self.status.set(msg)
                else:
                    self.btn.state(["!disabled"])
                    if kind == "done":
                        self.status.set("Done: " + msg)
                        messagebox.showinfo("BDSP Randomizer", f"Mod written to:\n{msg}\n\nEnable '{MOD_NAME}' in Ryujinx (right-click the game > Manage Mods) and start a NEW save file.")
                    else:
                        self.status.set("Error: " + msg); messagebox.showerror("BDSP Randomizer", msg)
        except queue.Empty:
            pass
        self.after(100, self.poll)

def main():
    App().mainloop()
