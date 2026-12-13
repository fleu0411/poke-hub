"""Docks an emulator window inside a PokeHub frame (Windows, user32 SetParent). Everything is injectable for tests.
On other systems (or if docking fails) the emulator simply runs in its own window."""
import os, subprocess, sys, time

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CAPTION, WS_THICKFRAME, WS_MINIMIZEBOX, WS_MAXIMIZEBOX, WS_SYSMENU, WS_POPUP = 0x00C00000, 0x00040000, 0x00020000, 0x00010000, 0x00080000, 0x80000000
WS_CHILD, WS_VISIBLE, WS_EX_TOOLWINDOW = 0x40000000, 0x10000000, 0x00000080
SWP_NOZORDER, SWP_FRAMECHANGED, SWP_SHOWWINDOW, SWP_NOMOVE, SWP_NOSIZE = 0x0004, 0x0020, 0x0040, 0x0002, 0x0001
WM_CLOSE = 0x0010
SW_HIDE, GW_OWNER = 0, 4
CONSOLE_CLASSES = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow"}
IGNORED_CLASSES = CONSOLE_CLASSES | {"IME", "MSCTFIME UI", "tooltips_class32"}
MIN_W, MIN_H = 200, 150


def is_candidate(w):
    """w = {"cls","visible","owner","w","h"}: a real top-level app window, not a console / IME / tooltip / tiny helper."""
    return (w["cls"] not in IGNORED_CLASSES and w["visible"] and not w["owner"] and w["w"] >= MIN_W and w["h"] >= MIN_H)


def best_window(wins):
    c = [w for w in wins if is_candidate(w)]
    return max(c, key=lambda w: w["w"] * w["h"])["hwnd"] if c else None
STRIP = WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU | WS_POPUP


def embedded_style(style):
    return ((style & ~STRIP) | WS_CHILD | WS_VISIBLE) & 0xFFFFFFFF


class Win32:
    """Thin ctypes wrapper around the few user32 calls we need."""
    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        self.u = ctypes.windll.user32
        self.u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        self.u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        self.u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        self.u.GetWindow.restype = ctypes.c_void_p

    def list_windows(self, pids):
        """Every top-level window owned by one of the pids: [{hwnd, cls, visible, owner, w, h}]."""
        ct, wt, out = self.ct, self.wt, []
        CB = ct.WINFUNCTYPE(ct.c_bool, wt.HWND, wt.LPARAM)
        def cb(h, _):
            pid = wt.DWORD(); self.u.GetWindowThreadProcessId(h, ct.byref(pid))
            if pid.value in pids:
                buf = ct.create_unicode_buffer(256); self.u.GetClassNameW(h, buf, 256)
                r = wt.RECT(); self.u.GetWindowRect(h, ct.byref(r))
                out.append({"hwnd": h, "cls": buf.value, "visible": bool(self.u.IsWindowVisible(h)), "owner": self.u.GetWindow(h, GW_OWNER) or 0,
                            "w": r.right - r.left, "h": r.bottom - r.top})
            return True
        self.u.EnumWindows(CB(cb), 0); return out

    def hide(self, h): return self.u.ShowWindow(h, SW_HIDE)

    def get_long(self, h, i): return self.u.GetWindowLongPtrW(h, i) & 0xFFFFFFFF
    def set_long(self, h, i, v):
        if v & 0x80000000: v -= 1 << 32
        return self.u.SetWindowLongPtrW(h, i, v)
    def set_parent(self, h, parent): return self.u.SetParent(h, parent)
    def set_pos(self, h, flags): return self.u.SetWindowPos(h, 0, 0, 0, 0, 0, flags)
    def move(self, h, x, y, w, ht): return self.u.MoveWindow(h, x, y, w, ht, True)
    def focus(self, h): return self.u.SetFocus(h)
    def post_close(self, h): return self.u.PostMessageW(h, WM_CLOSE, 0, 0)
    def is_window(self, h): return bool(self.u.IsWindow(h))


def child_pids(pid):
    """pid + all descendants (Windows: toolhelp snapshot with Process32FirstW/NextW), so launcher/shim children are included."""
    pids = {pid}
    if sys.platform != "win32": return pids
    try:
        import ctypes
        from ctypes import wintypes
        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p; k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PE)]; k.CloseHandle.argtypes = [ctypes.c_void_p]
        snap = k.CreateToolhelp32Snapshot(2, 0)
        if not snap or snap == ctypes.c_void_p(-1).value: return pids
        e = PE(); e.dwSize = ctypes.sizeof(PE); rel = []
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok: rel.append((e.th32ProcessID, e.th32ParentProcessID)); ok = k.Process32NextW(snap, ctypes.byref(e))
        k.CloseHandle(snap)
        pids = descendants(pid, rel)
    except Exception: pass
    return pids


def descendants(pid, rel):
    """pid plus every process whose parent chain reaches it; rel = [(child_pid, parent_pid)]."""
    pids = {pid}
    while True:
        new = {c for c, p in rel if p in pids and c not in pids}
        if not new: return pids
        pids |= new


class Embedder:
    def __init__(self, proc, container_hwnd, api=None, pids=child_pids):
        self.proc, self.container, self.hwnd = proc, container_hwnd, None
        self.api = api if api is not None else (Win32() if sys.platform == "win32" else None)
        self.pids = pids; self.orig = None; self.docked = False

    @property
    def supported(self): return self.api is not None

    def windows(self):
        return self.api.list_windows(self.pids(self.proc.pid)) if self.api else []

    def hide_consoles(self, wins=None):
        """Hide Ryujinx's black log terminal (ConsoleWindowClass / Windows Terminal / pseudo-console) so it never shows."""
        n = 0
        for w in (wins if wins is not None else self.windows()):
            if w["cls"] in CONSOLE_CLASSES and w["visible"]:
                try: self.api.hide(w["hwnd"]); n += 1
                except Exception: pass
        return n

    def find(self):
        """The real emulator GUI window (largest valid top-level window of the process tree); consoles are hidden, never docked."""
        if not self.api: return None
        wins = self.windows(); self.hide_consoles(wins)
        return best_window(wins)

    def area(self, hwnd):
        for w in self.windows():
            if w["hwnd"] == hwnd: return w["w"] * w["h"]
        return 0

    def upgrade(self):
        """After docking, a newer/larger real GUI window of the same process tree (e.g. game render window after a launcher) replaces the docked one."""
        if not (self.api and self.docked and self.hwnd): return False
        wins = self.windows(); self.hide_consoles(wins)
        cand = [w for w in wins if is_candidate(w) and w["hwnd"] != self.hwnd]
        if not cand: return False
        new = max(cand, key=lambda w: w["w"] * w["h"])
        cur = next((w for w in wins if w["hwnd"] == self.hwnd), None)
        if cur and new["w"] * new["h"] <= cur["w"] * cur["h"]: return False
        self.undock(); self.hwnd = None; self.orig = None
        return self.dock(new["hwnd"])

    def dock(self, hwnd=None):
        """Strip the frame, make it a child of our container. Returns True on success."""
        if not self.api: return False
        h = hwnd or self.hwnd or self.find()
        if not h: return False
        if self.hwnd != h or self.orig is None: self.orig = (self.api.get_long(h, GWL_STYLE), self.api.get_long(h, GWL_EXSTYLE))
        self.hwnd = h
        self.api.set_long(h, GWL_STYLE, embedded_style(self.orig[0]))
        if not self.api.set_parent(h, self.container):
            self.api.set_long(h, GWL_STYLE, self.orig[0]); return False
        self.api.set_pos(h, SWP_FRAMECHANGED | SWP_NOZORDER | SWP_SHOWWINDOW | SWP_NOMOVE | SWP_NOSIZE)
        self.docked = True; return True

    def undock(self):
        if not (self.api and self.hwnd and self.orig): return False
        self.api.set_parent(self.hwnd, 0)
        self.api.set_long(self.hwnd, GWL_STYLE, self.orig[0]); self.api.set_long(self.hwnd, GWL_EXSTYLE, self.orig[1])
        self.api.set_pos(self.hwnd, SWP_FRAMECHANGED | SWP_NOZORDER | SWP_SHOWWINDOW | SWP_NOMOVE | SWP_NOSIZE)
        self.api.move(self.hwnd, 80, 80, 1280, 760); self.docked = False; return True

    def resize(self, w, h):
        if self.api and self.hwnd and self.docked: self.api.move(self.hwnd, 0, 0, max(1, w), max(1, h))

    def focus(self):
        if self.api and self.hwnd and self.docked: self.api.focus(self.hwnd)

    def alive(self): return self.proc.poll() is None

    def stop(self, timeout=1.5, sleep=time.sleep, run=subprocess.run, alive=None):
        """Close the emulator for good: works docked, popped out or never docked. See stop_tree()."""
        return stop_tree(self.proc, self.api, self.pids, timeout, sleep, run, alive or pid_alive, extra=[self.hwnd] if self.hwnd else [])


def pid_alive(pid):
    if sys.platform == "win32":
        try:
            import ctypes
            k = ctypes.windll.kernel32; k.OpenProcess.restype = ctypes.c_void_p
            h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
            if not h: return False
            code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code)); k.CloseHandle(ctypes.c_void_p(h))
            return bool(ok) and code.value == 259          # STILL_ACTIVE
        except Exception: return False
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False
    except OSError: return True


def stop_tree(proc, api, pids_fn=child_pids, timeout=1.5, sleep=time.sleep, run=subprocess.run, alive=pid_alive, extra=()):
    """1) WM_CLOSE to every real GUI window of the process tree (emulators flush saves), wait ~timeout;
    2) anything still alive (confirm dialog, child process): taskkill /PID <pid> /T /F (Windows), kill leftover pids, proc.kill();
    3) wait for the process. Never depends on a window having been docked."""
    try: tree = set(pids_fn(proc.pid)) | {proc.pid}
    except Exception: tree = {proc.pid}
    def others(): return [p for p in tree if p != proc.pid and alive(p)]
    def running(): return proc.poll() is None or bool(others())
    if api and running():
        try:
            wins = api.list_windows(tree) if hasattr(api, "list_windows") else []
            targets = [w["hwnd"] for w in wins if w["cls"] not in CONSOLE_CLASSES | IGNORED_CLASSES] or []
            for h in list(dict.fromkeys(list(extra) + targets)):
                try: api.post_close(h)
                except Exception: pass
        except Exception: pass
        t = 0.0
        while t < timeout and running(): sleep(0.1); t += 0.1
    if running():
        try: tree |= set(pids_fn(proc.pid))
        except Exception: pass
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        if sys.platform == "win32":
            for args in (["taskkill", "/PID", str(proc.pid), "/T", "/F"],):
                try: run(args, capture_output=True, creationflags=flags, timeout=10)
                except Exception: pass
        try: proc.terminate() if sys.platform != "win32" else None
        except Exception: pass
        for p in [x for x in tree if x != proc.pid and alive(x)]:
            try:
                if sys.platform == "win32": run(["taskkill", "/PID", str(p), "/F"], capture_output=True, creationflags=flags, timeout=10)
                else: os.kill(p, 9)
            except Exception: pass
        if proc.poll() is None:
            try: proc.kill()
            except Exception: pass
    try: proc.wait(timeout=3)
    except Exception: pass
    return proc.poll()
