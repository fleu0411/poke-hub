"""Core randomizer: reads the Brilliant Diamond 1.0.0 bundles, applies the selected options, writes a Ryujinx/Atmosphere mod."""
import os, random, shutil, struct
from . import constants as C
from .bundles import Bundle
from .detect import detect, romfs_relpath
from .exefs import Nso, PatchSet, GAME_SPEEDS
from .options import Options
from . import difficulty as D
from .species import LEGENDARY, name, gen_of

STORY_LEGENDS = {480, 481, 482, 483, 484, 487}
TYPE_NAMES = ["Normal", "Fighting", "Flying", "Poison", "Ground", "Rock", "Bug", "Ghost", "Steel",
              "Fire", "Water", "Grass", "Electric", "Psychic", "Ice", "Dragon", "Dark", "Fairy"]

def f2i(v): return struct.unpack("<i", struct.pack("<f", float(v)))[0]
def i2f(v): return struct.unpack("<f", struct.pack("<i", v))[0]

class Log:
    def __init__(self): self.sections = {}
    def add(self, sec, line): self.sections.setdefault(sec, []).append(line)
    def text(self, header):
        out = [header, ""]
        for sec, lines in self.sections.items():
            out += [f"== {sec} ==", *lines, ""]
        return "\n".join(out)

class Randomizer:
    def __init__(self, files, opts: Options, progress=print):
        self.files, self.o, self.say = files, opts, progress
        self.log = Log()
        missing = [k for k in ("masterdatas", "personal_masterdatas", "ev_script") if k not in files]
        if missing:
            raise FileNotFoundError("missing RomFS file(s): " + ", ".join(f"{k} ({C.ROMFS_PATHS[k].split('AssetAssistant/')[1]})" for k in missing)
                                    + ". Pick the folder that contains your extracted RomFS (every randomized feature, including floor items, reads these files).")
        self.md = Bundle(files["masterdatas"])
        self.pm = Bundle(files["personal_masterdatas"])
        self.ev = Bundle(files["ev_script"])
        self.P = self.pm.get("PersonalTable")["Personal"]
        self.E = self.pm.get("EvolveTable")["Evolve"]
        self.L = self.pm.get("WazaOboeTable")["WazaOboe"]
        self.W = self.pm.get("WazaTable")["Waza"]
        self.starters = list(C.STARTERS)
        self.patches = None

    def rng(self, tag):
        return random.Random(f"{self.o.seed}:{tag}")

    # ---------- species helpers ----------
    def bst(self, s):
        p = self.P[s]
        return sum(p[k] for k in ("basic_hp", "basic_atk", "basic_def", "basic_agi", "basic_spatk", "basic_spdef"))

    def evos(self, s):
        ar = self.E[s]["ar"] if s < len(self.E) else []
        return [ar[i + 2] for i in range(0, len(ar), 5) if 0 < ar[i + 2] <= C.MAX_SPECIES]

    def pool(self, legendaries=True, max_gen=4):
        return [s for s in range(1, C.MAX_SPECIES + 1)
                if self.P[s]["valid_flag"] and gen_of(s) <= max_gen and (legendaries or s not in LEGENDARY)]

    def basics(self):
        targets = {t for s in range(1, C.MAX_SPECIES + 1) for t in self.evos(s)}
        return {s for s in range(1, C.MAX_SPECIES + 1) if s not in targets}

    def similar(self, r, s, pool):
        b = self.bst(s)
        for pct in (0.1, 0.2, 0.35, 1.0):
            c = [x for x in pool if abs(self.bst(x) - b) <= b * pct]
            if c:
                return r.choice(c)
        return r.choice(pool)

    def evolve_fully(self, r, s):
        seen = set()
        while self.evos(s) and s not in seen:
            seen.add(s); s = r.choice(self.evos(s))
        return s

    def line_stage(self, root, stage, r):
        s = root
        for _ in range(stage):
            e = self.evos(s)
            if not e: break
            s = r.choice(e)
        return s

    # ---------- modules ----------
    def do_pokemon(self):
        o, P = self.o, self.P
        rows = [p for p in P if p["valid_flag"] and 0 < p["monsno"] <= C.MAX_SPECIES]
        if o.random_abilities:
            r = self.rng("abilities")
            pool = sorted({p[k] for p in rows for k in ("tokusei1", "tokusei2", "tokusei3") if p[k] > 0})
            if o.ability_ban_bad:
                pool = [a for a in pool if a not in C.ABILITY_BAN]
            for p in rows:
                a1 = r.choice(pool); a2 = a1 if p["tokusei2"] == p["tokusei1"] else r.choice(pool); a3 = r.choice(pool)
                p["tokusei1"], p["tokusei2"], p["tokusei3"] = a1, a2, a3
            self.log.add("Pokemon", f"Abilities randomized ({len(pool)} abilities in pool, banned {sorted(C.ABILITY_BAN) if o.ability_ban_bad else []})")
        if o.random_types:
            r = self.rng("types")
            for p in rows:
                t1 = r.randrange(18)
                t2 = t1 if p["type1"] == p["type2"] else r.choice([t for t in range(18) if t != t1])
                p["type1"], p["type2"] = t1, t2
            for s in range(1, C.MAX_SPECIES + 1):
                p = P[s]; t = TYPE_NAMES[p["type1"]] + ("" if p["type1"] == p["type2"] else "/" + TYPE_NAMES[p["type2"]])
                self.log.add("Types", f"{name(s)}: {t}")
        keys = ("basic_hp", "basic_atk", "basic_def", "basic_agi", "basic_spatk", "basic_spdef")
        if o.stats_mode in ("shuffle", "randomize"):
            r = self.rng("stats")
            for p in rows:
                v = [p[k] for k in keys]; total = sum(v)
                if o.stats_mode == "shuffle":
                    if p["monsno"] == 292:   # Shedinja keeps its 1 HP
                        continue
                    r.shuffle(v)
                else:
                    v = [max(1, x * (1 + r.uniform(-o.stats_pct, o.stats_pct) / 100)) for x in v]
                    scale = total / sum(v); v = [max(1, min(255, round(x * scale))) for x in v]
                for k, x in zip(keys, v): p[k] = int(x)
            self.log.add("Pokemon", f"Base stats: {o.stats_mode} (BST kept)")
        if o.catch_mult > 1 or o.catch_min > 0:
            for p in rows:
                p["get_rate"] = max(min(255, p["get_rate"] * o.catch_mult), min(255, o.catch_min))
            self.log.add("Pokemon", f"Catch rates x{o.catch_mult}, minimum {o.catch_min}")
        if o.exp_mult > 1:
            for p in rows:
                p["give_exp"] = min(65535, p["give_exp"] * o.exp_mult)
            self.log.add("Pokemon", f"EXP yield (give_exp) x{o.exp_mult}")
        self.pm.mark("PersonalTable")

    def do_evolutions(self):
        o = self.o
        r = self.rng("evos")
        pool = self.pool(False, 4)
        for s in range(len(self.E)):
            ar = self.E[s]["ar"]
            for i in range(0, len(ar), 5):
                m, prm, tgt = ar[i], ar[i + 1], ar[i + 2]
                if o.trade_evos and m in (C.EVO_TRADE, C.EVO_TRADE_SHELMET):
                    ar[i], ar[i + 1], ar[i + 4] = C.EVO_LEVELUP, 0, C.TRADE_EVO_LEVEL
                    self.log.add("Evolutions", f"{name(s)} -> {name(tgt)}: trade -> level {C.TRADE_EVO_LEVEL}")
                elif o.trade_evos and m == C.EVO_TRADE_ITEM:
                    ar[i] = C.EVO_ITEM
                    self.log.add("Evolutions", f"{name(s)} -> {name(tgt)}: trade holding item {prm} -> use item {prm}")
                if o.random_evos and 0 < s <= C.MAX_SPECIES and 0 < tgt <= C.MAX_SPECIES:
                    new = self.similar(r, tgt, [x for x in pool if x != s])
                    ar[i + 2], ar[i + 3] = new, 0
                    self.log.add("Evolutions", f"{name(s)} now evolves into {name(new)} (was {name(tgt)})")
        self.pm.mark("EvolveTable")

    def do_moves(self):
        o = self.o
        valid = [w["wazaNo"] for w in self.W if w["isValid"] and w["wazaNo"] not in (0, 165)]
        bytype = {}
        for w in self.W:
            if w["wazaNo"] in valid: bytype.setdefault(w["type"], []).append(w["wazaNo"])
        if o.moves_levelup:
            r = self.rng("learnsets")
            for row in self.L:
                s = row["id"]
                if s >= len(self.P) or not row["ar"]: continue
                p = self.P[s]; types = {p["type1"], p["type2"]}
                ar, used = row["ar"], set()
                for i in range(1, len(ar), 2):
                    for _ in range(20):
                        pool = [m for t in types for m in bytype.get(t, [])] if r.randrange(100) < o.moves_stab_pct else valid
                        m = r.choice(pool or valid)
                        if m not in used: break
                    ar[i] = m; used.add(m)
            self.log.add("Moves", f"Level-up learnsets randomized ({len(valid)} moves, {o.moves_stab_pct}% same-type)")
        if o.moves_4_start:
            r = self.rng("start4")
            for row in self.L:
                ar = row["ar"]
                if not ar: continue
                lvl1 = sum(1 for i in range(0, len(ar), 2) if ar[i] <= 1)
                have = {ar[i] for i in range(1, len(ar), 2)}
                extra = []
                while lvl1 + len(extra) // 2 < 4:
                    m = r.choice(valid)
                    if m not in have: have.add(m); extra += [1, m]
                row["ar"] = extra + ar
            self.log.add("Moves", "Every Pokemon knows 4 moves at level 1")
        if o.moves_levelup or o.moves_4_start:
            self.pm.mark("WazaOboeTable")
        if o.tm_compat != "off":
            r = self.rng("tms")
            for p in self.P:
                if not p["valid_flag"]: continue
                bits = [(p[f"machine{k // 32 + 1}"] >> (k % 32)) & 1 for k in range(100)]
                if o.tm_compat == "full":
                    new = set(range(100))
                else:
                    new = set(r.sample(range(100), sum(bits)))
                for word in range(4):
                    v = p[f"machine{word + 1}"] & 0xFFFFFFFF
                    for b in range(32):
                        k = word * 32 + b
                        if k < 100:
                            v = (v | (1 << b)) if k in new else (v & ~(1 << b))
                    p[f"machine{word + 1}"] = v
            self.pm.mark("PersonalTable")
            self.log.add("Moves", f"TM compatibility: {o.tm_compat} (TM01-TM100; HMs unchanged)")

    def default_moves(self, s, lvl):
        ar = self.L[s]["ar"] if s < len(self.L) else []
        ms = [ar[i + 1] for i in range(0, len(ar), 2) if ar[i] <= lvl]
        out = []
        for m in reversed(ms):
            if m not in out: out.append(m)
            if len(out) == 4: break
        return (out + [0, 0, 0, 0])[:4]

    def do_starters(self):
        o = self.o
        r = self.rng("starters")
        if o.starter_mode == "custom" and o.starter_custom.strip():
            vals = [int(x) for x in o.starter_custom.replace(" ", "").split(",") if x]
            if len(vals) != 3 or not all(1 <= v <= C.MAX_SPECIES for v in vals):
                raise ValueError("custom starters must be three dex numbers 1-493")
            self.starters = vals
        else:
            pool = self.pool(o.starter_legendaries, 4)
            if o.starter_basic_only:
                b = self.basics(); pool = [s for s in pool if s in b]
            self.starters = r.sample(pool, 3)
        self.log.add("Starters", "Turtwig slot -> {}, Chimchar slot -> {}, Piplup slot -> {}".format(*map(name, self.starters)))

    def starter_map(self, s, r):
        for old, new in zip(C.STARTERS, self.starters):
            if old <= s <= old + 2:
                return self.line_stage(new, s - old, r)
        return None

    def _slot(self, tp, n):
        return {k: tp[f"P{n}{k}"] for k in D.SLOT_KEYS}

    def _team(self, tp):
        return [self._slot(tp, n) for n in range(1, 7) if tp[f"P{n}MonsNo"] > 0]

    def _rival_stages(self, td, tp, types):
        """{trainer index: stage} - the rival's battles ordered by level (the three starter variants of one battle share a stage)."""
        groups = {}
        for i, (d, p) in enumerate(zip(td, tp)):
            if C.RIVAL_LABEL_KEY not in types.get(d["TypeID"], "").upper(): continue
            lv = tuple(s["Level"] for s in self._team(p))
            if lv: groups.setdefault(lv, []).append(i)
        order = sorted(groups, key=lambda lv: (max(lv), min(groups[lv])))
        return {i: stage for stage, lv in enumerate(order) for i in groups[lv]}

    def _difficulty_step(self, idx, d, p, is_boss, prof, pool, stage, tag):
        """Team size, IVs / EVs, natures, held items, battle items and AI for one trainer (all fields verified against TrainerTable)."""
        o = self.o
        r = self.rng(f"diff:{idx}")
        team = self._team(p)
        single = d["FightType"] == 0 and d["TypeID"] >= 0
        if not team:
            return
        target = len(team)
        if single:
            target = min(6, len(team) + prof.team_add)
            if stage is not None and o.rival_scaling:
                target = max(target, min(6, 3 + stage))
        if target > len(team):
            top = max(m["Level"] for m in team)
            extras = []
            for _ in range(target - len(team)):
                taken = {m["MonsNo"] for m in team} | {m["MonsNo"] for m in extras}
                cands = [s for s in pool if s not in taken] or pool
                new = self.similar(r, r.choice(team)["MonsNo"], cands)
                lvl = max(1, top - 2)
                if o.trainer_full_evo_level and lvl >= o.trainer_full_evo_level:
                    new = self.evolve_fully(r, new)
                m = dict(D.EMPTY_SLOT); m.update(MonsNo=new, Level=lvl, Tokusei=self.P[new]["tokusei1"])
                for j, mv in enumerate(self.default_moves(new, lvl), 1): m[f"Waza{j}"] = mv
                extras.append(m)
            team = extras + team
            tag.append("team+%d" % len(extras))
        held_src = {"good": D.HELD_GOOD, "best": D.HELD_BEST}.get(prof.held)
        pickbag = []
        for m in team:
            if prof.iv >= 0:
                for k in D.IV_KEYS: m[k] = prof.iv
            if prof.ev == 0:
                for k in D.EV_KEYS: m[k] = 0
            elif prof.ev > 0 and sum(m[k] for k in D.EV_KEYS) < 6 * prof.ev:
                for k in D.EV_KEYS: m[k] = prof.ev
            if prof.natures:
                pp = self.P[m["MonsNo"]]
                m["Seikaku"] = D.nature_for([pp[k] for k in ("basic_hp", "basic_atk", "basic_def", "basic_agi", "basic_spatk", "basic_spdef")])
            if prof.remove_items:
                m["Item"] = 0
            if held_src and not m["Item"]:
                if not pickbag: pickbag = list(held_src); r.shuffle(pickbag)
                m["Item"] = pickbag.pop()
        for n in range(1, 7):
            m = team[n - 1] if n <= len(team) else D.EMPTY_SLOT
            for k in D.SLOT_KEYS: p[f"P{n}{k}"] = m[k]
        if prof.battle_items == "none":
            for k in range(1, 5): d[f"UseItem{k}"] = 0
        elif prof.heal and single:
            added = 0
            for k in range(1, 5):
                if d[f"UseItem{k}"] == 0 and added < prof.heal:
                    d[f"UseItem{k}"] = D.ITEM_FULL_RESTORE; added += 1
        if single and (prof.ai == "all" or (prof.ai == "bosses" and is_boss)):
            if d["AIBit"] in D.AI_UPGRADABLE: d["AIBit"] = D.AI_FULL   # only the game's own ordinary values; special-cased trainers keep theirs

    def do_trainers(self):
        o = self.o
        r = self.rng("trainers")
        tt = self.md.get("TrainerTable")
        types = {t["TrainerID"]: t["LabelTrType"] for t in tt["TrainerType"]}
        pool = self.pool(o.trainer_legendaries, o.trainer_max_gen)
        reg, bossp = D.resolve(o)
        active = D.is_active(o)
        td_all, tp_all = tt["TrainerData"], tt["TrainerPoke"]
        stages = self._rival_stages(td_all, tp_all, types) if active else {}
        counts = {"boss": 0, "rival": 0, "team+": 0}
        for idx, (td, tp) in enumerate(zip(td_all, tp_all)):
            label = types.get(td["TypeID"], "")
            boss = any(k in label.upper() for k in C.BOSS_LABEL_KEYS)
            rival = C.RIVAL_LABEL_KEY in label.upper()
            prof = bossp if (boss or rival) else reg
            pct = bossp.level_pct if boss else (bossp.base_level_pct if rival else reg.level_pct)
            for n in range(1, 7):
                k = f"P{n}"
                s, lvl = tp[k + "MonsNo"], tp[k + "Level"]
                if s <= 0: continue
                if pct:
                    lvl = max(1, min(100, round(lvl * (100 + pct) / 100))); tp[k + "Level"] = lvl
                if o.trainers:
                    new = self.starter_map(s, r) if (o.starters and o.rival_follows_starter) else None
                    if new is None:
                        new = self.similar(r, s, pool) if o.trainer_mode == "similar" else r.choice(pool)
                    if o.trainer_full_evo_level and lvl >= o.trainer_full_evo_level:
                        new = self.evolve_fully(r, new)
                    tp[k + "MonsNo"], tp[k + "FormNo"] = new, 0
                    tp[k + "Tokusei"] = self.P[new]["tokusei1"]
                    for j, m in enumerate(self.default_moves(new, lvl), 1):
                        tp[f"{k}Waza{j}"] = m
                if o.trainer_remove_items:
                    tp[k + "Item"] = 0
            tag = []
            if active and (boss or rival or prof.changes_data() or o.rival_scaling):
                self._difficulty_step(idx, td, tp, boss or rival, prof, pool, stages.get(idx), tag)
            team = [f"{name(m['MonsNo'])} Lv{m['Level']}" for m in self._team(tp)]
            if team and (o.trainers or o.trainer_level_pct or o.boss_level_pct or active):
                self.log.add("Trainers", f"#{idx} {td['NameLabel'].replace('DP_Trainers_Name_', '')}{' [boss]' if boss else ' [rival]' if rival else ''}: " + ", ".join(team) + (f" ({', '.join(tag)})" if tag else ""))
        if active:
            mode = "boss rush (bosses Brutal, everyone else Easy)" if o.boss_rush else o.difficulty
            self.log.add("Difficulty", f"Mode: {mode}; rival scaling {'on' if o.rival_scaling else 'off'}")
            for lab, p_ in (("Normal trainers", reg), ("Bosses + rival", bossp)):
                self.log.add("Difficulty", f"{lab}: levels {p_.level_pct:+d}%, IVs {p_.iv if p_.iv >= 0 else 'vanilla'}, EVs/stat {p_.ev if p_.ev >= 0 else 'vanilla'}, "
                             f"+{p_.team_add} Pokemon, held items {p_.held}{' (all removed first)' if p_.remove_items else ''}, battle items {p_.battle_items}, extra Full Restores {p_.heal}, AI {p_.ai}, boss natures {p_.natures}")
        self.md.mark("TrainerTable")
        if o.tower_trainers:
            tw = self.md.get("TowerTrainerTable")
            for p in tw["TrainerPoke"]:
                if p["MonsNo"] > 0:
                    new = self.similar(r, p["MonsNo"], pool)
                    p["MonsNo"], p["FormNo"], p["Tokusei"] = new, 0, self.P[new]["tokusei1"]
                    for j, m in enumerate(self.default_moves(new, p["Level"]), 1): p[f"Waza{j}"] = m
            self.md.mark("TowerTrainerTable")
            self.log.add("Battle Tower", f"{len(tw['TrainerPoke'])} Battle Tower Pokemon randomized (similar strength)")

    def do_floor_items(self):
        from . import floor_items
        n = floor_items.randomize(self.ev, self.pm.get("ItemTable"), self.o.floor_item_mode, self.rng("flooritems"),
                                  lambda line: self.log.add("Floor items", line))
        return n

    def do_events(self):
        o = self.o
        r = self.rng("statics")
        legend_pool = [s for s in self.pool(True, 4) if s in LEGENDARY]
        normal_pool = self.pool(False, 4)
        basics = sorted(self.basics() & set(normal_pool))
        for oname in self.ev.names():
            t = self.ev.get(oname)
            if "Scripts" not in t: continue
            cmds = [c for s in t["Scripts"] for c in s["Commands"] if c["Arg"]]
            battles = [c for c in cmds if c["Arg"][0]["data"] in (C.CMD_SP_WILD_BTL_SET, C.CMD_WILD_BTL_SET)]
            changed, mapping = False, {}
            if o.statics and battles and all(c["Arg"][1]["argType"] == C.ARG_FLOAT for c in battles):
                for c in battles:
                    sp = int(i2f(c["Arg"][1]["data"]))
                    if not 0 < sp <= C.MAX_SPECIES or (sp in STORY_LEGENDS and not o.statics_story_legendaries):
                        continue
                    if sp not in mapping:
                        mapping[sp] = r.choice(legend_pool) if sp in LEGENDARY else self.similar(r, sp, normal_pool)
                    c["Arg"][1]["data"] = f2i(mapping[sp]); changed = True
                for a, b in mapping.items():
                    self.log.add("Static encounters", f"{oname}: {name(a)} -> {name(b)}")
            if o.gift_eggs:
                for c in cmds:
                    if c["Arg"][0]["data"] == C.CMD_ADD_TAMAGO and len(c["Arg"]) > 1 and c["Arg"][1]["argType"] == C.ARG_FLOAT:
                        sp = int(i2f(c["Arg"][1]["data"])); new = r.choice(basics)
                        c["Arg"][1]["data"] = f2i(new); changed = True
                        self.log.add("Gift eggs", f"{oname}: {name(sp)} egg -> {name(new)} egg")
            if changed:
                self.ev.mark(oname)

    def item_pool(self):
        it = self.pm.get("ItemTable")["Item"]
        return [x["no"] for x in it if x["price"] > 0 and x["fld_pocket"] not in (5, 8) and x["no"] != C.MASTER_BALL]

    def do_shops(self):
        o = self.o
        r = self.rng("shops")
        pool = self.item_pool()
        sh = self.md.get("ShopTable")
        if o.shops:
            for e in sh["FS"]:
                if not (o.shop_keep_essentials and e["ItemNo"] in C.ESSENTIAL_ITEMS):
                    e["ItemNo"] = r.choice(pool)
            for e in sh["FixedShop"]:
                e["ItemNo"] = r.choice(pool)
            self.log.add("Shops", "Poke Mart (FS): " + ", ".join(f"{e['ItemNo']}@badge{e['BadgeNum']}/zone{e['ZoneID']}" for e in sh["FS"]))
            self.log.add("Shops", "Fixed shops: " + ", ".join(f"{e['ItemNo']}@shop{e['ShopID']}" for e in sh["FixedShop"]))
        if o.zero_grind_mart:
            sh["FS"] = [e for e in sh["FS"] if not (e["ZoneID"] == -1 and e["ItemNo"] in (C.RARE_CANDY, C.ULTRA_BALL))]
            sh["FS"] += [{"ItemNo": C.ULTRA_BALL, "BadgeNum": 0, "ZoneID": -1}, {"ItemNo": C.RARE_CANDY, "BadgeNum": 0, "ZoneID": -1}]
            for x in self.pm.get("ItemTable")["Item"]:
                if x["no"] in (C.RARE_CANDY, C.ULTRA_BALL): x["price"] = 100
            self.pm.mark("ItemTable")
            self.log.add("Shops", "Zero-grind: Rare Candy and Ultra Ball sold in every Poke Mart from the start for 100")
        if o.shops or o.zero_grind_mart:
            self.md.mark("ShopTable")
        if o.pickup:
            mh = self.md.get("MonohiroiTable")
            for e in mh["MonoHiroi"]:
                e["ID"] = r.choice(pool)
            self.md.mark("MonohiroiTable")
            self.log.add("Items", "Pickup items: " + ", ".join(str(e["ID"]) for e in mh["MonoHiroi"]))

    def _wild_walk(self, node, r, pool, counter):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("monsNo", "monsno", "MonsNo") and isinstance(v, int) and 0 < v <= C.MAX_SPECIES:
                    node[k] = r.choice(pool); counter[0] += 1
                else:
                    self._wild_walk(v, r, pool, counter)
        elif isinstance(node, list):
            for v in node: self._wild_walk(v, r, pool, counter)

    def do_wild_tables(self, extra):
        o = self.o
        r = self.rng("wildtables")
        pool = self.pool(not o.wild_exclude_legendaries, o.wild_max_gen)
        for key, prefix in (("encount", "FieldEncountTable"), ("ugdata", "Ug")):
            if key not in self.files: continue
            b = Bundle(self.files[key]); n = [0]
            for nm in b.names():
                if nm.startswith(prefix) and (key == "encount" or "Encount" in nm or "Pokemon" in nm or "RandMark" in nm):
                    self._wild_walk(b.get(nm), r, pool, n); b.mark(nm)
            if n[0]:
                extra[key] = b
                self.log.add("Wild tables", f"{os.path.basename(self.files[key])}: {n[0]} species slots randomized [untested in game]")

    # ---------- run ----------
    def run(self, out_root, mod_name=C.MOD_NAME, clean=True):
        o = self.o
        self.say("Reading tables...")
        nso = Nso.load(self.files["main"]) if "main" in self.files else None
        if o.starters:
            if nso is not None: self.do_starters()
            else: self.log.add("Starters", "NOT randomized: starters live in exefs/main, which was not found (rival teams left vanilla too)")
        if any([o.random_abilities, o.random_types, o.stats_mode != "off", o.catch_mult > 1, o.catch_min, o.exp_mult > 1]):
            self.say("Pokemon data..."); self.do_pokemon()
        if o.trade_evos or o.random_evos:
            self.say("Evolutions..."); self.do_evolutions()
        if o.moves_levelup or o.moves_4_start or o.tm_compat != "off":
            self.say("Moves..."); self.do_moves()
        if o.trainers or o.trainer_level_pct or o.boss_level_pct or o.trainer_remove_items or o.tower_trainers or D.is_active(o):
            self.say("Trainers..."); self.do_trainers()
        if o.statics or o.gift_eggs:
            self.say("Static encounters..."); self.do_events()
        if o.shops or o.zero_grind_mart or o.pickup:
            self.say("Shops & items..."); self.do_shops()
        if o.floor_items:
            self.say("Floor items..."); self.do_floor_items()
        extra = {}
        if o.wild_tables:
            self.do_wild_tables(extra)
        # ExeFS
        exefs_notes = []
        want_exe = o.wild_true_random or o.starters or o.fps60 or o.shiny != "vanilla" or o.no_affection
        if want_exe:
            if nso is None:
                self.log.add("ExeFS", "exefs/main not found: code patches (true-random wilds, starters, FPS, shiny, affection) skipped")
            else:
                self.say("ExeFS patches...")
                ps = PatchSet(nso)
                if o.wild_true_random:
                    allowed = self.pool(not o.wild_exclude_legendaries, o.wild_max_gen)
                    ps.wilds(allowed)
                if o.starters and self.starters != list(C.STARTERS): ps.starters(self.starters)
                if o.fps60: ps.fps60()
                if o.shiny != "vanilla": ps.shiny(o.shiny)
                if o.no_affection: ps.no_affection()
                self.patches = ps
                exefs_notes = ps.notes
        for n in exefs_notes: self.log.add("ExeFS patches", n)
        if o.game_speed != "1x":
            if o.game_speed not in GAME_SPEEDS:
                raise ValueError(f"game_speed must be one of {', '.join(GAME_SPEEDS)}")
            if nso is None:
                self.log.add("ExeFS", "exefs/main not found: Game Speed skipped")
            else:
                if self.patches is None:
                    self.patches = PatchSet(nso)
                self.patches.game_speed(o.game_speed)
                self.log.add("ExeFS patches", self.patches.notes[-1])
        msg_bundle = None
        if o.starters and self.starters != list(C.STARTERS):
            if "english" not in self.files:
                self.log.add("Briefcase text", "english message bundle not found: the briefcase prompt keeps the vanilla names (optional)")
            else:
                try:
                    from .messages import patch_briefcase_text
                    msg_bundle, mnotes = patch_briefcase_text(self.files["english"], self.starters)
                    for m in mnotes: self.log.add("Briefcase text", m)
                except Exception as e:
                    msg_bundle = None
                    self.log.add("Briefcase text", f"skipped: {e}")
        # write
        mod = os.path.join(out_root, mod_name)
        if clean and os.path.isdir(mod):
            shutil.rmtree(mod)
        written = []
        def put(bundle, key, rel):
            p = os.path.join(mod, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
            bundle.save(p); written.append(rel)
        self.say("Writing mod...")
        for b, key in ((self.md, "masterdatas"), (self.pm, "personal_masterdatas"), (self.ev, "ev_script")):
            if b.dirty: put(b, key, C.ROMFS_PATHS[key])
        for key, b in extra.items():
            put(b, key, romfs_relpath(self.files[key], key))
        if msg_bundle is not None:
            put(msg_bundle, "english", romfs_relpath(self.files["english"], "english"))
        if self.patches and self.patches.patches:
            rel = os.path.join("exefs", C.IPS_NAME)
            p = os.path.join(mod, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f: f.write(self.patches.ips32())
            written.append(rel.replace("\\", "/"))
        if o.spoiler_log:
            from . import VERSION
            hdr = (f"BDSP Randomizer {VERSION} spoiler log\nGame: Pokemon Brilliant Diamond 1.0.0 ({C.TITLE_ID.upper()}, build {C.BUILD_ID})\n"
                   f"Seed: {o.seed}\nSettings code: {o.code()}\nFiles written: {', '.join(written)}")
            os.makedirs(mod, exist_ok=True)
            with open(os.path.join(mod, "spoiler_log.txt"), "w", encoding="utf-8") as f:
                f.write(self.log.text(hdr))
        return mod, written

def ryujinx_mods_dir(custom=None):
    base = custom
    if not base:
        if os.name == "nt":
            base = os.path.join(os.environ.get("APPDATA", ""), "Ryujinx")
        else:
            base = os.path.join(os.path.expanduser("~"), ".config", "Ryujinx")
    return os.path.join(base, "mods", "contents", C.TITLE_ID)

def randomize(folders, opts, out_root=None, ryujinx=False, ryujinx_path=None, progress=print):
    files = detect(folders)
    if ryujinx:
        out_root = ryujinx_mods_dir(ryujinx_path)
    if not out_root:
        raise ValueError("choose an output folder or Ryujinx install")
    return Randomizer(files, opts, progress).run(out_root)
