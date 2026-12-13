"""Facts verified against Brilliant Diamond 1.0.0 (see docs/VERIFICATION.md)."""
TITLE_ID = "0100000011d90000"          # Brilliant Diamond (Ryujinx uses the lowercase x16 form)
BUILD_ID = "F87FC6075104EC4D9642A4AA6BB22216"   # NSO ModuleId (first 16 bytes; rest are zero)
IPS_NAME = BUILD_ID + "0" * 32 + ".ips"   # Ryujinx trims trailing '0's from both sides; Atmosphere wants 64 hex
NSO_HEADER = 0x100                       # IPS offset = RVA + 0x100 (Ryujinx ApplyNsoPatches protectedOffset)
MOD_NAME = "BDSP_Randomizer"

ROMFS_PATHS = {
    "masterdatas": "romfs/Data/StreamingAssets/AssetAssistant/Dpr/masterdatas",
    "personal_masterdatas": "romfs/Data/StreamingAssets/AssetAssistant/Pml/personal_masterdatas",
    "ev_script": "romfs/Data/StreamingAssets/AssetAssistant/Dpr/ev_script",
    "ugdata": "romfs/Data/StreamingAssets/AssetAssistant/UnderGround/data/ugdata",
    "english": "romfs/Data/StreamingAssets/AssetAssistant/Message/english",
}

MAX_SPECIES = 493
ABILITY_BAN = {25, 54, 112, 129}         # Wonder Guard, Truant, Slow Start, Defeatist
MASTER_BALL = 1
RARE_CANDY = 50
ULTRA_BALL = 2
# Items always kept in general Poke Marts when "keep essentials" is on
ESSENTIAL_ITEMS = {4, 3, 2, 17, 26, 25, 24, 23, 28, 18, 22, 21, 19, 20, 27, 78, 79, 76, 77}

# EvolveCond enum (Pml.Personal.EvolveCond, dump.cs)
EVO_LEVELUP, EVO_TRADE, EVO_TRADE_ITEM, EVO_TRADE_SHELMET, EVO_ITEM = 4, 5, 6, 7, 8
TRADE_EVO_LEVEL = 36

# EvCmdID enum values (Dpr.EvScript.EvCmdID.NAME, dump.cs) and EvData.ArgType
CMD_END = 3
CMD_ADD_POKEMON = 218
CMD_ADD_TAMAGO = 219
CMD_WILD_BTL_SET = 401
CMD_SP_WILD_BTL_SET = 402
CMD_FIRST_BTL_SET = 403
ARG_COMMAND, ARG_FLOAT, ARG_WORK, ARG_FLAG, ARG_SYSFLAG, ARG_STRING = 0, 1, 2, 3, 4, 5

BOSS_LABEL_KEYS = ("LEADER", "BIGFOUR", "CHAMPION", "GINGALBOSS", "GINGALEADER")
RIVAL_LABEL_KEY = "RIVAL"
STARTERS = (387, 390, 393)   # Turtwig, Chimchar, Piplup
