import os, json, threading, queue, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import core, cli, theme
from .romfs import Rom

GENS = ['All (1-9)'] + ['Up to Gen %d' % g for g in range(1, 9)]
def gen_str(v): return GENS[0] if v >= 9 else 'Up to Gen %d' % v
def gen_val(s): return 9 if s.startswith('All') else int(s.split()[-1])

class App(tk.Tk):
    def __init__(self):
        theme.dpi_aware()
        super().__init__()
        self.title('NDS True Random Randomizer v' + core.VERSION)
        fam = theme.apply(self)
        theme.banner(self, fam, 'NDS True Random Randomizer', 'v%s  -  true-random 1/N wild encounters for Gen 4 / Gen 5 DS games' % core.VERSION)
        self.q = queue.Queue()
        self.v = {}            # option name -> tk variable
        pad = dict(padx=6, pady=2)
        f = ttk.Frame(self); f.pack(fill='both', expand=True, padx=8, pady=8)
        self.inp = tk.StringVar(); self.out = tk.StringVar(); self.seed = tk.StringVar()
        ttk.Label(f, text='Input ROM (.nds):').grid(row=0, column=0, sticky='w', **pad)
        ttk.Entry(f, textvariable=self.inp, width=62).grid(row=0, column=1, sticky='we', **pad)
        ttk.Button(f, text='Browse...', command=self.pick_in).grid(row=0, column=2, **pad)
        ttk.Label(f, text='Output ROM:').grid(row=1, column=0, sticky='w', **pad)
        ttk.Entry(f, textvariable=self.out, width=62).grid(row=1, column=1, sticky='we', **pad)
        ttk.Button(f, text='Browse...', command=self.pick_out).grid(row=1, column=2, **pad)
        self.det = tk.StringVar(value='Detected game: (pick a ROM)')
        self.det_lbl = ttk.Label(f, textvariable=self.det, foreground=theme.OK, wraplength=700)
        self.det_lbl.grid(row=2, column=0, columnspan=3, sticky='w', **pad)
        ttk.Label(f, text='Black 2 / White 2 (and hacks like Boundless): supported.   Black/White, HeartGold/SoulSilver, '
                  'Platinum, Diamond/Pearl: EXPERIMENTAL (not fully play-tested yet; keep a backup).',
                  foreground=theme.WARN, wraplength=700).grid(row=8, column=0, columnspan=3, sticky='w', **pad)
        sf = ttk.Frame(f); sf.grid(row=3, column=0, columnspan=3, sticky='we')
        ttk.Label(sf, text='Seed (blank = random):').pack(side='left', **pad)
        ttk.Entry(sf, textvariable=self.seed, width=14).pack(side='left', **pad)
        ttk.Button(sf, text='Save preset...', command=self.save_preset).pack(side='right', **pad)
        ttk.Button(sf, text='Load preset...', command=self.load_preset).pack(side='right', **pad)
        ttk.Button(sf, text='Defaults', command=lambda: self.apply(core.Options())).pack(side='right', **pad)
        ttk.Button(sf, text='Paste code', command=self.paste_code).pack(side='right', **pad)
        ttk.Button(sf, text='Copy settings code', command=self.copy_code).pack(side='right', **pad)

        nb = ttk.Notebook(f); nb.grid(row=4, column=0, columnspan=3, sticky='nsew', **pad)
        def tab(name):
            t = ttk.Frame(nb, style='Card.TFrame', padding=8); nb.add(t, text=name); t.r = 0; return t
        def chk(t, key, text, col=0):
            var = self.v[key] = tk.BooleanVar(); ttk.Checkbutton(t, text=text, variable=var).grid(row=t.r, column=col, columnspan=4 - col, sticky='w', **pad); t.r += 1
        def combo(t, key, text, values, col=0):
            var = self.v[key] = tk.StringVar(); ttk.Label(t, text=text, style='Card.TLabel').grid(row=t.r, column=col, sticky='w', **pad)
            ttk.Combobox(t, textvariable=var, values=values, state='readonly', width=14).grid(row=t.r, column=col + 1, sticky='w', **pad); t.r += 1
        def spin(t, key, text, lo, hi, col=0, suffix=''):
            var = self.v[key] = tk.IntVar(); ttk.Label(t, text=text, style='Card.TLabel').grid(row=t.r, column=col, sticky='w', **pad)
            ttk.Spinbox(t, from_=lo, to=hi, textvariable=var, width=6).grid(row=t.r, column=col + 1, sticky='w', **pad)
            if suffix: ttk.Label(t, text=suffix, style='Card.TLabel').grid(row=t.r, column=col + 2, sticky='w')
            t.r += 1
        def radio(t, key, choices):
            var = self.v.setdefault(key, tk.StringVar())
            for val, text in choices:
                ttk.Radiobutton(t, text=text, value=val, variable=var).grid(row=t.r, column=0, columnspan=4, sticky='w', **pad); t.r += 1
        def note(t, text):
            ttk.Label(t, text=text, style='Card.TLabel', foreground=theme.MUTED, wraplength=660).grid(row=t.r, column=0, columnspan=4, sticky='w', **pad); t.r += 1

        w = tab('Wild')
        note(w, 'True random is always on: every wild encounter rolls a uniform 1/N pick over all valid species at the '
                'moment of the encounter (no shuffle deck), with the levels from the original tables. '
                'The filters below are optional and only remove species from the pool.')
        chk(w, 'wild_exclude_legendaries', 'Exclude legendaries / mythicals / Ultra Beasts (re-rolls them, still uniform over the rest)')
        combo(w, 'wild_max_gen', 'Species allowed:', GENS)
        note(w, 'DexNav, Hidden Grottos, gifts and static encounters are not changed.')

        t = tab('Trainers')
        chk(t, 'trainers', 'Randomize trainer teams (fixed in the ROM)')
        radio(t, 'trainer_mode', [('random', 'Fully random'), ('similar', 'Similar strength (base stat total within the % below)'),
                                  ('type', 'Same type (shares a type with the original Pokemon)')])
        spin(t, 'trainer_bst_pct', '   Similar strength range +/-', 1, 100, suffix='%')
        chk(t, 'trainer_strip_moves', 'Strip custom movesets (Pokemon use their level-up moves)')
        chk(t, 'trainer_legendaries', 'Allow legendaries / mythicals')
        combo(t, 'trainer_max_gen', 'Species allowed:', GENS)
        chk(t, 'rival_consistent', 'Rival keeps a consistent team and uses the starter that beats yours')
        chk(t, 'trainer_remove_items', 'Remove trainer held items')
        spin(t, 'trainer_level_boost', 'Trainer level change', -50, 100, suffix='%  (0 = original, negative = easier)')
        chk(t, 'trainer_any_species', 'Random trainer classes: any trainer can use any species, legendaries included')

        df = tab('Difficulty')
        combo(df, 'difficulty', 'Difficulty preset:', ['easy', 'normal', 'hard', 'brutal'])
        note(df, 'Easy: trainers -10% levels, IVs 0, no trainer items.  Normal: unchanged.  '
                 'Hard: +10% levels; gym leaders, Elite Four and Champion get 6 Pokemon, perfect IVs, held items and smarter AI.  '
                 'Brutal: +20% levels, perfect IVs for everyone, smarter AI for everyone, bosses also get 2 Full Restores '
                 'and good natures (Gen 4).  Adds to the level % on the Trainers tab.')
        chk(df, 'boss_rush', 'Boss rush: gym leaders / Elite Four / Champion at Brutal, all other trainers at Easy')
        chk(df, 'gym_type_lock', 'Gym type lock: random gym leader / Elite Four teams keep their specialty type')
        chk(df, 'rival_scaling', 'Rival scaling: the rival gets one more Pokemon each battle, up to 6')
        chk(df, 'force_set_mode', 'Nuzlocke: battle style is always Set (Gen 4; checked on Platinum)')
        chk(df, 'trainer_boss_natures', 'Good natures for boss Pokemon (Gen 4 only; IVs 30-31)')
        note(df, 'Not available yet: dupes clause, badge level caps, no-healing-items rule.')

        s = tab('Starters')
        chk(s, 'starters', 'Change the 3 starters')
        radio(s, 'starter_mode', [('random', 'Random (3 different species)')])
        chk(s, 'starter_legendaries', 'Allow legendaries', col=1)
        chk(s, 'starter_basic_only', 'Only unevolved (basic) Pokemon', col=1)
        combo(s, 'starter_max_gen', 'Species allowed:', GENS, col=1)
        spin(s, 'starter_bst_min', 'Base stat total from', 0, 999, col=1)
        spin(s, 'starter_bst_max', 'Base stat total up to', 0, 999, col=1)
        radio(s, 'starter_mode', [('custom', 'Pick them (name or dex number):')])
        self.st_names = [tk.StringVar() for _ in range(3)]
        for k, lbl in enumerate(('Left ball (Snivy slot)', 'Middle ball (Tepig slot)', 'Right ball (Oshawott slot)')):
            ttk.Label(s, text=lbl, style='Card.TLabel').grid(row=s.r, column=1, sticky='w', **pad)
            ttk.Entry(s, textvariable=self.st_names[k], width=18).grid(row=s.r, column=2, sticky='w', **pad); s.r += 1
        s.r += 1
        chk(s, 'starter_draft', 'Starter draft: 6 choices - hold L while the briefcase opens (Platinum, Diamond, Pearl) [new]')
        chk(s, 'starter_perfect_ivs', 'Perfect starter IVs: all 31 (all games except HeartGold/SoulSilver; other script gifts too) [new]')
        self.reveal = tk.BooleanVar(value=False)
        ttk.Checkbutton(s, text='Show the starters in the result (leave off for a surprise)', variable=self.reveal).grid(row=s.r, column=0, columnspan=4, sticky='w', **pad)

        p = tab('Pokemon')
        chk(p, 'trade_evos', 'Trade evolutions without trading (trade -> Lv 37; trade holding item -> level up holding it in daytime)')
        chk(p, 'full_tm_compat', 'Every Pokemon can learn every TM and HM')
        chk(p, 'random_abilities', 'Randomize abilities (from the 164 original Black 2/White 2 abilities, Wonder Guard banned)')

        sh = tab('Shops')
        chk(sh, 'shops', 'Randomize shop items (each shop keeps its number of items)')
        chk(sh, 'shop_keep_essentials', 'Keep marts that sell Poke Balls / Potions unchanged (recommended)')
        chk(sh, 'shop_keep_tm_shops', 'Keep TM shops unchanged')
        chk(sh, 'shop_allow_tms', 'Allow TMs in randomized shops')
        chk(sh, 'shop_allow_master_ball', 'Allow Master Ball in randomized shops')
        note(sh, 'Key items, unused items, mail and Pokemon-specific junk are never put in shops. '
                 'Shops that sell ROM-hack-only items (e.g. Boundless Mega Stones) are left alone.')

        mv = tab('Moves')
        chk(mv, 'moves_levelup', 'Randomize level-up movesets (first move is always a damaging move)')
        chk(mv, 'moves_tms', 'Randomize the moves TMs teach (HMs unchanged)')
        chk(mv, 'moves_4_start', 'Guaranteed 4 moves at the start (every Pokemon knows 4 moves from Lv 1)')
        chk(mv, 'moves_starter_good', 'Guaranteed good damaging move on the starters (learned by Lv 5)')
        spin(mv, 'moves_starter_power', '   Minimum power of that move', 20, 120)
        spin(mv, 'moves_stab_pct', 'Prefer same-type moves', 0, 100, suffix='%  chance per move (0 = no preference)')
        chk(mv, 'moves_ban_gamebreaking', 'Ban Sonic Boom and Dragon Rage (Struggle and unused/glitch moves are always banned)')
        note(mv, 'Only moves that the game itself teaches by level-up are used, so ROM-hack-only Z-/Max moves stay out. '
                 'Move tutors are not changed.')

        pk2 = tab('Stats/Types')
        combo(pk2, 'random_stats', 'Base stats:', ['off', 'shuffle', 'random'])
        spin(pk2, 'random_stats_pct', '   Random range +/-', 1, 100, suffix='%  (totals stay the same)')
        chk(pk2, 'random_stats_keep_hp', 'Shuffle: keep HP where it is')
        chk(pk2, 'random_types', 'Random types (single-type Pokemon stay single-type)')
        chk(pk2, 'random_evolutions', 'Random evolutions (same method and level; new species of similar strength, no legendaries)')
        chk(pk2, 'random_tm_compat', 'Random TM compatibility (same number of TMs per Pokemon; HMs unchanged)')
        chk(pk2, 'wild_held_items', 'Random held items on wild Pokemon (berries and ordinary held items)')
        note(pk2, 'Applied after trainers are built, so "same type" trainer teams use the original types. [untested in game]')
        it = tab('Items')
        chk(it, 'static_pokemon', 'Static encounters: fixed wild battles get a new species (legendary -> legendary) [untested]')
        chk(it, 'static_story', '   ...also the story legendaries (Reshiram/Zekrom/Kyurem, Dialga/Palkia/Giratina)')
        chk(it, 'field_items', 'Item finder randomizer: shuffle the items in item balls on the ground')
        note(it, 'TMs, HMs, key items and the Master Ball stay where they are; Poke Balls, medicine, held items, '
                 'evolution stones, berries and valuables are shuffled between item balls (same counts). '
                 'Black 2/White 2, Black/White, Platinum, Diamond/Pearl (not HeartGold/SoulSilver yet). Gift Pokemon: not changed yet.')
        m = tab('QoL')
        chk(m, 'fastest_text', 'Fastest text (text appears instantly)')
        chk(m, 'always_run', 'Run without needing the Running Shoes')
        spin(m, 'exp_multiplier', 'EXP multiplier', 1, 10, suffix='x  (1 = normal)')
        spin(m, 'catch_multiplier', 'Catch rate multiplier', 1, 10, suffix='x  (1 = normal, max rate 255)')
        spin(m, 'shiny_multiplier', 'Shiny chance multiplier', 1, 32, suffix='x  (1 = normal 1/8192; 32 = about 1/257)')
        spin(m, 'start_money', 'Starting money (new game)', 0, 999999, suffix='(0 = unchanged; Gen 4 only) [untested]')
        chk(m, 'battle_anims_off', 'New saves start with battle animations OFF (Gen 4; can be turned on in Options; checked on Platinum)')
        chk(m, 'fast_eggs', 'Eggs hatch very fast (1 egg cycle)')
        chk(m, 'mart_candy_stones', 'Rare Candy and evolution stones in Poke Marts (Black 2/White 2) [untested]')
        chk(m, 'spoiler_log', 'Write a spoiler log (.log.txt) next to the output ROM (starters only if shown)')
        note(m, 'Tip: drag a ROM onto NDSRandomizer.exe to open it with that ROM already picked.')
        note(m, 'Not available yet: starting items, party-wide EXP Share, perfect starter IVs, badge level caps.')

        bf = ttk.Frame(f); bf.grid(row=5, column=0, columnspan=3, sticky='we', pady=6)
        self.btn = ttk.Button(bf, text='Randomize!', style='Accent.TButton', command=self.go); self.btn.pack(side='left', padx=6)
        self.prog = ttk.Progressbar(bf, mode='determinate', value=0, style='Red.Horizontal.TProgressbar', length=220); self.prog.pack(side='left', padx=10)
        self.status = ttk.Label(bf, text='Ready.', foreground=theme.MUTED); self.status.pack(side='left', padx=6)
        self.logw = tk.Text(f, height=9, width=90, state='disabled', relief='flat', background=theme.WHITE, foreground=theme.DARK,
                            highlightthickness=1, highlightbackground='#cfd0d4', font=('Consolas' if os.name == 'nt' else 'DejaVu Sans Mono', 9))
        self.logw.grid(row=6, column=0, columnspan=3, sticky='nsew', **pad)
        f.columnconfigure(1, weight=1); f.rowconfigure(6, weight=1)
        self.apply(core.Options())
        self.after(100, self.poll)

    # ---- settings <-> widgets ----
    def apply(self, o):
        d = core.asdict(o)
        for k, var in self.v.items():
            val = d[k]
            var.set(gen_str(val) if k.endswith('max_gen') else val)
        cust = d.get('starter_custom') or []
        for k in range(3): self.st_names[k].set(cust[k] if k < len(cust) else '')
        self.seed.set('' if d.get('seed') is None else str(d['seed']))
    def collect(self):
        d = {}
        for k, var in self.v.items():
            val = var.get()
            d[k] = gen_val(val) if k.endswith('max_gen') else val
        d['starter_custom'] = [v.get().strip() for v in self.st_names] if d['starter_mode'] == 'custom' else []
        sd = self.seed.get().strip(); d['seed'] = int(sd, 0) if sd else None
        return core.Options.from_dict(d)
    def copy_code(self):
        try: o = self.collect()
        except ValueError as ex: messagebox.showerror('Error', str(ex)); return
        c = core.settings_code(o); self.clipboard_clear(); self.clipboard_append(c)
        self.log('Settings code (copied to the clipboard): ' + c)
    def paste_code(self):
        try: c = self.clipboard_get()
        except tk.TclError: c = ''
        try: self.apply(core.options_from_code(c)); self.log('Settings loaded from code.')
        except Exception as ex: messagebox.showerror('Settings code', str(ex))
    def save_preset(self):
        try: o = self.collect()
        except ValueError as ex: messagebox.showerror('Error', str(ex)); return
        p = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('Preset', '*.json')])
        if p:
            with open(p, 'w', encoding='utf-8') as fh: json.dump(core.asdict(o), fh, indent=1)
    def load_preset(self):
        p = filedialog.askopenfilename(filetypes=[('Preset', '*.json'), ('All files', '*.*')])
        if not p: return
        try:
            with open(p, encoding='utf-8') as fh: d = json.load(fh)
            base = core.asdict(core.Options()); base.update(d); self.apply(core.Options.from_dict(base))
        except Exception as ex: messagebox.showerror('Error', 'Could not load preset: %s' % ex)

    def log(self, s): self.q.put(('log', s))
    def poll(self):
        try:
            while True:
                kind, v = self.q.get_nowait()
                if kind == 'log':
                    self.logw.configure(state='normal'); self.logw.insert('end', v + '\n'); self.logw.see('end'); self.logw.configure(state='disabled')
                elif kind == 'done':
                    self.btn.configure(state='normal'); self.prog.stop(); self.prog.configure(mode='determinate', value=100 if v[0] else 0)
                    self.status.configure(text='Done - ROM saved.' if v[0] else 'Failed - see the log.', foreground=theme.OK if v[0] else theme.ERR)
                    (messagebox.showinfo if v[0] else messagebox.showerror)('Done' if v[0] else 'Error', v[1])
        except queue.Empty: pass
        self.after(100, self.poll)

    def pick_in(self, p=None):
        p = p or filedialog.askopenfilename(filetypes=[('Nintendo DS ROM', '*.nds'), ('All files', '*.*')])
        if not p: return
        self.inp.set(p)
        if not self.out.get(): self.out.set(os.path.splitext(p)[0] + '_random.nds')
        try:
            with open(p, 'rb') as fh: r = Rom(fh.read())
            d, h, msg = core.detect(r)
            exp = h is not None and getattr(h, 'untested', False)
            self.det.set('Detected game: %s -- %s%s' % (d, 'EXPERIMENTAL: ' if exp else '', msg if h else 'NOT SUPPORTED: ' + msg))
            self.det_lbl.configure(foreground=theme.WARN if exp else (theme.OK if h else theme.ERR))
        except Exception as ex:
            self.det.set('Could not read ROM: %s' % ex); self.det_lbl.configure(foreground=theme.ERR)
    def pick_out(self):
        p = filedialog.asksaveasfilename(defaultextension='.nds', filetypes=[('Nintendo DS ROM', '*.nds')])
        if p: self.out.set(p)

    def go(self):
        inp, out = self.inp.get().strip(), self.out.get().strip()
        if not inp or not out: messagebox.showerror('Error', 'Pick an input ROM and an output path.'); return
        if os.path.abspath(inp) == os.path.abspath(out): messagebox.showerror('Error', 'Output must be a different file.'); return
        try: o = self.collect()
        except (ValueError, tk.TclError) as ex: messagebox.showerror('Error', str(ex)); return
        self.btn.configure(state='disabled'); reveal = self.reveal.get()
        self.prog.configure(mode='indeterminate'); self.prog.start(12); self.status.configure(text='Randomizing...', foreground=theme.WARN)
        def work():
            try:
                self.log('---- Randomizing %s' % inp)
                cli.run(o, inp, out, reveal, self.log)
                self.q.put(('done', (True, 'Saved:\n%s' % out)))
            except Exception as ex:
                self.log(traceback.format_exc()); self.q.put(('done', (False, str(ex))))
        threading.Thread(target=work, daemon=True).start()

def main(rom=None):
    app = App()
    if rom: app.after(200, lambda: app.pick_in(rom))
    app.mainloop()
