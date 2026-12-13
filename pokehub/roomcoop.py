"""DS / GBA co-op room: a small UDP relay + client for Live Save-Sync status, a shared Soul-Link tracker, partner feed and pings.
Also relays live overworld positions (pos) and parties for the Now Playing radar."""
import json, os, socket, struct, threading, time

MAGIC = b"PHCO"
PINGS = ["Ready for the Gym!", "Let's trade!", "Pause for a sec", "Shiny!", "Need help!", "GG!"]


def pack(obj): return MAGIC + json.dumps(obj, separators=(",", ":")).encode()


def unpack(data):
    if not data.startswith(MAGIC): return None
    try: return json.loads(data[4:])
    except ValueError: return None


class Room:
    def __init__(self):
        self.members = {}  # name -> {"addr", "seen", "status"}
        self.pairs = []    # {"route", "a", "b", "dead"}
        self.feed = []

    def snapshot(self):
        return {"op": "room", "members": {n: {**m["status"], "pos": m.get("pos"), "party": m.get("party", [])} for n, m in self.members.items()},
                "pairs": self.pairs, "feed": self.feed[-50:]}


class RoomServer:
    """Pure logic (handle) + optional socket thread (start)."""
    def __init__(self, timeout=30, clock=time.monotonic, password=None):
        self.rooms, self.timeout, self.clock = {}, timeout, clock
        from .invite import pw_hash
        self.pw = pw_hash(password) if password else None

    def _event(self, room, text):
        room.feed.append(time.strftime("%H:%M ") + text)

    def handle(self, msg, addr):
        if not isinstance(msg, dict) or "room" not in msg or "name" not in msg: return []
        if self.pw and msg.get("pw") != self.pw: return [(pack({"op": "error", "error": "Wrong room password"}), addr)]
        room = self.rooms.setdefault(str(msg["room"]).upper()[:8], Room()); name = str(msg["name"])[:16]
        op = msg.get("op")
        known = name in room.members
        m = room.members.setdefault(name, {"addr": addr, "seen": 0, "status": {}})
        m["addr"], m["seen"] = addr, self.clock()
        if op == "hello" and not known: self._event(room, f"{name} joined")
        elif op == "status":
            old = m["status"]; new = msg.get("status", {})
            if old and new.get("badges", 0) > old.get("badges", 0): self._event(room, f"{name} earned badge #{new['badges']}!")
            if old and new.get("save_time") != old.get("save_time"): self._event(room, f"{name} saved the game")
            m["status"] = new
        elif op == "pair_add":
            room.pairs.append({"route": str(msg.get("route", ""))[:30], "a": str(msg.get("a", ""))[:20], "b": str(msg.get("b", ""))[:20], "dead": False})
            self._event(room, f"{name} linked {msg.get('a')} <-> {msg.get('b')} on {msg.get('route')}")
        elif op == "pair_dead":
            i = int(msg.get("index", -1))
            if 0 <= i < len(room.pairs):
                room.pairs[i]["dead"] = True; p = room.pairs[i]
                self._event(room, f"\u2620 {p['a']} fainted - its Soul-Link partner {p['b']} is lost too ({p['route']})")
        elif op == "pos": m["pos"] = msg.get("pos") if isinstance(msg.get("pos"), dict) else None
        elif op == "party": m["party"] = [x for x in msg.get("party", []) if isinstance(x, dict)][:6]
        elif op == "ping": self._event(room, f"{name}: {str(msg.get('text', ''))[:80]}")
        elif op == "bye": room.members.pop(name, None); self._event(room, f"{name} left")
        snap = pack(room.snapshot())
        return [(snap, mm["addr"]) for mm in room.members.values()]

    def sweep(self):
        for room in self.rooms.values():
            for n in [n for n, m in room.members.items() if self.clock() - m["seen"] > self.timeout]:
                room.members.pop(n); self._event(room, f"{n} timed out")

    def start(self, port=27016, host="0.0.0.0"):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.sock.bind((host, port)); self.port = self.sock.getsockname()[1]
        self._stop = threading.Event()
        def loop():
            self.sock.settimeout(0.3); last = time.monotonic()
            while not self._stop.is_set():
                try:
                    data, addr = self.sock.recvfrom(65535)
                    for pkt, a in self.handle(unpack(data), addr): self.sock.sendto(pkt, a)
                except (socket.timeout, ConnectionResetError, OSError): pass
                if time.monotonic() - last > 2: self.sweep(); last = time.monotonic()
        threading.Thread(target=loop, daemon=True).start(); return self

    def stop(self):
        self._stop.set(); self.sock.close()


class RoomClient:
    def __init__(self, ip, port, room, name, password=""):
        from .invite import pw_hash
        self.addr = (ip, int(port)); self.room, self.name = room.upper()[:8], name[:16]; self.pw = pw_hash(password) if password else None
        self.state = {"members": {}, "pairs": [], "feed": []}
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.sock.settimeout(0.3); self._stop = threading.Event()

    def send(self, op, **kw):
        extra = {"pw": self.pw} if self.pw else {}
        try: self.sock.sendto(pack({"op": op, "room": self.room, "name": self.name, **extra, **kw}), self.addr); return True
        except OSError: return False

    def start(self):
        self.send("hello")
        def loop():
            last = 0
            while not self._stop.is_set():
                try:
                    data, _ = self.sock.recvfrom(65535); m = unpack(data)
                    if m and m.get("op") == "room": self.state = m
                    elif m and m.get("op") == "error": self.state = {**self.state, "error": m.get("error")}
                except (socket.timeout, OSError): pass
                if time.monotonic() - last > 5: self.send("hello"); last = time.monotonic()
        threading.Thread(target=loop, daemon=True).start(); return self

    def stop(self):
        self.send("bye"); self._stop.set(); self.sock.close()


# ---------------- save watching ----------------
G3_CHARS = {**{0xBB + i: chr(65 + i) for i in range(26)}, **{0xD5 + i: chr(97 + i) for i in range(26)}, **{0xA1 + i: str(i) for i in range(10)}, 0x00: " "}


def gen3_save_info(path):
    """Trainer name + play time from a Gen 3 .sav (newest of the two save slots)."""
    with open(path, "rb") as f: data = f.read()
    if len(data) < 0x1C000: return {}
    best = None
    for slot in (0, 0xE000):
        for s in range(14):
            off = slot + s * 0x1000
            sid, idx = struct.unpack_from("<H", data, off + 0xFF4)[0], struct.unpack_from("<I", data, off + 0xFFC)[0]
            if sid == 0 and (best is None or idx > best[1]): best = (off, idx)
    if not best: return {}
    off = best[0]
    name = "".join(G3_CHARS.get(b, "") for b in data[off:off + 7].split(b"\xff")[0])
    h, mnt = struct.unpack_from("<H", data, off + 0x0E)[0], data[off + 0x10]
    return {"trainer": name.strip(), "playtime": f"{h}:{mnt:02d}"}


def save_status(save_path, platform, game_title, badges=0):
    st = {"game": game_title, "platform": platform, "badges": int(badges)}
    if save_path and os.path.isfile(save_path):
        st["save_time"] = int(os.path.getmtime(save_path))
        if platform == "gba":
            try: st.update(gen3_save_info(save_path))
            except Exception: pass
    return st
