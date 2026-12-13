"""Room Invite Codes: POKE-XXXX-XXXX-XXXX-XXXX holds platform + host IP + port, masked with the room password.
A wrong password (or a typo) is detected right away. No IPs to type."""
import hashlib, hmac, ipaddress, os, socket, struct, urllib.request

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"   # Crockford base32 (no I, L, O, U)
PLATFORMS = {"switch": 1, "ds": 2, "gba": 3}
PLAT_NAMES = {v: k for k, v in PLATFORMS.items()}
VERSION = 1
ERROR = "Wrong password or invalid invite code"
DEFAULT_PORTS = {"switch": 27015, "ds": 27016, "gba": 27016}


def _b32(data):
    n = int.from_bytes(data, "big"); bits = len(data) * 8; out = ""
    for i in range((bits + 4) // 5): out = ALPHABET[(n >> (5 * i)) & 31] + out
    return out


def _unb32(s, nbytes):
    n = 0
    for ch in s: n = n * 32 + ALPHABET.index(ch)
    return n.to_bytes(nbytes, "big")


def _key(password, salt): return hashlib.sha256(b"PokeHub-invite|" + salt + password.encode("utf-8")).digest()
def _tag(password, salt, plain): return hmac.new(hashlib.sha256(password.encode("utf-8")).digest(), salt + plain, hashlib.sha256).digest()[:2]


def encode(platform, ip, port, password, salt=None):
    if not password: raise ValueError("Pick a room password first.")
    salt = salt if salt is not None else os.urandom(1)
    plain = bytes([(VERSION << 4) | PLATFORMS[platform]]) + ipaddress.IPv4Address(ip).packed + struct.pack(">H", int(port))
    masked = bytes(a ^ b for a, b in zip(plain, _key(password, salt)))
    s = _b32(salt + masked + _tag(password, salt, plain))
    return "POKE-" + "-".join(s[i:i + 4] for i in range(0, 16, 4))


def normalize(code):
    s = (code or "").upper().replace(" ", "").replace("-", "")
    if s.startswith("POKE"): s = s[4:]
    return s.translate(str.maketrans("OIL", "011"))


def decode(code, password):
    """-> (platform, ip, port); raises ValueError(ERROR) on a wrong password or bad code."""
    s = normalize(code)
    if len(s) != 16 or any(c not in ALPHABET for c in s): raise ValueError(ERROR)
    raw = _unb32(s, 10); salt, masked, tag = raw[:1], raw[1:8], raw[8:]
    plain = bytes(a ^ b for a, b in zip(masked, _key(password or "", salt)))
    if not hmac.compare_digest(tag, _tag(password or "", salt, plain)) or plain[0] >> 4 != VERSION or (plain[0] & 15) not in PLAT_NAMES: raise ValueError(ERROR)
    return PLAT_NAMES[plain[0] & 15], str(ipaddress.IPv4Address(plain[1:5])), struct.unpack(">H", plain[5:7])[0]


def room_code(password):
    """Room name both players get from the password (BDSP plugin rooms are max 8 letters)."""
    return "P" + _b32(hashlib.sha256(b"PokeHub-room|" + password.encode("utf-8")).digest()[:4])[:6]


def pw_hash(password): return hashlib.sha256(b"PokeHub-roompw|" + (password or "").encode("utf-8")).hexdigest()[:24]


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close(); return ip
    except OSError: return "127.0.0.1"


def public_ip(timeout=3, fetch=None):
    """Your internet IP (ipify, then ifconfig.me); None when offline."""
    fetch = fetch or (lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "PokeHub"}), timeout=timeout).read().decode().strip())
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
        try:
            ip = fetch(url); ipaddress.IPv4Address(ip); return ip
        except Exception: continue
    return None
