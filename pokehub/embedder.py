"""Docks an emulator window inside a PokeHub frame (Windows, user32 SetParent). Everything is injectable for tests.
On other systems (or if docking fails) the emulator simply runs in its own window."""
import subprocess, sys, time

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CAPTION, WS_THICKFRAME, WS_MINIMIZEBOX, WS_MAXIMIZEBOX, WS_SYSMENU, WS_POPUP = 0x00C00000, 0x00040000, 0x00020000, 0x00010000, 0x00080000, 0x80000000
WS_CHILD, WS_VISIBLE, WS_EX_TOOLWINDOW = 0x40000000, 0x10000000, 0x00000080
SWP_NOZORDER, SWP_FRAMECHANGED, SWP_SHOWWINDOW, SWP_NOMOVE, SWP_NOSIZE = 0x0004, 0x0020, 0x0040, 0x0002, 0x0001
WM_CLOSE = 0x0010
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

    def windows_for_pids(self, pids):
        ct, wt, out = self.ct, self.wt, []
        CB = ct.WINFUNCTYPE(ct.c_bool, wt.HWND, wt.LPARAM)
        def cb(h, _):
            pid = wt.DWORD(); self.u.GetWindowThreadProcessId(h, ct.byref(pid))
            if pid.value in pids and self.u.IsWindowVisible(h) and not (self.get_long(h, GWL_EXSTYLE) & WS_EX_TOOLWINDOW):
                r = wt.RECT(); self.u.GetWindowRect(h, ct.byref(r))
                if (r.right - r.left) > 200 and (r.bottom - r.top) > 150: out.append(h)
            return True
        self.u.EnumWindows(CB(cb), 0); return out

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
    """pid + its children (Windows: wmic-free toolhelp snapshot)."""
    pids = {pid}
    if sys.platform != "win32": return pids
    try:
        import ctypes
        from ctypes import wintypes
        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_char * 260)]
        k = ctypes.windll.kernel32; snap = k.CreateToolhelp32Snapshot(2, 0); e = PE(); e.dwSize = ctypes.sizeof(PE); rel = []
        ok = k.Process32First(snap, ctypes.byref(e))
        while ok: rel.append((e.th32ProcessID, e.th32ParentProcessID)); ok = k.Process32Next(snap, ctypes.byref(e))
        k.CloseHandle(snap)
        for _ in range(3): pids |= {c for c, p in rel if p in pids}
    except Exception: pass
    return pids


class Embedder:
    def __init__(self, proc, container_hwnd, api=None, pids=child_pids):
        self.proc, self.container, self.hwnd = proc, container_hwnd, None
        self.api = api if api is not None else (Win32() if sys.platform == "win32" else None)
        self.pids = pids; self.orig = None; self.docked = False

    @property
    def supported(self): return self.api is not None

    def find(self):
        if not self.api: return None
        hs = self.api.windows_for_pids(self.pids(self.proc.pid))
        return hs[0] if hs else None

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

    def stop(self, timeout=3.0, sleep=time.sleep):
        """WM_CLOSE first (emulators flush saves), then terminate, then kill."""
        if self.proc.poll() is not None: return self.proc.returncode
        if self.api and self.hwnd:
            try: self.api.post_close(self.hwnd)
            except Exception: pass
            t = 0.0
            while t < timeout and self.proc.poll() is None: sleep(0.1); t += 0.1
        if self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout)
            except subprocess.TimeoutExpired: self.proc.kill()
        return self.proc.poll()
