"""Bridges PokeHub's simple checkboxes to the real BDSP randomizer (bdsprand) and NDS randomizer (ndsrand) engines."""
import os, random

SIMPLE = [("starters", "Starter Pokemon", "Pick random starters"),
          ("wild", "Wild Pokemon", "Every wild battle is a surprise"),
          ("trainers", "Trainer teams", "Gym Leaders, rivals and trainers get new teams"),
          ("moves", "Level-up moves", "Pokemon learn different moves"),
          ("items", "Shops & items", "Shuffle Poke Mart stock and items on the ground"),
          ("abilities", "Abilities", "Random abilities (game-breaking ones banned)"),
          ("types", "Types", "Random Pokemon types"),
          ("tms", "TM compatibility", "Random which Pokemon can learn each TM"),
          ("speed", "Quality of life", "BDSP: 60 FPS  |  DS: fastest text + always run")]
DEFAULT_SIMPLE = {"starters": True, "wild": True, "trainers": True, "moves": False, "items": False, "abilities": False,
                  "types": False, "tms": False, "speed": True}
DIFFICULTIES = ["easy", "normal", "hard", "brutal"]
BDSP_REQUIRED = ("masterdatas", "personal_masterdatas", "ev_script")


def random_seed():
    return random.SystemRandom().randrange(1, 10 ** 9)


def _simple(s):
    d = dict(DEFAULT_SIMPLE); d.update(s or {}); return d


def bdsp_options(simple, seed, difficulty="normal"):
    from bdsprand.options import Options
    s = _simple(simple); o = Options(); o.seed = int(seed)
    o.starters = s["starters"]; o.wild_true_random = o.wild_tables = s["wild"]; o.trainers = s["trainers"]
    o.moves_levelup = s["moves"]; o.shops = o.floor_items = s["items"]; o.random_abilities = s["abilities"]
    o.random_types = s["types"]; o.tm_compat = "random" if s["tms"] else "off"; o.fps60 = s["speed"]
    o.apply_difficulty(difficulty)
    return o.normalized()


def nds_options(simple, seed, difficulty="normal"):
    from ndsrand import core
    s = _simple(simple); d = core.asdict(core.Options())
    d.update(seed=int(seed), starters=s["starters"], trainers=s["trainers"], moves_levelup=s["moves"], shops=s["items"],
             field_items=s["items"], random_abilities=s["abilities"], random_types=s["types"], random_tm_compat=s["tms"],
             fastest_text=s["speed"], always_run=s["speed"], difficulty=difficulty, spoiler_log=True)
    return core.Options.from_dict(d)


def check_bdsp_dump(folder):
    """(found_dict, missing_required) for a RomFS/ExeFS dump folder."""
    from bdsprand.detect import detect
    if not folder or not os.path.isdir(folder): return {}, list(BDSP_REQUIRED)
    f = detect([folder], scan_encount=False)
    return f, [k for k in BDSP_REQUIRED if k not in f]


def run_bdsp(dump_folder, simple, seed, ryujinx_dir, difficulty="normal", progress=print):
    """Randomize Brilliant Diamond straight into <Ryujinx>/mods/contents/0100000011d90000/BDSP_Randomizer."""
    from bdsprand.randomizer import randomize
    found, missing = check_bdsp_dump(dump_folder)
    if missing: raise FileNotFoundError("Your game dump is missing: " + ", ".join(missing) + ". In Ryujinx right-click Brilliant Diamond > Extract Data > RomFS (and ExeFS).")
    o = bdsp_options(simple, seed, difficulty)
    mod, written = randomize([dump_folder], o, ryujinx=True, ryujinx_path=ryujinx_dir, progress=progress)
    return mod, o.code()


def nds_output_path(rom, seed, out_dir=None):
    stem = os.path.splitext(os.path.basename(rom))[0]
    return os.path.join(out_dir or os.path.dirname(os.path.abspath(rom)), f"{stem} [Random {seed}].nds")


def run_nds(rom, simple, seed, difficulty="normal", out_dir=None, log=print):
    """Randomize a .nds ROM; the new ROM is saved next to the original (original is never touched)."""
    from ndsrand.cli import run
    from ndsrand import core
    out = nds_output_path(rom, seed, out_dir)
    o = nds_options(simple, seed, difficulty)
    run(o, rom, out, log=log)
    return out, core.settings_code(o)


def share_text(system, seed, simple, difficulty):
    on = [k for k, *_ in SIMPLE if _simple(simple).get(k)]
    return f"PokeHub seed {seed} | {system} | {difficulty} | " + ",".join(on)


def parse_share_text(text):
    """Inverse of share_text -> (seed, simple, difficulty) or None."""
    try:
        parts = [p.strip() for p in text.split("|")]
        seed = int(parts[0].split()[-1]); diff = parts[2].lower(); on = set(parts[3].split(","))
        return seed, {k: k in on for k, *_ in SIMPLE}, diff if diff in DIFFICULTIES else "normal"
    except (ValueError, IndexError):
        return None
