"""Detect the game and apply the true-random framework."""
import random, hashlib, os, json
from dataclasses import dataclass, field, asdict
from .romfs import Rom
from . import gen5, gen5bw1, gen4, qol, fielditems, statics

VERSION = '0.4.3'

@dataclass
class Options:
    seed: int | None = None
    # wild: the true-random 1/N hook is ALWAYS applied; these only filter the pool (default: no filter)
    wild_exclude_legendaries: bool = False
    wild_max_gen: int = 9
    # trainers
    trainers: bool = True
    trainer_mode: str = 'random'      # random | similar | type
    trainer_bst_pct: int = 10
    trainer_strip_moves: bool = True
    trainer_legendaries: bool = True
    trainer_max_gen: int = 9
    rival_consistent: bool = True
    trainer_remove_items: bool = False
    trainer_level_boost: int = 0      # percent (negative = easier)
    trainer_any_species: bool = False # any trainer may use any species (legendaries too), ignores the filters above
    difficulty: str = 'normal'        # easy | normal | hard | brutal
    boss_rush: bool = False           # gym leaders / E4 / Champion at max difficulty, everyone else easy
    gym_type_lock: bool = False       # randomized gym leader / E4 teams keep their specialty type
    rival_scaling: bool = False       # rival gets one more Pokemon per battle, up to 6
    trainer_boss_natures: bool = False  # Gen 4: good natures for boss Pokemon (IVs 30-31); always on with Brutal
    # starters
    starters: bool = True
    starter_mode: str = 'random'      # random | custom
    starter_custom: list = field(default_factory=list)   # 3 names or national dex numbers
    starter_legendaries: bool = True
    starter_max_gen: int = 9
    starter_basic_only: bool = False
    starter_bst_min: int = 0
    starter_bst_max: int = 999
    starter_draft: bool = False       # 6 choices (Pt/DP: hold L while the briefcase opens)
    starter_perfect_ivs: bool = False # all but HGSS
    # Pokemon data
    trade_evos: bool = False
    full_tm_compat: bool = False
    random_abilities: bool = False
    # shops
    shops: bool = False
    shop_keep_essentials: bool = True    # leave marts that sell Poke Balls / Potions unchanged
    shop_keep_tm_shops: bool = True
    shop_allow_tms: bool = False
    shop_allow_master_ball: bool = False
    # moves
    moves_levelup: bool = False
    moves_tms: bool = False
    moves_4_start: bool = False
    moves_starter_good: bool = False
    moves_starter_power: int = 50
    moves_stab_pct: int = 0           # % chance a picked move must share a type with the Pokemon
    moves_ban_gamebreaking: bool = True
    # QoL
    fastest_text: bool = False
    always_run: bool = False
    exp_multiplier: int = 1           # base EXP yields x N
    catch_multiplier: int = 1         # catch rates x N (max 255)
    fast_eggs: bool = False           # eggs hatch after 1 egg cycle
    mart_candy_stones: bool = False   # Rare Candy + evolution stones in Poke Marts (B2W2)
    random_stats: str = 'off'          # off / shuffle / random
    random_stats_pct: int = 20
    random_stats_keep_hp: bool = False
    random_types: bool = False
    random_tm_compat: bool = False
    random_evolutions: bool = False
    wild_held_items: bool = False
    static_pokemon: bool = False       # randomize fixed wild battles (legendary -> legendary)
    static_story: bool = False         # also the story legendaries
    field_items: bool = False          # shuffle item balls (TMs/HMs, key items, Master Ball kept)
    shiny_multiplier: int = 1          # shiny chance x N (threshold 8*N, max 255)
    battle_anims_off: bool = False     # new saves start with battle animations off (Gen 4)
    force_set_mode: bool = False       # Nuzlocke: battle style always Set (Gen 4)
    start_money: int = 0               # 0 = unchanged (Gen 4 only)
    spoiler_log: bool = False         # write <output>.log.txt (settings, seed, changes; starters only if revealed)

    @classmethod
    def from_dict(cls, d):
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})

GAMES = {
    'IRE': 'Pokemon Black 2', 'IRD': 'Pokemon White 2',
    'IRB': 'Pokemon Black', 'IRA': 'Pokemon White',
    'IPK': 'Pokemon HeartGold', 'IPG': 'Pokemon SoulSilver',
    'CPU': 'Pokemon Platinum', 'ADA': 'Pokemon Diamond', 'APA': 'Pokemon Pearl',
}
REGIONS = {'O': 'USA', 'E': 'USA', 'J': 'Japan', 'K': 'Korea', 'D': 'Germany', 'F': 'France', 'I': 'Italy',
           'S': 'Spain', 'P': 'Europe'}
STATUS = {  # family support status
    'B2W2': 'supported (tested on US Black 2 and Boundless Black 2 v1.0.9; White 2 not tested yet)',
    'BW': 'EXPERIMENTAL / UNTESTED (built from the BW1 decomp, never run on a real Black/White ROM yet)',
    'HGSS': 'EXPERIMENTAL: true-random wild hook, starters, trainers',
    'PT': 'EXPERIMENTAL: true-random wild hook, starters, trainers',
    'DP': 'EXPERIMENTAL: true-random wild hook, starters, trainers',
}
FAMILY = {'IRE': 'B2W2', 'IRD': 'B2W2', 'IRB': 'BW', 'IRA': 'BW', 'IPK': 'HGSS', 'IPG': 'HGSS', 'CPU': 'PT',
          'ADA': 'DP', 'APA': 'DP'}

def detect(rom):
    """Returns (description, handler or None, message)."""
    base = rom.code[:3]
    name = GAMES.get(base)
    region = REGIONS.get(rom.code[3:4], rom.code[3:4])
    desc = '%s [%s, %s, rev %d]' % (name or 'Unknown game "%s"' % rom.title, rom.code, region if name else '?', rom.version)
    fam = FAMILY.get(base)
    if fam in (None, 'B2W2'):
        try:
            h = gen5.Gen5B2W2(rom, lambda *a: None)
            if fam is None:
                desc = 'ROM hack based on Black 2/White 2 ("%s", code %s)' % (rom.title, rom.code)
                if rom.code == 'IMWE': desc = 'Boundless Black 2 (Black 2 hack, code IMWE)'
            return desc, h, h.describe()
        except Exception as ex:
            if fam == 'B2W2': return desc, None, 'Black 2/White 2 detected but the code did not match: %s' % ex
    if fam == 'BW':
        try:
            h = gen5bw1.Gen5BW1(rom, lambda *a: None)
            return desc, h, h.describe()
        except Exception as ex:
            return desc, None, 'Black/White detected but the code did not match: %s' % ex
    if fam in ('HGSS', 'PT', 'DP'):
        cls, nm = {'HGSS': (gen4.GenHGSS, 'HeartGold/SoulSilver'), 'PT': (gen4.GenPt, 'Platinum'),
                   'DP': (gen4.GenDP, 'Diamond/Pearl')}[fam]
        try:
            h = cls(rom, lambda *a: None)
            return desc, h, h.describe()
        except Exception as ex:
            return desc, None, '%s detected but the code did not match: %s' % (nm, ex)
    if fam: return desc, None, '%s family: %s' % (fam, STATUS[fam])
    return desc, None, 'unsupported game'

def randomize(data, opts, log=print):
    rom = Rom(data); del data
    desc, h, msg = detect(rom)
    log('Detected: ' + desc); log('  ' + msg)
    if h is None: raise RuntimeError('This game is not supported yet: ' + msg)
    if getattr(h, 'already_patched', False):
        raise RuntimeError('This ROM has already been randomized (the true-random hook is already in it). '
                           'Use the original, unrandomized ROM as the input instead.')
    h.log = log
    if getattr(h, 'untested', False):
        log('WARNING: support for this game is UNTESTED (static analysis only). Keep a backup and report problems.')
    seed = opts.seed if opts.seed is not None else random.SystemRandom().randrange(1 << 32)
    log('Seed: %d' % seed)
    R = lambda tag: random.Random('%d-%s' % (seed, tag))
    sp = h.sp
    unsup = getattr(h, 'unsupported', set())
    def skip(key, flag):
        if flag and key in unsup:
            m = '%s is not available for %s yet (skipped)' % (key.replace('_', ' '), h.family)
            summary['notes'].append(m); log('Note: ' + m); return True
        return False
    starters = list(getattr(h, 'ORIG_STARTERS', (495, 498, 501))); starter_names = []
    summary = {'game': desc, 'seed': seed, 'valid_species': len(sp.ids), 'notes': []}
    if getattr(h, 'untested', False): summary['notes'].append('UNTESTED game family: ' + h.family)
    if opts.starters and not skip('starters', True):
        if opts.starter_mode == 'custom':
            if len(opts.starter_custom) != 3: raise ValueError('pick exactly 3 custom starters')
            starters = []
            for s in opts.starter_custom:
                i = sp.by_name(str(s))
                if i is None: raise ValueError('unknown species for this game: %r' % s)
                starters.append(i)
        else:
            pool = h.pool(opts.starter_legendaries, opts.starter_max_gen)
            if opts.starter_basic_only:
                evo = h.evolution_targets(); pool = [i for i in pool if i not in evo]
            pool = [i for i in pool if opts.starter_bst_min <= sp.bst[i] <= opts.starter_bst_max]
            if len(pool) < 3: raise ValueError('starter filters leave fewer than 3 species')
            starters = R('starters').sample(pool, 3)
        if getattr(opts, 'starter_draft', False):
            if 'draft' in h.patch_starters.__code__.co_varnames:
                rest = [x for x in pool if x not in starters] if opts.starter_mode != 'custom' else \
                       [x for x in h.pool(opts.starter_legendaries, opts.starter_max_gen) if x not in starters]
                summary['notes'] += h.patch_starters(starters, R('draft').sample(rest, 3))
            else:
                log('Starter draft: not available for this game yet (normal 3 starters)')
                summary['notes'] += h.patch_starters(starters)
        else: summary['notes'] += h.patch_starters(starters)
        summary['starters_set'] = True
        if getattr(opts, 'starter_perfect_ivs', False):
            if getattr(h, 'patch_perfect_ivs', None): h.patch_perfect_ivs()
            else: log('Perfect starter IVs: not available for this game yet')
        starter_names = [sp.name.get(x, str(x)) for x in starters]
    if opts.trainers and not skip('trainers', True):
        h.randomize_trainers(R('trainers'), opts, starters)
    ids = [i for i in sp.ids if sp.gen(i) <= opts.wild_max_gen]
    excl = [i for i in ids if sp.legendary(i)] if opts.wild_exclude_legendaries and not skip('wild_exclude_legendaries', True) else []
    h.patch_wild(ids, excl)
    summary['wild_species'] = len(ids) - len(excl)
    if (opts.moves_levelup or opts.moves_tms or opts.moves_4_start or opts.moves_starter_good) and not skip('moves', True):
        h.randomize_moves(R('moves'), opts, starters if opts.starters else [])
    if opts.trade_evos and not skip('trade_evos', True): h.trade_evos_to_level()
    if opts.full_tm_compat and not skip('full_tm_compat', True): h.full_tm_compat()
    if opts.random_abilities and not skip('random_abilities', True): h.randomize_abilities(R('abilities'))
    if opts.shops and not skip('shops', True): h.randomize_shops(R('shops'), opts)
    summary['notes'] += qol.personal_tweaks(h, opts)
    if opts.mart_candy_stones and not skip('mart_candy_stones', True): qol.marts_candy_stones(h)
    summary['notes'] += qol.pokemon_data(h, opts, R('pokedata'))
    if opts.random_evolutions:
        summary['notes'] += qol.random_evolutions(h, R('evos'))
        nm = lambda x: sp.name.get(x, str(x))
        summary['evolutions'] = ['%s -> %s (was %s)' % (nm(a), nm(c), nm(b)) for a, b, c in getattr(h, 'evo_log', [])]
    if opts.random_tm_compat and not opts.full_tm_compat: summary['notes'] += qol.tm_compat(h, 'random', R('tmcompat'))
    fk = ('BW' if isinstance(h, gen5bw1.Gen5BW1) else 'B2W2' if isinstance(h, gen5.Gen5B2W2) else
          'PT' if isinstance(h, gen4.GenPt) else 'DP' if isinstance(h, gen4.GenDP) else 'HGSS')
    if opts.static_pokemon:
        if fk in statics.OPS: summary['statics'] = statics.randomize(h, fk, R('statics'), opts.static_story)
        else: summary['notes'].append('static Pokemon not available for %s yet' % h.family); log('Note: static Pokemon is not available for %s yet (skipped)' % h.family)
    if opts.field_items:
        if fk in fielditems.FILES:
            try: summary['notes'] += fielditems.randomize(h, fk, R('items'), 5 if fk in ('BW', 'B2W2') else 4)
            except Exception as ex: summary['notes'].append('item finder not applied: %s' % ex); log('Note: item finder not applied: %s' % ex)
        else: skip('field_items', True) if 'field_items' in unsup else (summary['notes'].append('field items is not available for %s yet' % h.family), log('Note: field items is not available for %s yet (skipped)' % h.family))
    if opts.shiny_multiplier > 1: summary['notes'] += qol.shiny_boost(h, opts.shiny_multiplier)
    if (opts.battle_anims_off or opts.force_set_mode) and not skip('battle_options', True):
        summary['notes'] += qol.battle_options(h, opts.battle_anims_off, opts.force_set_mode)
    if opts.start_money and not skip('start_money', True): summary['notes'] += qol.start_money(h, opts.start_money)
    if opts.fastest_text and not skip('fastest_text', True):
        try: h.patch_text()
        except Exception as ex:
            summary['notes'].append('fastest text not applied: %s' % ex); log('Note: fastest text not applied: %s' % ex)
    if opts.always_run and not skip('always_run', True):
        try: h.patch_always_run()
        except Exception as ex:
            summary['notes'].append('always-run not applied: %s' % ex); log('Note: always-run not applied: %s' % ex)
    for l in rom.log: log('  ' + l)
    return rom.d, summary, starter_names

def sha1(b): return hashlib.sha1(b).hexdigest()

# ---------------- settings code: every non-default setting + seed in one copy-pasteable string ----------------
import base64, zlib
CODE_PREFIX = 'NDSR1-'
def settings_code(opts):
    d = asdict(opts); base = asdict(Options())
    diff = {k: v for k, v in d.items() if base.get(k) != v}
    raw = zlib.compress(json.dumps(diff, separators=(',', ':'), sort_keys=True).encode(), 9)
    crc = zlib.crc32(raw) & 0xFFFF
    return CODE_PREFIX + base64.urlsafe_b64encode(raw + crc.to_bytes(2, 'little')).decode().rstrip('=')

def options_from_code(code):
    code = ''.join(code.split())
    if not code.startswith(CODE_PREFIX): raise ValueError('not a settings code (it should start with %s)' % CODE_PREFIX)
    b = code[len(CODE_PREFIX):]; b += '=' * (-len(b) % 4)
    try: blob = base64.urlsafe_b64decode(b)
    except Exception: raise ValueError('settings code is damaged (bad characters)')
    raw, crc = blob[:-2], int.from_bytes(blob[-2:], 'little')
    if zlib.crc32(raw) & 0xFFFF != crc: raise ValueError('settings code is damaged (checksum mismatch)')
    d = json.loads(zlib.decompress(raw)); base = asdict(Options()); base.update(d)
    return Options.from_dict(base)
