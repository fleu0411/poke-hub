"""GBA live co-op: mGBA Lua script (map, position, party) + the PokeHub bridge."""
from . import overworld as OW, party as PT

SCRIPT = "gba_overworld.lua"
GAMES = {"BPRE": "FireRed (US)", "BPGE": "LeafGreen (US)", "BPEE": "Emerald (US)", "AXVE": "Ruby (US)", "AXPE": "Sapphire (US)"}
TIP = "mGBA: Tools > Scripting... > File > Load script... and pick the PokeHub script (path copied to your clipboard)."


def install(folder=None, bridge=None): return OW.install_script(SCRIPT, folder, bridge)


def party_from(state):
    return PT.gen3_party(bytes.fromhex(state["party_hex"])) if state and state.get("party_hex") else []
