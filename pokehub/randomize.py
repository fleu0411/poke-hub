"""Every real option of the BDSP, NDS and GBA randomizer engines, presets, supported-games lists and share codes."""
import base64, json, os, random, zlib
from . import option_meta as M, gba as G

PLATFORMS = {"switch": "Switch - Brilliant Diamond", "ds": "DS - Gen 4 / Gen 5", "gba": "GBA - Gen 3"}
GROUPS = M.GROUPS
SUPPORTED = {
    "switch": [("Pokemon Brilliant Diamond (v1.0.0 ExeFS build)", "supported"),
               ("Shining Pearl", "not supported yet")],
    "ds": [("Pokemon Black 2 (US) and Boundless Black 2", "tested"), ("Pokemon White 2", "supported, not tested yet"),
           ("Pokemon Black / White", "experimental"), ("Pokemon HeartGold / SoulSilver", "experimental"),
           ("Pokemon Platinum", "experimental"), ("Pokemon Diamond / Pearl", "experimental")],
    "gba": [(n, "new - tables found by verified signatures, not play-tested yet") for n in G.SUPPORTED.values()],
}
BDSP_REQUIRED = ("masterdatas", "personal_masterdatas", "ev_script")


def options_meta(platform):
    """[{key, type, label, help, group, choices}] for every real engine option."""
    if platform == "switch": return M.OPTIONS["bdsp"]
    if platform == "ds": return M.OPTIONS["nds"]
    return [dict(key=k, type=t, label=l, help=h, group=g, choices=c) for k, t, _d, l, h, g, c in G.OPTIONS]


def defaults(platform):
    if platform == "switch":
        from bdsprand.options import Options
        d = Options().to_dict()
    elif platform == "ds":
        from ndsrand import core
        d = core.asdict(core.Options())
    else: d = dict(G.DEFAULTS)
    d.pop("seed", None); return d


def presets(platform):
    if platform == "switch":
        from bdsprand.options import PRESETS, preset
        return {n: {k: v for k, v in preset(n).to_dict().items() if k != "seed"} for n in PRESETS}
    if platform == "ds": return {n: {k: v for k, v in d.items() if k != "seed"} for n, d in M.NDS_PRESETS.items()}
    return {n: {**G.DEFAULTS, **d} for n, d in G.PRESETS.items()}


def random_seed(): return random.SystemRandom().randrange(1, 10 ** 9)


def bdsp_options(opts, seed):
    from bdsprand.options import Options
    d = {**defaults("switch"), **(opts or {})}; d["seed"] = int(seed)
    return Options.from_dict(d)


def nds_options(opts, seed):
    from ndsrand import core
    d = {**defaults("ds"), **(opts or {})}; d["seed"] = int(seed)
    if isinstance(d.get("starter_custom"), str): d["starter_custom"] = [x.strip() for x in d["starter_custom"].split(",") if x.strip()]
    return core.Options.from_dict(d)


def check_bdsp_dump(folder):
    from bdsprand.detect import detect
    if not folder or not os.path.isdir(folder): return {}, list(BDSP_REQUIRED)
    f = detect([folder], scan_encount=False)
    return f, [k for k in BDSP_REQUIRED if k not in f]


def run_bdsp(dump_folder, opts, seed, ryujinx_dir, progress=print):
    from bdsprand.randomizer import randomize
    found, missing = check_bdsp_dump(dump_folder)
    if missing: raise FileNotFoundError("Your game dump is missing: " + ", ".join(missing) + ". In Ryujinx right-click Brilliant Diamond > Extract Data > RomFS (and ExeFS).")
    o = bdsp_options(opts, seed)
    mod, _written = randomize([dump_folder], o, ryujinx=True, ryujinx_path=ryujinx_dir, progress=progress)
    return mod, o.code()


def nds_output_path(rom, seed, out_dir=None):
    stem = os.path.splitext(os.path.basename(rom))[0]
    return os.path.join(out_dir or os.path.dirname(os.path.abspath(rom)), f"{stem} [Random {seed}].nds")


def run_nds(rom, opts, seed, out_dir=None, log=print):
    from ndsrand.cli import run
    from ndsrand import core
    out = nds_output_path(rom, seed, out_dir); o = nds_options(opts, seed)
    run(o, rom, out, log=log)
    return out, core.settings_code(o)


def run_gba(rom, opts, seed, out_dir=None, log=print):
    out, _s = G.run(rom, {**G.DEFAULTS, **(opts or {}), "seed": int(seed)}, out_dir, log)
    return out, share_code("gba", seed, opts)


def share_code(platform, seed, opts):
    """One copy-paste code with platform + seed + every option (PHR1-...)."""
    raw = zlib.compress(json.dumps({"p": platform, "s": int(seed), "o": opts or {}}, sort_keys=True, separators=(",", ":")).encode(), 9)
    return "PHR1-" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def parse_share_code(code):
    """(platform, seed, options) or None. Also accepts the engines' own BDSR1- / NDSR1- codes."""
    code = (code or "").strip()
    try:
        if code.startswith("PHR1-"):
            b = code[5:]; d = json.loads(zlib.decompress(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4))))
            return d["p"], int(d["s"]), d["o"]
        if code.startswith("BDSR1-"):
            from bdsprand.options import Options
            d = Options.from_code(code).to_dict(); s = d.pop("seed"); return "switch", s, d
        if code.startswith("NDSR1-"):
            from ndsrand import core
            d = core.asdict(core.options_from_code(code)); s = d.pop("seed"); return "ds", s, d
    except Exception:
        return None
    return None
