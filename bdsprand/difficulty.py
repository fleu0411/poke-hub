"""Difficulty modes for the Brilliant Diamond trainers (same four modes and the same philosophy as the NDS randomizer).

Every mode is just a set of values for ordinary options, so the Difficulty tab can show them and the user can still
change any single one afterwards (the mode then reads "Custom"). Only fields that really exist in BDSP's
TrainerTable are touched (verified on the real masterdatas bundle):
  TrainerData : AIBit, UseItem1-4, FightType (double battles are never resized), TypeID -> TrainerType.LabelTrType
  TrainerPoke : P1..P6 {MonsNo, FormNo, Level, Seikaku (nature), Tokusei, Waza1-4, Item,
                TalentHp/Atk/Def/SpAtk/SpDef/Agi (IVs 0-31), EffortHp/Atk/Def/SpAtk/SpDef/Agi (EVs 0-252)}
"""

MODES = ("easy", "normal", "hard", "brutal")
KNOBS = ("trainer_level_pct", "boss_level_pct", "trainer_iv", "boss_iv", "trainer_ev", "boss_ev",
         "trainer_team_add", "boss_team_add", "boss_held", "trainer_battle_items", "boss_heal_items",
         "trainer_ai", "boss_natures", "rival_scaling", "trainer_remove_items")
NEUTRAL = dict(trainer_level_pct=0, boss_level_pct=0, trainer_iv=-1, boss_iv=-1, trainer_ev=-1, boss_ev=-1,
               trainer_team_add=0, boss_team_add=0, boss_held="keep", trainer_battle_items="keep", boss_heal_items=0,
               trainer_ai="keep", boss_natures=False, rival_scaling=False, trainer_remove_items=False)

MODE_VALUES = {
    "normal": dict(NEUTRAL),
    "easy": dict(NEUTRAL, trainer_level_pct=-10, trainer_iv=0, boss_iv=0, trainer_ev=0, boss_ev=0,
                 trainer_battle_items="none", trainer_remove_items=True),
    "hard": dict(NEUTRAL, trainer_level_pct=10, boss_level_pct=5, boss_iv=31, boss_ev=84, boss_team_add=1,
                 boss_held="good", trainer_ai="bosses", rival_scaling=True),
    "brutal": dict(NEUTRAL, trainer_level_pct=20, boss_level_pct=5, trainer_iv=31, boss_iv=31, trainer_ev=32, boss_ev=85,
                   trainer_team_add=1, boss_team_add=2, boss_held="best", boss_heal_items=2, trainer_ai="all",
                   boss_natures=True, rival_scaling=True),
}

DESCRIPTIONS = {
    "easy": "Easy: trainers are 10% lower level, every trainer Pokemon has 0 IVs and 0 EVs, and trainers carry no held items or battle items.",
    "normal": "Normal: the game's own difficulty. Nothing changes unless you set the options below yourself.",
    "hard": "Hard: trainers +10% level (Gym Leaders, Elite Four, Champion, Galactic bosses +5% more). Bosses and your rival get 1 extra "
            "Pokemon (up to 6), perfect IVs, 84 EVs in every stat, good held items and the best battle AI; the rival fields a bigger team in every early battle.",
    "brutal": "Brutal: trainers +20% level (bosses +5% more) with perfect IVs and some EVs and the best battle AI for everyone. Normal trainers get 1 extra "
              "Pokemon, bosses and your rival get 2 extra (up to 6), 510 EVs, the best held items, 2 Full Restores and good natures.",
    "custom": "Custom: you changed one of the options below, so this is your own mix. Pick a mode to load its defaults again.",
}

HELD_GOOD = (158, 157, 275)                    # Sitrus Berry, Lum Berry, Focus Sash
HELD_BEST = (234, 270, 275, 268, 158, 157)     # Leftovers, Life Orb, Focus Sash, Expert Belt, Sitrus Berry, Lum Berry
ITEM_FULL_RESTORE = 23
AI_FULL = 111                                  # AIBit the game itself uses for every Gym Leader / Elite Four / Champion / Galactic boss
AI_UPGRADABLE = (9, 11, 107)                   # the other AIBit values used by ordinary trainers and the early rival battles in the real data
NATURE_JOLLY, NATURE_ADAMANT, NATURE_TIMID, NATURE_MODEST = 13, 3, 10, 15
NATURE_HASTY, NATURE_NAIVE, NATURE_RASH, NATURE_LONELY = 11, 14, 19, 1
EV_KEYS = ("EffortHp", "EffortAtk", "EffortDef", "EffortSpAtk", "EffortSpDef", "EffortAgi")
IV_KEYS = ("TalentHp", "TalentAtk", "TalentDef", "TalentSpAtk", "TalentSpDef", "TalentAgi")
EMPTY_SLOT = {"MonsNo": 0, "FormNo": 0, "IsRare": 0, "Level": 0, "Sex": 3, "Seikaku": 0, "Tokusei": 0,
              "Waza1": 0, "Waza2": 0, "Waza3": 0, "Waza4": 0, "Item": 0, "Ball": 28, "Seal": -1,
              **{k: 0 for k in IV_KEYS}, **{k: 0 for k in EV_KEYS}}
SLOT_KEYS = tuple(EMPTY_SLOT)

def mode_values(name):
    return dict(MODE_VALUES[name])

def matching_mode(values, boss_rush=False):
    """Name of the mode whose knob values equal 'values' (a dict-like of the KNOBS), else 'custom'."""
    if boss_rush: return "custom"
    for m in MODES:
        if all(values[k] == v for k, v in MODE_VALUES[m].items()):
            return m
    return "custom"

def nature_for(stats):
    """stats = (hp, atk, def, spe, spa, spd) base stats -> a sensible nature id (Jolly / Adamant / Timid / Modest or a mixed one)."""
    hp, atk, de, spe, spa, spd = stats
    if atk >= spa + 10: return NATURE_JOLLY if spe >= 80 else NATURE_ADAMANT
    if spa >= atk + 10: return NATURE_TIMID if spe >= 80 else NATURE_MODEST
    return NATURE_HASTY if spe >= 80 else NATURE_NAIVE

class Profile:
    """Resolved trainer tuning for one kind of trainer (regular or boss)."""
    def __init__(self, level_pct=0, iv=-1, ev=-1, team_add=0, held="keep", battle_items="keep", heal=0, ai="keep",
                 natures=False, remove_items=False):
        self.level_pct, self.iv, self.ev, self.team_add, self.held = level_pct, iv, ev, team_add, held
        self.battle_items, self.heal, self.ai, self.natures, self.remove_items = battle_items, heal, ai, natures, remove_items
        self.base_level_pct = level_pct        # level % without the extra Gym Leader / Elite Four bonus (the rival gets this one)

    def changes_team(self):
        return any([self.iv >= 0, self.ev >= 0, self.team_add, self.held != "keep", self.natures, self.remove_items])

    def changes_data(self):
        return self.changes_team() or self.battle_items != "keep" or self.heal or self.ai != "keep"

def resolve(o):
    """(regular_profile, boss_profile) from Options. Boss rush = bosses at Brutal, everyone else at Easy."""
    if o.boss_rush:
        e, b = MODE_VALUES["easy"], MODE_VALUES["brutal"]
        reg = Profile(e["trainer_level_pct"], e["trainer_iv"], e["trainer_ev"], 0, "keep", e["trainer_battle_items"], 0, "keep", False, e["trainer_remove_items"])
        boss = Profile(b["trainer_level_pct"] + b["boss_level_pct"], b["boss_iv"], b["boss_ev"], b["boss_team_add"], b["boss_held"],
                       b["trainer_battle_items"], b["boss_heal_items"], b["trainer_ai"], b["boss_natures"], False)
        boss.base_level_pct = b["trainer_level_pct"]
        return reg, boss
    reg = Profile(o.trainer_level_pct, o.trainer_iv, o.trainer_ev, o.trainer_team_add, "keep", o.trainer_battle_items, 0,
                  "all" if o.trainer_ai == "all" else "keep", False, o.trainer_remove_items)
    boss = Profile(o.trainer_level_pct + o.boss_level_pct,
                   o.boss_iv if o.boss_iv >= 0 else o.trainer_iv, o.boss_ev if o.boss_ev >= 0 else o.trainer_ev,
                   o.boss_team_add, o.boss_held, o.trainer_battle_items, o.boss_heal_items, o.trainer_ai, o.boss_natures, o.trainer_remove_items)
    boss.base_level_pct = o.trainer_level_pct
    return reg, boss

def is_active(o):
    return bool(o.boss_rush) or any(getattr(o, k) != NEUTRAL[k] for k in KNOBS if k not in ("trainer_level_pct", "boss_level_pct"))
