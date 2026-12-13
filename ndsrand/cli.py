import argparse, sys, json, os
from . import core
from .romfs import Rom

def add_args(p):
    p.add_argument('-i', '--input', required=True, help='input .nds')
    p.add_argument('-o', '--output', help='output .nds (default: <input>_random.nds)')
    p.add_argument('--info', action='store_true', help='only detect the game and exit')
    p.add_argument('--preset', help='load settings from a preset .json (saved by the app)')
    p.add_argument('--save-preset', help='write the final settings to this .json and continue')
    p.add_argument('--seed', type=lambda s: int(s, 0))
    p.add_argument('--set', action='append', default=[], metavar='KEY=VALUE',
                   help='set any option, e.g. --set trainer_level_boost=20 (see a saved preset for all keys)')
    p.add_argument('--wild-exclude-legendaries', action='store_true'); p.add_argument('--wild-max-gen', type=int)
    p.add_argument('--no-trainers', action='store_true')
    p.add_argument('--trainer-mode', choices=['random', 'similar', 'type'])
    p.add_argument('--trainer-bst-pct', type=int)
    p.add_argument('--keep-trainer-moves', action='store_true')
    p.add_argument('--no-trainer-legendaries', action='store_true'); p.add_argument('--trainer-max-gen', type=int)
    p.add_argument('--no-rival-consistent', action='store_true')
    p.add_argument('--trainer-remove-items', action='store_true'); p.add_argument('--trainer-level-boost', type=int)
    p.add_argument('--no-starters', action='store_true')
    p.add_argument('--starters', nargs=3, metavar='NAME', help='pick the 3 starters (names or dex numbers)')
    p.add_argument('--no-starter-legendaries', action='store_true'); p.add_argument('--starter-max-gen', type=int)
    p.add_argument('--starter-basic-only', action='store_true')
    p.add_argument('--starter-bst-min', type=int); p.add_argument('--starter-bst-max', type=int)
    p.add_argument('--trade-evos', action='store_true'); p.add_argument('--full-tm-compat', action='store_true')
    p.add_argument('--random-abilities', action='store_true')
    p.add_argument('--fastest-text', action='store_true')
    p.add_argument('--shops', action='store_true', help='randomize shops (other shop settings via --set shop_...)')
    p.add_argument('--random-moves', action='store_true', help='randomize level-up movesets')
    p.add_argument('--random-tms', action='store_true', help='randomize the moves TMs teach')
    p.add_argument('--four-moves', action='store_true', help='every Pokemon knows 4 moves from Lv 1')
    p.add_argument('--starter-good-move', type=int, nargs='?', const=50, metavar='POWER',
                   help='starters get a damaging move of at least POWER (default 50) by Lv 5')
    p.add_argument('--stab-pct', type=int, help='%% chance each random move shares a type with the Pokemon')
    p.add_argument('--always-run', action='store_true', help='run without the Running Shoes')
    p.add_argument('--difficulty', choices=['easy', 'normal', 'hard', 'brutal'])
    p.add_argument('--boss-rush', action='store_true', help='bosses at Brutal, other trainers at Easy')
    p.add_argument('--gym-type-lock', action='store_true'); p.add_argument('--rival-scaling', action='store_true')
    p.add_argument('--any-species', action='store_true', help='any trainer may use any species (legendaries too)')
    p.add_argument('--boss-natures', action='store_true', help='Gen 4: good natures for boss Pokemon')
    p.add_argument('--exp', type=int, metavar='N', help='EXP multiplier'); p.add_argument('--catch', type=int, metavar='N', help='catch rate multiplier')
    p.add_argument('--shiny', type=int, metavar='N', help='shiny chance multiplier (max 32)')
    p.add_argument('--money', type=int, metavar='N', help='starting money for a new game (Gen 4)')
    p.add_argument('--stats', choices=['off', 'shuffle', 'random'], help='base stats: shuffle or random (+/- --stats-pct)')
    p.add_argument('--stats-pct', type=int); p.add_argument('--random-types', action='store_true')
    p.add_argument('--wild-held-items', action='store_true'); p.add_argument('--random-tm-compat', action='store_true')
    p.add_argument('--random-evolutions', action='store_true')
    p.add_argument('--anims-off', action='store_true', help='Gen 4: new saves start with battle animations off')
    p.add_argument('--set-mode', action='store_true', help='Gen 4: battle style always Set')
    p.add_argument('--statics', action='store_true', help='randomize fixed wild battles (legendary -> legendary)')
    p.add_argument('--statics-story', action='store_true', help='also the story legendaries')
    p.add_argument('--field-items', action='store_true', help='shuffle item ball contents (TMs/HMs/key items kept)')
    p.add_argument('--fast-eggs', action='store_true'); p.add_argument('--mart-candy-stones', action='store_true')
    p.add_argument('--code', help='load every setting (and the seed) from a settings code (NDSR1-...)')
    p.add_argument('--log', action='store_true', help='write a spoiler log next to the output')
    p.add_argument('--reveal-starters', action='store_true')

def _coerce(v, cur):
    if isinstance(cur, bool): return v.lower() in ('1', 'true', 'yes', 'on')
    if isinstance(cur, int) or cur is None:
        try: return int(v, 0)
        except ValueError: return v
    if isinstance(cur, list): return [x for x in v.split(',') if x]
    return v

def opts_from_args(a):
    d = core.asdict(core.options_from_code(a.code)) if a.code else core.asdict(core.Options())
    if a.preset:
        with open(a.preset, encoding='utf-8') as f: d.update(json.load(f))
    for kv in a.set:
        k, _, v = kv.partition('=')
        if k not in d: raise SystemExit('unknown option: %s' % k)
        d[k] = _coerce(v, d[k])
    flags = {'wild_exclude_legendaries': a.wild_exclude_legendaries, 'trainer_remove_items': a.trainer_remove_items,
             'starter_basic_only': a.starter_basic_only, 'trade_evos': a.trade_evos, 'full_tm_compat': a.full_tm_compat,
             'random_abilities': a.random_abilities, 'shops': a.shops, 'fastest_text': a.fastest_text,
             'moves_levelup': a.random_moves, 'moves_tms': a.random_tms, 'moves_4_start': a.four_moves,
             'always_run': a.always_run, 'spoiler_log': a.log, 'boss_rush': a.boss_rush, 'gym_type_lock': a.gym_type_lock,
             'rival_scaling': a.rival_scaling, 'trainer_any_species': a.any_species, 'trainer_boss_natures': a.boss_natures,
             'fast_eggs': a.fast_eggs, 'field_items': a.field_items, 'static_pokemon': a.statics, 'static_story': a.statics_story, 'battle_anims_off': a.anims_off, 'force_set_mode': a.set_mode, 'random_types': a.random_types, 'wild_held_items': a.wild_held_items, 'random_tm_compat': a.random_tm_compat, 'random_evolutions': a.random_evolutions, 'mart_candy_stones': a.mart_candy_stones}
    for k, v in flags.items():
        if v: d[k] = True
    for k, v in {'trainers': a.no_trainers, 'trainer_strip_moves': a.keep_trainer_moves, 'trainer_legendaries': a.no_trainer_legendaries,
                 'rival_consistent': a.no_rival_consistent, 'starters': a.no_starters, 'starter_legendaries': a.no_starter_legendaries}.items():
        if v: d[k] = False
    for k in ('seed', 'wild_max_gen', 'trainer_mode', 'trainer_bst_pct', 'trainer_max_gen', 'trainer_level_boost',
              'starter_max_gen', 'starter_bst_min', 'starter_bst_max'):
        v = getattr(a, k)
        if v is not None: d[k] = v
    if a.starter_good_move is not None: d['moves_starter_good'] = True; d['moves_starter_power'] = a.starter_good_move
    if a.stab_pct is not None: d['moves_stab_pct'] = a.stab_pct
    if a.difficulty: d['difficulty'] = a.difficulty
    if a.exp is not None: d['exp_multiplier'] = a.exp
    if a.catch is not None: d['catch_multiplier'] = a.catch
    if a.stats: d['random_stats'] = a.stats
    if a.stats_pct is not None: d['random_stats_pct'] = a.stats_pct
    if a.shiny is not None: d['shiny_multiplier'] = a.shiny
    if a.money is not None: d['start_money'] = a.money
    if a.starters: d['starter_mode'] = 'custom'; d['starter_custom'] = list(a.starters)
    o = core.Options.from_dict(d)
    if a.save_preset:
        with open(a.save_preset, 'w', encoding='utf-8') as f: json.dump(core.asdict(o), f, indent=1)
    return o

def run(opts, inp, out, reveal=False, log=print):
    with open(inp, 'rb') as fh: data = fh.read()
    in_sha = core.sha1(data)
    lines = []
    def tee(m): lines.append(str(m)); log(m)
    res, summary, names = core.randomize(data, opts, tee); del data
    with open(out, 'wb') as f: f.write(res)
    log('Saved %s (%d bytes, SHA1 %s)' % (out, len(res), core.sha1(res)))
    if names: log('Starters: ' + (', '.join(names) if reveal else 'hidden (surprise!)'))
    if not opts.spoiler_log: return summary
    with open(out + '.log.txt', 'w', encoding='utf-8') as f:
        f.write('NDS True Random Randomizer v%s - spoiler log\n%s\n' % (core.VERSION, '=' * 50))
        f.write('Game: %s\nSeed: %s\nSettings code: %s\n' % (summary.get('game'), summary['seed'],
                core.settings_code(core.Options.from_dict({**core.asdict(opts), 'seed': summary['seed']}))))
        f.write('Input SHA1: %s\nOutput SHA1: %s\n\n' % (in_sha, core.sha1(res)))
        if reveal and names: f.write('Starters: %s\n\n' % ', '.join(names))
        f.write('What was changed\n----------------\n')
        for m in lines:
            if not (names and not reveal and m.startswith('Starters: ') and any(n in m for n in names)): f.write(m + '\n')
        if summary.get('statics'):
            f.write('\nStatic encounters\n-----------------\n' + '\n'.join(summary['statics']) + '\n')
        if summary.get('evolutions'):
            f.write('\nEvolutions\n----------\n' + '\n'.join(summary['evolutions']) + '\n')
        f.write('\nAll settings (JSON)\n-------------------\n')
        info = dict(summary); info.pop('evolutions', None); info.pop('statics', None); info['options'] = core.asdict(opts); info['options']['seed'] = summary['seed']
        info['tool_version'] = core.VERSION; info['input_sha1'] = in_sha; info['output_sha1'] = core.sha1(res)
        if reveal and names: info['starters'] = names
        json.dump(info, f, indent=1)
    log('Spoiler log: %s.log.txt' % out)
    return summary

def main(argv=None):
    p = argparse.ArgumentParser(prog='ndsrandomizer', description='True-random Pokemon NDS randomizer')
    add_args(p); a = p.parse_args(argv)
    if a.info:
        r = Rom(open(a.input, 'rb').read()); d, h, m = core.detect(r); print(d); print(' ', m); return 0
    out = a.output or os.path.splitext(a.input)[0] + '_random.nds'
    try:
        run(opts_from_args(a), a.input, out, a.reveal_starters)
    except Exception as ex:
        print('ERROR:', ex); return 1
    return 0
