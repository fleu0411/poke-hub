"""Look and feel: red / white / dark-gray ttk theme, a self-drawn ball icon and a header banner.
All art here is drawn in code (simple circles and lines); no game artwork, logos or fonts are used."""
import sys, tkinter as tk
from tkinter import ttk, font as tkfont

RED, RED_DK, DARK, MID, LIGHT, WHITE = '#d7263d', '#a51c2e', '#2b2d31', '#5c5f66', '#f2f2f4', '#ffffff'
OK, WARN, ERR, MUTED = '#1f8a4c', '#c26a00', '#c0182b', '#6b6e75'

def dpi_aware():
    if sys.platform == 'win32':
        try:
            import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try: ctypes.windll.user32.SetProcessDPIAware()
            except Exception: pass

def ball_image(root, size):
    """Draw the round red-and-white ball icon into a PhotoImage pixel by pixel."""
    img = tk.PhotoImage(master=root, width=size, height=size)
    c = (size - 1) / 2.0; r = size / 2.0 - 0.5; band = max(1.0, size * 0.07); btn = size * 0.17
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            dx, dy = x - c, y - c; d = (dx * dx + dy * dy) ** 0.5
            if d > r: row.append(None); continue
            if d > r - max(1.0, size * 0.05) or abs(dy) <= band / 2 and d > btn or btn - max(1.0, size * 0.05) < d <= btn:
                row.append(DARK)
            elif d <= btn - max(1.0, size * 0.05): row.append(WHITE)
            else: row.append(RED if dy < 0 else WHITE)
        rows.append(row)
    for y, row in enumerate(rows):
        for x, col in enumerate(row):
            if col: img.put(col, (x, y))
    return img

def apply(root):
    s = ttk.Style(root)
    try: s.theme_use('clam')
    except tk.TclError: pass
    fam = 'Segoe UI' if sys.platform == 'win32' else ('Helvetica' if sys.platform == 'darwin' else 'DejaVu Sans')
    if fam not in tkfont.families(root): fam = tkfont.nametofont('TkDefaultFont').actual('family')
    for n in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont'):
        try: tkfont.nametofont(n).configure(family=fam, size=10)
        except tk.TclError: pass
    root.configure(background=LIGHT)
    s.configure('.', background=LIGHT, foreground=DARK, font=(fam, 10), bordercolor='#cfd0d4', focuscolor=RED)
    s.configure('TFrame', background=LIGHT); s.configure('Card.TFrame', background=WHITE)
    s.configure('TLabel', background=LIGHT); s.configure('Card.TLabel', background=WHITE)
    s.configure('Muted.TLabel', foreground=MUTED); s.configure('Warn.TLabel', foreground=WARN)
    s.configure('TCheckbutton', background=WHITE, padding=2); s.map('TCheckbutton', background=[('active', WHITE)], indicatorcolor=[('selected', RED), ('!selected', WHITE)])
    s.configure('TRadiobutton', background=WHITE, padding=2); s.map('TRadiobutton', background=[('active', WHITE)], indicatorcolor=[('selected', RED), ('!selected', WHITE)])
    s.configure('TNotebook', background=LIGHT, borderwidth=0, tabmargins=(2, 4, 2, 0))
    s.configure('TNotebook.Tab', background='#dcdde1', foreground=DARK, padding=(12, 5), font=(fam, 10))
    s.map('TNotebook.Tab', background=[('selected', WHITE), ('active', '#ececef')], foreground=[('selected', RED)])
    s.configure('TButton', padding=(8, 3), width=-6, background='#e4e5e8')
    s.map('TButton', background=[('active', '#d6d7db')])
    s.configure('Accent.TButton', font=(fam, 12, 'bold'), padding=(28, 8), width=-12, background=RED, foreground=WHITE, bordercolor=RED_DK)
    s.map('Accent.TButton', background=[('disabled', '#b9a3a6'), ('active', RED_DK)], foreground=[('disabled', '#eee')])
    s.configure('Red.Horizontal.TProgressbar', background=RED, troughcolor='#e4e5e8', bordercolor='#cfd0d4')
    s.configure('TEntry', fieldbackground=WHITE); s.configure('TSpinbox', fieldbackground=WHITE, arrowsize=12)
    s.configure('TCombobox', fieldbackground=WHITE); s.map('TCombobox', fieldbackground=[('readonly', WHITE)])
    try:
        root._icon_imgs = [ball_image(root, 64), ball_image(root, 32), ball_image(root, 16)]
        root.iconphoto(True, *root._icon_imgs)
    except tk.TclError: pass
    return fam

def banner(root, fam, title, subtitle):
    h = int(round(64 * max(1.0, root.winfo_fpixels('1i') / 96.0)))
    cv = tk.Canvas(root, height=h, background=DARK, highlightthickness=0); cv.pack(fill='x', side='top')
    def draw(_=None):
        cv.delete('all'); w = cv.winfo_width()
        cv.create_rectangle(0, h - 4, w, h, fill=RED, outline='')
        r = (h - 16) // 2; x0, y0 = 14, 6
        cv.create_arc(x0, y0, x0 + 2 * r, y0 + 2 * r, start=0, extent=180, fill=RED, outline='')
        cv.create_arc(x0, y0, x0 + 2 * r, y0 + 2 * r, start=180, extent=180, fill=WHITE, outline='')
        cv.create_oval(x0, y0, x0 + 2 * r, y0 + 2 * r, outline=LIGHT, width=2)
        cv.create_line(x0, y0 + r, x0 + 2 * r, y0 + r, fill=DARK, width=max(2, r // 6))
        b = r // 3; cv.create_oval(x0 + r - b, y0 + r - b, x0 + r + b, y0 + r + b, fill=WHITE, outline=DARK, width=max(2, r // 8))
        tx = x0 + 2 * r + 14
        cv.create_text(tx, y0 + r - 9, text=title, anchor='w', fill=WHITE, font=(fam, 16, 'bold'))
        cv.create_text(tx, y0 + r + 13, text=subtitle, anchor='w', fill='#c9cbd0', font=(fam, 9))
    cv.bind('<Configure>', draw)
    return cv
