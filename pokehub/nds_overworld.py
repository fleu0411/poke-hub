"""DS live co-op: DeSmuME Lua script (position + partner overlay) + bridge. melonDS has no Lua: save-sync, Soul-Link and Wi-Fi only."""
from . import overworld as OW

SCRIPT = "nds_overworld.lua"
GAMES = {"ADAE": "Diamond", "APAE": "Pearl", "CPUE": "Platinum", "IPKE": "HeartGold", "IPGE": "SoulSilver",
         "IRBO": "Black", "IRAO": "White", "IREO": "Black 2", "IRDO": "White 2"}
POSITION = {"CPUE"}   # games with (experimental) live position in the script; the others share party/save/Soul-Link
TIP = "DeSmuME: Tools > Lua Scripting > New Lua Script Window > Browse... > pick the PokeHub script > Run (path copied to your clipboard)."
NOTE = ("DeSmuME: live partner marker on screen + radar via the PokeHub Lua script. "
        "melonDS: live save-sync, party, Soul-Link and Wi-Fi trading/battling (melonDS has no Lua scripting).")


def install(folder=None, bridge=None): return OW.install_script(SCRIPT, folder, bridge)
