from dataclasses import dataclass, asdict, fields
import base64, json, zlib
from .difficulty import MODES, MODE_VALUES

@dataclass
class Options:
    seed: int = 0
    # Wild
    wild_true_random: bool = True          # Universal True-Random Wilds (ExeFS code patch)
    wild_exclude_legendaries: bool = False
    wild_max_gen: int = 4
    wild_tables: bool = True               # also randomize FieldEncountTable / ugdata if those bundles are present
    # Starters / statics
    starters: bool = True
    starter_mode: str = "random"           # random | custom
    starter_custom: str = ""               # e.g. "25,133,4"
    starter_legendaries: bool = False
    starter_basic_only: bool = True
    rival_follows_starter: bool = True
    statics: bool = False                  # _SP_WILD_BTL_SET / _WILD_BTL_SET in ev_script
    statics_story_legendaries: bool = False
    gift_eggs: bool = False                # _ADD_TAMAGO (Happiny / Riolu eggs)
    # Trainers & difficulty
    trainers: bool = True
    trainer_mode: str = "similar"          # random | similar
    trainer_legendaries: bool = False
    trainer_max_gen: int = 4
    trainer_full_evo_level: int = 0        # 0 = off; evolve trainer Pokemon at/above this level
    trainer_level_pct: int = 0             # -50..100
    boss_level_pct: int = 0                # extra % for Gym Leaders / Elite Four / Cynthia / Galactic bosses
    trainer_remove_items: bool = False
    tower_trainers: bool = False
    # Difficulty modes (bdsprand/difficulty.py). "difficulty" is the mode that filled the knobs below; any knob can be changed afterwards.
    difficulty: str = "normal"             # easy | normal | hard | brutal | custom
    boss_rush: bool = False                # bosses (Gym Leaders, Rival, Galactic bosses, Elite Four, Champion) at Brutal, everyone else at Easy
    rival_scaling: bool = False            # rival fields at least 3, 4, 5, then 6 Pokemon in successive battles
    trainer_iv: int = -1                   # -1 = vanilla, else every IV of every normal trainer Pokemon (0-31)
    boss_iv: int = -1                      # same for bosses + rival (-1 = follow trainer_iv)
    trainer_ev: int = -1                   # -1 = vanilla, else EVs per stat (0-85, never lowers a stronger vanilla spread unless 0)
    boss_ev: int = -1
    trainer_team_add: int = 0              # extra Pokemon for normal single-battle trainers (team stays <= 6)
    boss_team_add: int = 0                 # extra Pokemon for bosses + rival
    boss_held: str = "keep"                # keep | good | best : fills EMPTY boss held-item slots
    trainer_battle_items: str = "keep"     # keep | none : TrainerData.UseItem1-4
    boss_heal_items: int = 0               # extra Full Restores in empty UseItem slots of bosses
    trainer_ai: str = "keep"               # keep | bosses | all : TrainerData.AIBit |= 111 (the AI the game gives its bosses)
    boss_natures: bool = False             # sensible Jolly / Adamant / Timid / Modest ... natures for boss Pokemon
    # Pokemon / stats / types
    random_abilities: bool = False
    ability_ban_bad: bool = True
    random_types: bool = False
    stats_mode: str = "off"                # off | shuffle | randomize
    stats_pct: int = 25
    catch_mult: int = 1
    catch_min: int = 0                     # Route 201 mercy floor (0 = off)
    exp_mult: int = 1                      # PersonalTable.give_exp scaling
    # Evolutions
    trade_evos: bool = True
    random_evos: bool = False
    # Moves & TMs
    moves_levelup: bool = False
    moves_stab_pct: int = 40
    moves_4_start: bool = False
    tm_compat: str = "off"                 # off | random | full
    # Shops & items
    shops: bool = False
    shop_keep_essentials: bool = True
    zero_grind_mart: bool = False          # cheap Rare Candy + Ultra Ball in every mart
    pickup: bool = False
    floor_items: bool = False              # overworld Poke Ball items + hidden items (Dpr/ev_script fld_item / hide_item)
    floor_item_mode: str = "shuffle"       # shuffle (same items, new places) | random (new items from the safe pool)
    # QoL (ExeFS)
    fps60: bool = False
    shiny: str = "vanilla"                 # vanilla | 1/1024 | 1/512 | 1/256 | 1/100
    no_affection: bool = False
    game_speed: str = "1x"                 # 1x | 1.5x | 2x | 3x (music stays normal)
    spoiler_log: bool = True

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        names = {f.name for f in fields(cls)}
        o = cls()
        mode = str(d.get("difficulty", "normal")).lower()
        if mode in MODE_VALUES:          # a preset that only names a mode gets that mode's defaults; explicit keys still win
            for k, v in MODE_VALUES[mode].items():
                setattr(o, k, v)
        for k, v in d.items():
            if k in names:
                setattr(o, k, type(getattr(o, k))(v))
        return o.normalized()

    def apply_difficulty(self, mode):
        """Load a mode's knob values (Options.difficulty = mode). 'custom' keeps the current knobs."""
        mode = mode.lower()
        if mode != "custom":
            if mode not in MODE_VALUES: raise ValueError(f"difficulty must be one of {', '.join(MODES)}, custom")
            for k, v in MODE_VALUES[mode].items(): setattr(self, k, v)
        self.difficulty = mode
        return self

    def normalized(self):
        """Clamp / validate every difficulty and floor-item field (raises ValueError for unknown words)."""
        def one_of(name, allowed):
            v = str(getattr(self, name)).lower()
            if v not in allowed: raise ValueError(f"{name} must be one of {', '.join(allowed)} (got {v!r})")
            setattr(self, name, v)
        one_of("difficulty", MODES + ("custom",)); one_of("boss_held", ("keep", "good", "best"))
        one_of("trainer_battle_items", ("keep", "none")); one_of("trainer_ai", ("keep", "bosses", "all"))
        one_of("floor_item_mode", ("shuffle", "random"))
        clamp = lambda n, lo, hi: setattr(self, n, max(lo, min(hi, int(getattr(self, n)))))
        clamp("trainer_level_pct", -50, 100); clamp("boss_level_pct", 0, 100)
        clamp("trainer_iv", -1, 31); clamp("boss_iv", -1, 31); clamp("trainer_ev", -1, 85); clamp("boss_ev", -1, 85)
        clamp("trainer_team_add", 0, 5); clamp("boss_team_add", 0, 5); clamp("boss_heal_items", 0, 4)
        return self

    def code(self):
        raw = zlib.compress(json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode(), 9)
        body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
        return f"BDSR1-{zlib.crc32(raw) & 0xFFFF:04X}-{body}"

    @classmethod
    def from_code(cls, code):
        code = code.strip()
        if not code.startswith("BDSR1-"):
            raise ValueError("not a BDSR1 settings code")
        _, crc, body = code.split("-", 2)
        raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        if f"{zlib.crc32(raw) & 0xFFFF:04X}" != crc:
            raise ValueError("settings code checksum mismatch")
        return cls.from_dict(json.loads(zlib.decompress(raw)))

PRESETS = {
    "Standard": dict(),
    "Easy": dict(difficulty="easy"),
    "Hard": dict(difficulty="hard"),
    "Brutal": dict(difficulty="brutal"),
    "Boss Rush": dict(boss_rush=True, difficulty="custom"),
    "Chaos": dict(random_abilities=True, random_types=True, stats_mode="shuffle", random_evos=True,
                  moves_levelup=True, tm_compat="random", shops=True, pickup=True, statics=True,
                  statics_story_legendaries=True, gift_eggs=True, floor_items=True, floor_item_mode="random", trainer_mode="random",
                  trainer_legendaries=True, tower_trainers=True, shiny="1/256"),
    "Soul Link": dict(wild_exclude_legendaries=True, trainer_level_pct=10, boss_level_pct=10,
                      catch_min=45, trainer_full_evo_level=40, fps60=True, no_affection=True),
}

def preset(name, seed=0):
    o = Options.from_dict(PRESETS[name]); o.seed = seed
    return o

