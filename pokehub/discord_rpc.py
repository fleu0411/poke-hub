"""Tiny Discord Rich Presence client over the local IPC pipe (stdlib only). Silently does nothing without Discord or a Client ID."""
import json, os, struct, sys, threading, time, uuid

OP_HANDSHAKE, OP_FRAME, OP_CLOSE = 0, 1, 2


def encode(op, payload):
    data = json.dumps(payload, separators=(",", ":")).encode()
    return struct.pack("<II", op, len(data)) + data


def decode(buf):
    """(op, payload, rest) or None if incomplete."""
    if len(buf) < 8: return None
    op, n = struct.unpack_from("<II", buf)
    if len(buf) < 8 + n: return None
    return op, json.loads(buf[8:8 + n] or b"{}"), buf[8 + n:]


def activity(screen="library", title=None, platform=None, tag=None, start=None):
    if screen != "playing" or not title:
        return {"details": "Browsing Library", "state": "PokeHub", "assets": {"large_text": "PokeHub"}}
    plat = {"switch": "Switch", "ds": "DS", "gba": "GBA"}.get(platform, platform or "")
    a = {"details": f"Playing {title}"[:128], "state": (f"{plat} \u2022 {tag}" if tag else plat)[:128], "assets": {"large_text": "PokeHub"}}
    if start: a["timestamps"] = {"start": int(start)}
    return a


def set_activity_payload(act, pid=None):
    return {"cmd": "SET_ACTIVITY", "args": {"pid": pid or os.getpid(), "activity": act}, "nonce": str(uuid.uuid4())}


def pipe_paths():
    if sys.platform == "win32": return [rf"\\.\pipe\discord-ipc-{i}" for i in range(10)]
    base = [os.environ.get(k) for k in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP")] + ["/tmp"]
    return [os.path.join(b, f"discord-ipc-{i}") for b in base if b for i in range(10)]


class Presence:
    def __init__(self, client_id="", enabled=False):
        self.client_id, self.enabled = str(client_id or "").strip(), enabled
        self.conn = None; self.status = "Off"; self.lock = threading.Lock(); self.last = None

    def _connect(self):
        for p in pipe_paths():
            try:
                if sys.platform == "win32": f = open(p, "r+b", buffering=0)
                else:
                    import socket
                    if not os.path.exists(p): continue
                    s = socket.socket(socket.AF_UNIX); s.settimeout(2); s.connect(p); f = s.makefile("rwb", buffering=0)
                f.write(encode(OP_HANDSHAKE, {"v": 1, "client_id": self.client_id})); f.read(8)
                return f
            except OSError: continue
        return None

    def update(self, act):
        """Send in the background; never blocks the UI."""
        self.last = act
        if not (self.enabled and self.client_id): self.status = "Off"; return
        threading.Thread(target=self._send, args=(act,), daemon=True).start()

    def _send(self, act):
        with self.lock:
            try:
                if self.conn is None: self.conn = self._connect()
                if self.conn is None: self.status = "Waiting for Discord"; return
                self.conn.write(encode(OP_FRAME, set_activity_payload(act))); self.status = "Connected"
            except OSError:
                self.conn = None; self.status = "Waiting for Discord"

    def clear(self): self.update(None)

    def close(self):
        try:
            if self.conn: self.conn.write(encode(OP_CLOSE, {})); self.conn.close()
        except OSError: pass
        self.conn = None
