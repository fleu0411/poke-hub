"""Shared look & widgets for PokeHub (modern dark launcher style)."""
import sys, tkinter as tk
from tkinter import ttk

BG, SIDEBAR, CARD, CARD2, LINE, HOVER = "#0f1219", "#0b0e14", "#171c28", "#1d2333", "#262e42", "#1f2638"
FG, MUTED, DIM = "#f3f6fc", "#8e9bb5", "#5d6883"
SWITCH, DS, GBA, PLAY, PLAY_DK = "#e63946", "#14b8a6", "#8b5cf6", "#22c55e", "#16a34a"
ACCENT, ACCENT_DK, WARN, ERR, OK, GOLD = "#3b82f6", "#2563eb", "#fbbf24", "#f87171", "#4ade80", "#facc15"
PLAT = {"switch": ("SWITCH", SWITCH, "Nintendo Switch"), "ds": ("DS", DS, "Nintendo DS"), "gba": ("GBA", GBA, "Game Boy Advance")}
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"


def f(size=11, bold=False): return (FONT, size, "bold" if bold else "normal")


def darker(c, k=0.8):
    return "#%02x%02x%02x" % tuple(int(int(c[i:i + 2], 16) * k) for i in (1, 3, 5))


def style(root):
    st = ttk.Style(root); st.theme_use("clam")
    st.configure(".", background=BG, foreground=FG, font=f(11))
    st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, rowheight=32, font=f(11), borderwidth=0)
    st.configure("Treeview.Heading", background=CARD2, foreground=MUTED, font=f(10, True), relief="flat", padding=(8, 6))
    st.map("Treeview", background=[("selected", HOVER)], foreground=[("selected", FG)])
    st.map("Treeview.Heading", background=[("active", LINE)])
    st.configure("TCombobox", fieldbackground=CARD2, background=CARD2, foreground=FG, arrowcolor=MUTED, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE, padding=5)
    st.map("TCombobox", fieldbackground=[("readonly", CARD2)], foreground=[("readonly", FG)], selectbackground=[("readonly", CARD2)], selectforeground=[("readonly", FG)])
    st.configure("Vertical.TScrollbar", background=CARD2, troughcolor=BG, arrowcolor=MUTED, bordercolor=BG, lightcolor=CARD2, darkcolor=CARD2)
    st.configure("Horizontal.TScale", background=BG, troughcolor=CARD2)
    root.option_add("*TCombobox*Listbox.background", CARD2); root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.font", f(11)); root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)


def button(parent, text, cmd, kind="secondary", size="md", **kw):
    colors = {"primary": (ACCENT, ACCENT_DK, "white"), "play": (PLAY, PLAY_DK, "white"), "danger": ("#dc2626", "#b91c1c", "white"),
              "secondary": (CARD2, HOVER, FG), "ghost": (parent.cget("bg"), HOVER, MUTED), "switch": (SWITCH, darker(SWITCH), "white"),
              "ds": (DS, darker(DS), "white"), "gba": (GBA, darker(GBA), "white")}[kind]
    fs, px, py = {"sm": (9, 9, 4), "md": (10, 14, 7), "lg": (13, 22, 11)}[size]
    b = tk.Button(parent, text=text, command=cmd, bg=colors[0], fg=colors[2], activebackground=colors[1], activeforeground=colors[2],
                  relief="flat", bd=0, cursor="hand2", font=f(fs, True), padx=px, pady=py, highlightthickness=2,
                  highlightbackground=parent.cget("bg"), highlightcolor=GOLD, **kw)
    b._colors = colors
    b.bind("<Enter>", lambda e: b.configure(bg=b._colors[1]) if str(b["state"]) != "disabled" else None)
    b.bind("<Leave>", lambda e: b.configure(bg=b._colors[0]))
    return b


def card(parent, title=None, sub=None, bg=CARD, padx=18, pady=14):
    c = tk.Frame(parent, bg=bg, padx=padx, pady=pady, highlightthickness=1, highlightbackground=LINE)
    if title:
        tk.Label(c, text=title, bg=bg, fg=FG, font=f(12, True), anchor="w").pack(fill="x")
    if sub:
        wrap(tk.Label(c, text=sub, bg=bg, fg=MUTED, font=f(9), anchor="w", justify="left", wraplength=400)).pack(fill="x", pady=(2, 0))
    if title or sub: tk.Frame(c, bg=LINE, height=1).pack(fill="x", pady=(10, 10))
    return c


def wrap(label):
    def on(e):
        w = max(80, e.width - 6)
        last = getattr(label, "_wl", None)
        if last is not None and abs(last - w) <= 12: return
        n = getattr(label, "_wl_n", 0)
        if n >= 4: return                      # stop resize feedback loops (label width depends on its wrap)
        if n == 0: label.after(600, lambda: setattr(label, "_wl_n", 0))
        label._wl_n = n + 1; label._wl = w
        label.configure(wraplength=w)
    label.bind("<Configure>", on, add="+")
    return label


def pill(parent, text, color, fg="white", size=9):
    return tk.Label(parent, text=f" {text} ", bg=color, fg=fg, font=f(size, True), padx=6, pady=1)


def entry(parent, var, width=30, **kw):
    return tk.Entry(parent, textvariable=var, width=width, bg=CARD2, fg=FG, insertbackground=FG, relief="flat", font=f(11),
                    highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT, disabledbackground=CARD, disabledforeground=DIM, **kw)


def check(parent, text, var, **kw):
    bg = parent.cget("bg")
    return tk.Checkbutton(parent, text=text, variable=var, bg=bg, fg=FG, selectcolor=CARD2, activebackground=bg, activeforeground=FG,
                          font=f(10, True), anchor="w", highlightthickness=0, bd=0, **kw)


def radio(parent, text, var, value, **kw):
    bg = parent.cget("bg")
    return tk.Radiobutton(parent, text=text, variable=var, value=value, bg=bg, fg=FG, selectcolor=CARD2, activebackground=bg,
                          activeforeground=FG, font=f(10, True), anchor="w", highlightthickness=0, bd=0, **kw)


def header(parent, title, sub):
    h = tk.Frame(parent, bg=BG); h.pack(fill="x", pady=(0, 14))
    tk.Label(h, text=title, bg=BG, fg=FG, font=f(22, True), anchor="w").pack(fill="x")
    wrap(tk.Label(h, text=sub, bg=BG, fg=MUTED, font=f(11), anchor="w", justify="left", wraplength=900)).pack(fill="x")
    return h


class Segmented(tk.Frame):
    """Row of pill buttons, one active (used for filters, platform pickers and sub-tabs)."""
    def __init__(self, parent, items, command, value=None, colors=None):
        super().__init__(parent, bg=parent.cget("bg"))
        self.cmd, self.btns, self.colors = command, {}, colors or {}
        for key, text in items:
            b = tk.Button(self, text=text, relief="flat", bd=0, cursor="hand2", font=f(10, True), padx=14, pady=6,
                          highlightthickness=0, command=lambda k=key: self.set(k, True))
            b.pack(side="left", padx=(0, 6)); self.btns[key] = b
        self.value = None; self.set(value or items[0][0])

    def set(self, key, fire=False):
        self.value = key
        for k, b in self.btns.items():
            on = k == key; c = self.colors.get(k, ACCENT)
            b.configure(bg=c if on else CARD2, fg="white" if on else MUTED, activebackground=c if on else HOVER, activeforeground="white" if on else FG)
        if fire: self.cmd(key)


NATIVE_SCROLL = ("Listbox", "Text", "TCombobox", "Spinbox", "TSpinbox", "Treeview", "Scrollbar", "TScrollbar")


def scroll_target(w):
    """Walk UP from the widget under the pointer to the nearest Scroll area (None if a widget scrolls itself)."""
    first = True
    while w is not None:
        if w.winfo_class() in NATIVE_SCROLL: return None
        if isinstance(w, Scroll): return w
        w = getattr(w, "master", None); first = False
    return None


def wheel_units(event):
    if getattr(event, "num", None) == 4: return -3
    if getattr(event, "num", None) == 5: return 3
    d = getattr(event, "delta", 0) or 0
    if abs(d) >= 120: return int(-d / 120) * 3
    return -3 if d > 0 else (3 if d < 0 else 0)


def install_wheel(root):
    """ONE root-level wheel handler (no Enter/Leave juggling): scrolls the Scroll area under the mouse, whatever child it is over."""
    if getattr(root, "_wheel_installed", False): return
    root._wheel_installed = True

    def on_wheel(event):
        try: w = root.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError): w = event.widget if isinstance(event.widget, tk.Misc) else None
        sc = scroll_target(w)
        if sc is None: return None
        sc.scroll(wheel_units(event)); return "break"
    for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"): root.bind_all(ev, on_wheel, add="+")


class Scroll(tk.Frame):
    """Vertically scrollable area; put widgets in .inner. Mouse wheel works anywhere over it (see install_wheel)."""
    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")                      # always visible: its width never changes the layout
        self.canvas.pack(side="left", fill="both", expand=True)
        self._job = None
        self.inner.bind("<Configure>", lambda e: self._later(), add="+")
        self.canvas.bind("<Configure>", lambda e: (self.canvas.itemconfigure(self.win, width=e.width), self._later()), add="+")
        install_wheel(self.winfo_toplevel())

    def _later(self):
        if self._job is None: self._job = self.after_idle(self.update_region)

    def update_region(self):
        self._job = None
        try:
            h, ch = self.inner.winfo_reqheight(), max(1, self.canvas.winfo_height())
            self.canvas.configure(scrollregion=(0, 0, max(1, self.canvas.winfo_width()), max(h, ch)))
            if h <= ch: self.canvas.yview_moveto(0)
        except tk.TclError: pass

    def can_scroll(self): return self.inner.winfo_reqheight() > self.canvas.winfo_height()

    def scroll(self, units):
        if units and self.can_scroll(): self.canvas.yview_scroll(units, "units")


def option_widget(parent, meta, value, on_change=None):
    """Build the right input for one setting; returns (frame, getter, setter)."""
    bg = parent.cget("bg"); fr = tk.Frame(parent, bg=bg)
    t, ch = meta.get("type"), meta.get("choices")
    if t == "bool":
        v = tk.BooleanVar(value=bool(value)); check(fr, meta["label"], v, command=on_change, wraplength=230, justify="left").pack(anchor="w")
        get, set_ = (lambda: v.get()), (lambda x: v.set(bool(x)))
    else:
        tk.Label(fr, text=meta["label"], bg=bg, fg=FG, font=f(10, True), anchor="w", justify="left", wraplength=230).pack(anchor="w")
        if ch:
            v = tk.StringVar(value=str(value)); w = ttk.Combobox(fr, textvariable=v, values=[str(c) for c in ch], state="readonly", width=16, font=f(10))
            w.pack(anchor="w", pady=(2, 0))
            conv = (lambda s: int(s)) if ch and isinstance(ch[0], int) else (lambda s: s)
            get, set_ = (lambda: conv(v.get())), (lambda x: v.set(str(x)))
        else:
            sval = ",".join(map(str, value)) if isinstance(value, list) else ("" if value is None else str(value))
            v = tk.StringVar(value=sval); entry(fr, v, 18).pack(anchor="w", pady=(2, 0), ipady=2)
            def get(v=v, t=t):
                s = v.get().strip()
                if t == "int":
                    try: return int(s)
                    except ValueError: return 0
                if t == "list": return [x.strip() for x in s.split(",") if x.strip()]
                return s
            set_ = lambda x: v.set(",".join(map(str, x)) if isinstance(x, list) else str(x))
    if meta.get("help"):
        wrap(tk.Label(fr, text=meta["help"], bg=bg, fg=MUTED, font=f(8), anchor="w", justify="left", wraplength=260)).pack(fill="x", padx=(22 if t == "bool" else 0, 0))
    return fr, get, set_


TYPE_COLORS = {"Fire": "#f08030", "Water": "#6890f0", "Grass": "#78c850", "Electric": "#f8d030", "Psychic": "#f85888",
               "Dragon": "#7038f8", "Ghost": "#705898", "Dark": "#705848", "Fairy": "#ee99ac", "Steel": "#b8b8d0"}
PRESET_STYLE = (("easy", "#0d9488"), ("casual", "#0d9488"), ("standard", "#2563eb"), ("default", "#2563eb"), ("balanced", "#2563eb"),
                ("boss", "#d97706"), ("brutal", "#b91c1c"), ("hard", "#dc2626"), ("chaos", "#7c3aed"), ("soul", "#db2777"), ("speed", "#16a34a"))
BADGE_COLORS = ["#f5c542", "#14b8a6", "#f59e0b", "#10b981", "#a855f7", "#e63946", "#7dd3fc", "#e2e8f0"]  # gold, teal, amber, emerald, amethyst, crimson, ice, platinum


def preset_color(name):
    n = name.lower()
    return next((c for k, c in PRESET_STYLE if k in n), "#475569")


class BadgeCase(tk.Frame):
    """8-slot gym badge case: earned badges glow in jewel colours, the rest are dim outlines, plus an 'N / 8 Badges' pill."""
    def __init__(self, parent, badges=0, bg=None, size=18):
        bg = bg or parent.cget("bg"); super().__init__(parent, bg=bg)
        self.size = size; self.canvas = tk.Canvas(self, width=8 * (size + 6), height=size + 6, bg=bg, highlightthickness=0); self.canvas.pack(side="left")
        self.pill = tk.Label(self, text="", bg=CARD2, fg=MUTED, font=f(8, True), padx=8, pady=1); self.pill.pack(side="left", padx=(8, 0))
        self.badges = None; self.set(badges)

    def set(self, badges):
        try: badges = max(0, min(8, int(badges or 0)))
        except (TypeError, ValueError): badges = 0
        if badges == self.badges: return
        self.badges = badges; c, s = self.canvas, self.size; c.delete("all")
        for i in range(8):
            x, y = 3 + i * (s + 6) + s / 2, 3 + s / 2; r = s / 2
            pts = [x, y - r, x + r * .87, y - r * .35, x + r * .55, y + r, x - r * .55, y + r, x - r * .87, y - r * .35]
            if i < badges:
                c.create_polygon([p + (1 if k % 2 else 0) for k, p in enumerate(pts)], fill="#05070b", outline="")
                c.create_polygon(pts, fill=BADGE_COLORS[i], outline="white", width=1)
                c.create_oval(x - r * .45, y - r * .55, x - r * .05, y - r * .15, fill="white", outline="")
            else:
                c.create_polygon(pts, fill="", outline="#3a4560", width=1, dash=(2, 2))
        self.pill.configure(text=f"{badges} / 8 Badges", fg=GOLD if badges == 8 else (FG if badges else MUTED))
