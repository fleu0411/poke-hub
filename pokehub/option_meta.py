'''Every real setting of the bundled BDSP and NDS randomizer engines (generated from their Options dataclasses).'''
GROUPS = ['Starters', 'Wild Encounters', 'Trainers & Bosses', 'Pokemon Attributes', 'Moves & Movesets', 'Items, Static & Gift Pokemon', 'Quality of Life & Misc']
OPTIONS = {
"bdsp": [
{
"key": "wild_true_random",
"type": "bool",
"label": "True-random wild Pokemon",
"help": "Universal True-Random Wilds (ExeFS code patch)",
"group": "Wild Encounters",
"choices": None
},
{
"key": "wild_exclude_legendaries",
"type": "bool",
"label": "Wild exclude legendaries",
"help": "",
"group": "Wild Encounters",
"choices": None
},
{
"key": "wild_max_gen",
"type": "int",
"label": "Newest generation allowed",
"help": "",
"group": "Wild Encounters",
"choices": None
},
{
"key": "wild_tables",
"type": "bool",
"label": "Also shuffle encounter tables",
"help": "also randomize FieldEncountTable / ugdata if those bundles are present",
"group": "Wild Encounters",
"choices": None
},
{
"key": "starters",
"type": "bool",
"label": "Starters",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_mode",
"type": "str",
"label": "Starter mode",
"help": "",
"group": "Starters",
"choices": [
"random",
"custom"
]
},
{
"key": "starter_custom",
"type": "str",
"label": "Custom starters (3, comma separated)",
"help": "e.g. \"25,133,4\"",
"group": "Starters",
"choices": None
},
{
"key": "starter_legendaries",
"type": "bool",
"label": "Starter legendaries",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_basic_only",
"type": "bool",
"label": "Starter basic only",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "rival_follows_starter",
"type": "bool",
"label": "Rival follows starter",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "statics",
"type": "bool",
"label": "Statics",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "statics_story_legendaries",
"type": "bool",
"label": "Statics story legendaries",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "gift_eggs",
"type": "bool",
"label": "Gift eggs",
"help": "(Happiny / Riolu eggs)",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "trainers",
"type": "bool",
"label": "Trainers",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_mode",
"type": "str",
"label": "Trainer mode",
"help": "",
"group": "Trainers & Bosses",
"choices": [
"random",
"similar"
]
},
{
"key": "trainer_legendaries",
"type": "bool",
"label": "Trainer legendaries",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_max_gen",
"type": "int",
"label": "Newest generation allowed",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_full_evo_level",
"type": "int",
"label": "Fully evolve trainer Pokemon from level (0 = off)",
"help": "0 = off; evolve trainer Pokemon at/above this level",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_level_pct",
"type": "int",
"label": "Trainer level change %",
"help": "-50..100",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "boss_level_pct",
"type": "int",
"label": "Extra boss level %",
"help": "extra % for Gym Leaders / Elite Four / Cynthia / Galactic bosses",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_remove_items",
"type": "bool",
"label": "Trainer remove items",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "tower_trainers",
"type": "bool",
"label": "Tower trainers",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "difficulty",
"type": "str",
"label": "Difficulty",
"help": "",
"group": "Trainers & Bosses",
"choices": [
"easy",
"normal",
"hard",
"brutal",
"custom"
]
},
{
"key": "boss_rush",
"type": "bool",
"label": "Boss rush",
"help": "bosses (Gym Leaders, Rival, Galactic bosses, Elite Four, Champion) at Brutal, everyone else at Easy",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "rival_scaling",
"type": "bool",
"label": "Rival scaling",
"help": "rival fields at least 3, 4, 5, then 6 Pokemon in successive battles",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_iv",
"type": "int",
"label": "Trainer IVs (-1 = normal)",
"help": "-1 = vanilla, else every IV of every normal trainer Pokemon (0-31)",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "boss_iv",
"type": "int",
"label": "Boss IVs (-1 = normal)",
"help": "same for bosses + rival (-1 = follow trainer_iv)",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_ev",
"type": "int",
"label": "Trainer EVs (-1 = normal)",
"help": "-1 = vanilla, else EVs per stat (0-85, never lowers a stronger vanilla spread unless 0)",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "boss_ev",
"type": "int",
"label": "Boss EVs (-1 = normal)",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_team_add",
"type": "int",
"label": "Extra Pokemon for trainers",
"help": "extra Pokemon for normal single-battle trainers (team stays <= 6)",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "boss_team_add",
"type": "int",
"label": "Extra Pokemon for bosses",
"help": "extra Pokemon for bosses + rival",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "boss_held",
"type": "str",
"label": "Boss held items",
"help": "Fills empty boss held-item slots",
"group": "Trainers & Bosses",
"choices": [
"keep",
"good",
"best"
]
},
{
"key": "trainer_battle_items",
"type": "str",
"label": "Trainer battle items",
"help": "",
"group": "Trainers & Bosses",
"choices": [
"keep",
"none"
]
},
{
"key": "boss_heal_items",
"type": "int",
"label": "Extra Full Restores for bosses",
"help": "extra Full Restores in empty UseItem slots of bosses",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_ai",
"type": "str",
"label": "Smarter trainer AI",
"help": "Gives trainers the battle AI the game gives Gym Leaders",
"group": "Trainers & Bosses",
"choices": [
"keep",
"bosses",
"all"
]
},
{
"key": "boss_natures",
"type": "bool",
"label": "Boss natures",
"help": "sensible Jolly / Adamant / Timid / Modest ... natures for boss Pokemon",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "random_abilities",
"type": "bool",
"label": "Random abilities",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "ability_ban_bad",
"type": "bool",
"label": "Ability ban bad",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "random_types",
"type": "bool",
"label": "Random types",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "stats_mode",
"type": "str",
"label": "Base stats",
"help": "",
"group": "Pokemon Attributes",
"choices": [
"off",
"shuffle",
"randomize"
]
},
{
"key": "stats_pct",
"type": "int",
"label": "Base stats random range %",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "catch_mult",
"type": "int",
"label": "Catch rate multiplier",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "catch_min",
"type": "int",
"label": "Minimum catch rate",
"help": "Route 201 mercy floor (0 = off)",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "exp_mult",
"type": "int",
"label": "EXP multiplier",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "trade_evos",
"type": "bool",
"label": "Trade evolutions",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "random_evos",
"type": "bool",
"label": "Random evolutions",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "moves_levelup",
"type": "bool",
"label": "Moves levelup",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_stab_pct",
"type": "int",
"label": "Same-type (STAB) move chance %",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_4_start",
"type": "bool",
"label": "Know 4 moves from level 1",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "tm_compat",
"type": "str",
"label": "TM compatibility",
"help": "",
"group": "Moves & Movesets",
"choices": [
"off",
"random",
"full"
]
},
{
"key": "shops",
"type": "bool",
"label": "Shops",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "shop_keep_essentials",
"type": "bool",
"label": "Shop keep essentials",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "zero_grind_mart",
"type": "bool",
"label": "Zero grind mart",
"help": "cheap Rare Candy + Ultra Ball in every mart",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "pickup",
"type": "bool",
"label": "Pickup",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "floor_items",
"type": "bool",
"label": "Floor items",
"help": "overworld Poke Ball items + hidden items",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "floor_item_mode",
"type": "str",
"label": "Floor item mode",
"help": "shuffle = same items in new places, random = new items from a safe pool",
"group": "Items, Static & Gift Pokemon",
"choices": [
"shuffle",
"random"
]
},
{
"key": "fps60",
"type": "bool",
"label": "60 FPS",
"help": "",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "shiny",
"type": "str",
"label": "Shiny odds",
"help": "",
"group": "Quality of Life & Misc",
"choices": [
"vanilla",
"1/1024",
"1/512",
"1/256",
"1/100"
]
},
{
"key": "no_affection",
"type": "bool",
"label": "Turn off affection battle bonuses",
"help": "",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "game_speed",
"type": "str",
"label": "Game speed",
"help": "music stays normal",
"group": "Quality of Life & Misc",
"choices": [
"1x",
"1.5x",
"2x",
"3x"
]
},
{
"key": "spoiler_log",
"type": "bool",
"label": "Write a spoiler log",
"help": "",
"group": "Quality of Life & Misc",
"choices": None
}
],
"nds": [
{
"key": "wild_exclude_legendaries",
"type": "bool",
"label": "Wild exclude legendaries",
"help": "",
"group": "Wild Encounters",
"choices": None
},
{
"key": "wild_max_gen",
"type": "int",
"label": "Newest generation allowed",
"help": "",
"group": "Wild Encounters",
"choices": None
},
{
"key": "trainers",
"type": "bool",
"label": "Trainers",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_mode",
"type": "str",
"label": "Trainer mode",
"help": "",
"group": "Trainers & Bosses",
"choices": [
"random",
"similar",
"type"
]
},
{
"key": "trainer_bst_pct",
"type": "int",
"label": "Similar strength range %",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_strip_moves",
"type": "bool",
"label": "Trainers use new moves (not old ones)",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_legendaries",
"type": "bool",
"label": "Trainer legendaries",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_max_gen",
"type": "int",
"label": "Newest generation allowed",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "rival_consistent",
"type": "bool",
"label": "Rival keeps the same team",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_remove_items",
"type": "bool",
"label": "Trainer remove items",
"help": "",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_level_boost",
"type": "int",
"label": "Trainer level change %",
"help": "percent (negative = easier)",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_any_species",
"type": "bool",
"label": "Trainer any species",
"help": "any trainer may use any species (legendaries too), ignores the filters above",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "difficulty",
"type": "str",
"label": "Difficulty",
"help": "",
"group": "Trainers & Bosses",
"choices": [
"easy",
"normal",
"hard",
"brutal"
]
},
{
"key": "boss_rush",
"type": "bool",
"label": "Boss rush",
"help": "gym leaders / E4 / Champion at max difficulty, everyone else easy",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "gym_type_lock",
"type": "bool",
"label": "Gyms keep their type",
"help": "randomized gym leader / E4 teams keep their specialty type",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "rival_scaling",
"type": "bool",
"label": "Rival scaling",
"help": "rival gets one more Pokemon per battle, up to 6",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "trainer_boss_natures",
"type": "bool",
"label": "Trainer boss natures",
"help": "Gen 4: good natures for boss Pokemon (IVs 30-31); always on with Brutal",
"group": "Trainers & Bosses",
"choices": None
},
{
"key": "starters",
"type": "bool",
"label": "Starters",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_mode",
"type": "str",
"label": "Starter mode",
"help": "",
"group": "Starters",
"choices": [
"random",
"custom"
]
},
{
"key": "starter_custom",
"type": "list",
"label": "Custom starters (3, comma separated)",
"help": "3 names or national dex numbers",
"group": "Starters",
"choices": None
},
{
"key": "starter_legendaries",
"type": "bool",
"label": "Starter legendaries",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_max_gen",
"type": "int",
"label": "Newest generation allowed",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_basic_only",
"type": "bool",
"label": "Starter basic only",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_bst_min",
"type": "int",
"label": "Starter base stat total min",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_bst_max",
"type": "int",
"label": "Starter base stat total max",
"help": "",
"group": "Starters",
"choices": None
},
{
"key": "starter_draft",
"type": "bool",
"label": "Starter draft",
"help": "6 choices (Pt/DP: hold L while the briefcase opens)",
"group": "Starters",
"choices": None
},
{
"key": "starter_perfect_ivs",
"type": "bool",
"label": "Starter perfect ivs",
"help": "all but HGSS",
"group": "Starters",
"choices": None
},
{
"key": "trade_evos",
"type": "bool",
"label": "Trade evolutions",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "full_tm_compat",
"type": "bool",
"label": "Full tm compat",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "random_abilities",
"type": "bool",
"label": "Random abilities",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "shops",
"type": "bool",
"label": "Shops",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "shop_keep_essentials",
"type": "bool",
"label": "Shop keep essentials",
"help": "leave marts that sell Poke Balls / Potions unchanged",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "shop_keep_tm_shops",
"type": "bool",
"label": "Shop keep tm shops",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "shop_allow_tms",
"type": "bool",
"label": "Shop allow tms",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "shop_allow_master_ball",
"type": "bool",
"label": "Shop allow master ball",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "moves_levelup",
"type": "bool",
"label": "Moves levelup",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_tms",
"type": "bool",
"label": "Moves tms",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_4_start",
"type": "bool",
"label": "Know 4 moves from level 1",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_starter_good",
"type": "bool",
"label": "Moves starter good",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_starter_power",
"type": "int",
"label": "Starter good move: min power",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_stab_pct",
"type": "int",
"label": "Same-type (STAB) move chance %",
"help": "% chance a picked move must share a type with the Pokemon",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "moves_ban_gamebreaking",
"type": "bool",
"label": "Ban game-breaking moves",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "fastest_text",
"type": "bool",
"label": "Fastest text",
"help": "",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "always_run",
"type": "bool",
"label": "Always run",
"help": "",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "exp_multiplier",
"type": "int",
"label": "Exp multiplier",
"help": "base EXP yields x N",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "catch_multiplier",
"type": "int",
"label": "Catch multiplier",
"help": "catch rates x N (max 255)",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "fast_eggs",
"type": "bool",
"label": "Fast eggs",
"help": "eggs hatch after 1 egg cycle",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "mart_candy_stones",
"type": "bool",
"label": "Mart candy stones",
"help": "Rare Candy + evolution stones in Poke Marts (B2W2)",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "random_stats",
"type": "str",
"label": "Base stats",
"help": "off / shuffle / random",
"group": "Pokemon Attributes",
"choices": [
"off",
"shuffle",
"random"
]
},
{
"key": "random_stats_pct",
"type": "int",
"label": "Base stats random range %",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "random_stats_keep_hp",
"type": "bool",
"label": "Random stats keep hp",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "random_types",
"type": "bool",
"label": "Random types",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "random_tm_compat",
"type": "bool",
"label": "Random tm compat",
"help": "",
"group": "Moves & Movesets",
"choices": None
},
{
"key": "random_evolutions",
"type": "bool",
"label": "Random evolutions",
"help": "",
"group": "Pokemon Attributes",
"choices": None
},
{
"key": "wild_held_items",
"type": "bool",
"label": "Wild held items",
"help": "",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "static_pokemon",
"type": "bool",
"label": "Static pokemon",
"help": "randomize fixed wild battles (legendary -> legendary)",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "static_story",
"type": "bool",
"label": "Static story",
"help": "also the story legendaries",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "field_items",
"type": "bool",
"label": "Field items",
"help": "shuffle item balls (TMs/HMs, key items, Master Ball kept)",
"group": "Items, Static & Gift Pokemon",
"choices": None
},
{
"key": "shiny_multiplier",
"type": "int",
"label": "Shiny chance multiplier",
"help": "shiny chance x N (threshold 8*N, max 255)",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "battle_anims_off",
"type": "bool",
"label": "Battle animations off for new saves",
"help": "new saves start with battle animations off (Gen 4)",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "force_set_mode",
"type": "bool",
"label": "Battle style always Set (Nuzlocke)",
"help": "Nuzlocke: battle style always Set (Gen 4)",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "start_money",
"type": "int",
"label": "Starting money (0 = normal)",
"help": "0 = unchanged (Gen 4 only)",
"group": "Quality of Life & Misc",
"choices": None
},
{
"key": "spoiler_log",
"type": "bool",
"label": "Write a spoiler log",
"help": "write <output>.log.txt (settings, seed, changes; starters only if revealed)",
"group": "Quality of Life & Misc",
"choices": None
}
]
}
NDS_PRESETS = {
"Balanced": {
"wild_exclude_legendaries": True,
"trainer_mode": "similar",
"trainer_bst_pct": 15,
"trainer_legendaries": False,
"starter_legendaries": False,
"starter_basic_only": True,
"trade_evos": True,
"fastest_text": True
},
"Boss Rush": {
"seed": None,
"wild_exclude_legendaries": False,
"wild_max_gen": 9,
"trainers": True,
"trainer_mode": "random",
"trainer_bst_pct": 10,
"trainer_strip_moves": True,
"trainer_legendaries": True,
"trainer_max_gen": 9,
"rival_consistent": True,
"trainer_remove_items": False,
"trainer_level_boost": 0,
"trainer_any_species": False,
"difficulty": "normal",
"boss_rush": True,
"gym_type_lock": True,
"rival_scaling": False,
"trainer_boss_natures": False,
"starters": True,
"starter_mode": "random",
"starter_custom": [],
"starter_legendaries": True,
"starter_max_gen": 9,
"starter_basic_only": False,
"starter_bst_min": 0,
"starter_bst_max": 999,
"trade_evos": False,
"full_tm_compat": False,
"random_abilities": False,
"shops": False,
"shop_keep_essentials": True,
"shop_keep_tm_shops": True,
"shop_allow_tms": False,
"shop_allow_master_ball": False,
"moves_levelup": False,
"moves_tms": False,
"moves_4_start": False,
"moves_starter_good": False,
"moves_starter_power": 50,
"moves_stab_pct": 0,
"moves_ban_gamebreaking": True,
"fastest_text": False,
"always_run": False,
"exp_multiplier": 1,
"catch_multiplier": 1,
"fast_eggs": False,
"mart_candy_stones": False,
"spoiler_log": False
},
"Brutal": {
"seed": None,
"wild_exclude_legendaries": False,
"wild_max_gen": 9,
"trainers": True,
"trainer_mode": "random",
"trainer_bst_pct": 10,
"trainer_strip_moves": True,
"trainer_legendaries": True,
"trainer_max_gen": 9,
"rival_consistent": True,
"trainer_remove_items": False,
"trainer_level_boost": 0,
"trainer_any_species": False,
"difficulty": "brutal",
"boss_rush": False,
"gym_type_lock": True,
"rival_scaling": True,
"trainer_boss_natures": True,
"starters": True,
"starter_mode": "random",
"starter_custom": [],
"starter_legendaries": True,
"starter_max_gen": 9,
"starter_basic_only": False,
"starter_bst_min": 0,
"starter_bst_max": 999,
"trade_evos": False,
"full_tm_compat": False,
"random_abilities": False,
"shops": False,
"shop_keep_essentials": True,
"shop_keep_tm_shops": True,
"shop_allow_tms": False,
"shop_allow_master_ball": False,
"moves_levelup": False,
"moves_tms": False,
"moves_4_start": False,
"moves_starter_good": False,
"moves_starter_power": 50,
"moves_stab_pct": 0,
"moves_ban_gamebreaking": True,
"fastest_text": False,
"always_run": False,
"exp_multiplier": 1,
"catch_multiplier": 1,
"fast_eggs": False,
"mart_candy_stones": False,
"spoiler_log": False
},
"Default": {
"seed": None,
"wild_exclude_legendaries": False,
"wild_max_gen": 9,
"trainers": True,
"trainer_mode": "random",
"trainer_bst_pct": 10,
"trainer_strip_moves": True,
"trainer_legendaries": True,
"trainer_max_gen": 9,
"rival_consistent": True,
"trainer_remove_items": False,
"trainer_level_boost": 0,
"starters": True,
"starter_mode": "random",
"starter_custom": [],
"starter_legendaries": True,
"starter_max_gen": 9,
"starter_basic_only": False,
"starter_bst_min": 0,
"starter_bst_max": 999,
"trade_evos": False,
"full_tm_compat": False,
"random_abilities": False,
"shops": False,
"shop_keep_essentials": True,
"shop_keep_tm_shops": True,
"shop_allow_tms": False,
"shop_allow_master_ball": False,
"moves_levelup": False,
"moves_tms": False,
"moves_4_start": False,
"moves_starter_good": False,
"moves_starter_power": 50,
"moves_stab_pct": 0,
"moves_ban_gamebreaking": True,
"fastest_text": False,
"always_run": False,
"spoiler_log": False
},
"Easy Casual": {
"seed": None,
"wild_exclude_legendaries": False,
"wild_max_gen": 9,
"trainers": True,
"trainer_mode": "random",
"trainer_bst_pct": 10,
"trainer_strip_moves": True,
"trainer_legendaries": True,
"trainer_max_gen": 9,
"rival_consistent": True,
"trainer_remove_items": False,
"trainer_level_boost": 0,
"trainer_any_species": False,
"difficulty": "easy",
"boss_rush": False,
"gym_type_lock": False,
"rival_scaling": False,
"trainer_boss_natures": False,
"starters": True,
"starter_mode": "random",
"starter_custom": [],
"starter_legendaries": True,
"starter_max_gen": 9,
"starter_basic_only": False,
"starter_bst_min": 0,
"starter_bst_max": 999,
"trade_evos": False,
"full_tm_compat": False,
"random_abilities": False,
"shops": False,
"shop_keep_essentials": True,
"shop_keep_tm_shops": True,
"shop_allow_tms": False,
"shop_allow_master_ball": False,
"moves_levelup": False,
"moves_tms": False,
"moves_4_start": False,
"moves_starter_good": False,
"moves_starter_power": 50,
"moves_stab_pct": 0,
"moves_ban_gamebreaking": True,
"fastest_text": True,
"always_run": True,
"exp_multiplier": 2,
"catch_multiplier": 2,
"fast_eggs": True,
"mart_candy_stones": False,
"spoiler_log": False
},
"Hard": {
"seed": None,
"wild_exclude_legendaries": False,
"wild_max_gen": 9,
"trainers": True,
"trainer_mode": "random",
"trainer_bst_pct": 10,
"trainer_strip_moves": True,
"trainer_legendaries": True,
"trainer_max_gen": 9,
"rival_consistent": True,
"trainer_remove_items": False,
"trainer_level_boost": 0,
"trainer_any_species": False,
"difficulty": "hard",
"boss_rush": False,
"gym_type_lock": False,
"rival_scaling": True,
"trainer_boss_natures": False,
"starters": True,
"starter_mode": "random",
"starter_custom": [],
"starter_legendaries": True,
"starter_max_gen": 9,
"starter_basic_only": False,
"starter_bst_min": 0,
"starter_bst_max": 999,
"trade_evos": False,
"full_tm_compat": False,
"random_abilities": False,
"shops": False,
"shop_keep_essentials": True,
"shop_keep_tm_shops": True,
"shop_allow_tms": False,
"shop_allow_master_ball": False,
"moves_levelup": False,
"moves_tms": False,
"moves_4_start": False,
"moves_starter_good": False,
"moves_starter_power": 50,
"moves_stab_pct": 0,
"moves_ban_gamebreaking": True,
"fastest_text": False,
"always_run": False,
"exp_multiplier": 1,
"catch_multiplier": 1,
"fast_eggs": False,
"mart_candy_stones": False,
"spoiler_log": False
},
"Speedrun": {
"seed": None,
"wild_exclude_legendaries": False,
"wild_max_gen": 9,
"trainers": True,
"trainer_mode": "random",
"trainer_bst_pct": 10,
"trainer_strip_moves": True,
"trainer_legendaries": True,
"trainer_max_gen": 9,
"rival_consistent": True,
"trainer_remove_items": False,
"trainer_level_boost": 0,
"trainer_any_species": False,
"difficulty": "normal",
"boss_rush": False,
"gym_type_lock": False,
"rival_scaling": False,
"trainer_boss_natures": False,
"starters": True,
"starter_mode": "random",
"starter_custom": [],
"starter_legendaries": True,
"starter_max_gen": 9,
"starter_basic_only": False,
"starter_bst_min": 0,
"starter_bst_max": 999,
"trade_evos": True,
"full_tm_compat": False,
"random_abilities": False,
"shops": False,
"shop_keep_essentials": True,
"shop_keep_tm_shops": True,
"shop_allow_tms": False,
"shop_allow_master_ball": False,
"moves_levelup": False,
"moves_tms": False,
"moves_4_start": False,
"moves_starter_good": False,
"moves_starter_power": 50,
"moves_stab_pct": 0,
"moves_ban_gamebreaking": True,
"fastest_text": True,
"always_run": True,
"exp_multiplier": 3,
"catch_multiplier": 3,
"fast_eggs": True,
"mart_candy_stones": True,
"spoiler_log": False
}
}
