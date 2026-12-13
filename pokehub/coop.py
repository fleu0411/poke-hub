"""BDSP Co-op v0.4.1 (relay + installer + live dashboard), vendored from fleu0411/bdsp-coop, plus the duplicate-name check."""
import hashlib, os, sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "coop")
if HERE not in sys.path: sys.path.insert(0, HERE)
import bdsp_coop_setup as setup  # noqa: E402
import relay_server  # noqa: E402

VERSION = setup.VERSION
validate, install, lan_ip, MOD_NAME = setup.validate, setup.install, setup.lan_ip, setup.MOD_NAME


def duplicate_names(names):
    seen, dup = {}, []
    for n in names:
        k = (n or "").strip().lower()
        if k and k in seen and seen[k] not in dup: dup.append(seen[k])
        seen.setdefault(k, n)
    return dup


def duplicate_warning(players):
    """players: [(room, slot, name)] from RelayThread.players()."""
    rooms = {}
    for room, _s, name in players: rooms.setdefault(room, []).append(name)
    d = [n for names in rooms.values() for n in duplicate_names(names)]
    return (f"Two players are both named '{d[0]}' - give each player a different name (e.g. Player 1 / Player 2) and Install again, "
            "or Warp and Gift can go to the wrong person.") if d else ""


def payload_info():
    out = []
    for n in ("subsdk9", "libbdsp_coop.nro"):
        p = os.path.join(setup.PAYLOAD, n)
        with open(p, "rb") as f: b = f.read()
        out.append((n, len(b), hashlib.sha256(b).hexdigest()))
    return out


def install_coop(ip, port, room, name, ryu_dir, features=None):
    err = validate(ip, port, room, name)
    if err: raise ValueError(err)
    return install(ip, port, room, name, root=ryu_dir, features=features)


def start_server(port, backup_dir):
    return relay_server.RelayThread(port=int(port), backup_dir=backup_dir).start()
