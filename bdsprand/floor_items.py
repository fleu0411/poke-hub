"""Randomized floor items: the Poke Ball items lying in the overworld and the Dowsing-Machine hidden items.

Where they live (verified on a real Brilliant Diamond ev_script, Dpr/ev_script, the file the randomizer already requires):
  * EvData "fld_item"   one tiny script per ball:  ev_fld_item_<n>:  [_FLD_ITEM_EVENT item count] [_END]
  * EvData "hide_item"  one script per hidden item: ev_hide_item_<n>: [_LDVAL work234 item] [_LDVAL work235 count] [_LDVAL work236 id] ...
Item and count are float arguments (argType 1) holding the raw float bits, like every other numeric ev argument.
Nothing else (flags, messages, the shared pick-up scripts) is touched, so the vanilla "found X" flow, bag-full
handling and TM move-name text keep working for whatever item ends up in a slot.

Safety model: an item is only ever moved or placed when it is in the SAFE POOL built from ItemTable
(Poke Balls, medicine, battle items, berries, vitamins / evolution stones / held items, treasure and TM01-TM92).
Everything else is left exactly where it is: key items (Galactic Key, Storage Key, Lunar Feather, Suite Key ...),
HMs (BDSP stores HM01-HM08 as items 420-427), Odd Keystone, Master Ball and any slot whose script has extra
commands (flag checks / announcements) or a count other than 1.
"""
import re, struct
from .itemnames import item_name

FLD_OBJ, HIDE_OBJ = "fld_item", "hide_item"
CMD_END, CMD_LDVAL, CMD_FLD_ITEM_EVENT = 3, 60, 187      # EvCmdID (dump.cs)
ARG_FLOAT, ARG_WORK = 1, 2
WORK_ITEM, WORK_COUNT = 234, 235                           # hide_item scripts load item / count into these work vars
FLD_RE = re.compile(r"^ev_fld_item_\d+$")
HIDE_RE = re.compile(r"^ev_hide_item_\d+$")

PLAIN_MAX = 327                      # Gen 4 item ids 1-327 (everything above is Gen 8 / dummy / key / HM)
TM_FIRST, TM_LAST = 328, 419         # TM01-TM92 (420-427 are HM01-HM08 in BDSP)
HM_ITEMS = frozenset(range(420, 428))
NEVER_POOL = frozenset({1, 16, 111})  # Master Ball, Cherish Ball (event ball), Odd Keystone (Spiritomb)
MIN_SLOTS = 20                       # fewer clean slots than this => unexpected file layout, do nothing
POCKET_GROUP = {1: "Poke Balls", 0: "Medicine", 2: "Battle items", 3: "Berries", 4: "Held / evolution / vitamins", 6: "Treasure"}

def f2i(v): return struct.unpack("<i", struct.pack("<f", float(v)))[0]
def i2f(v): return struct.unpack("<f", struct.pack("<i", v))[0]

def build_pool(items, machines):
    """items = ItemTable['Item'], machines = ItemTable['WazaMachine'] -> {group name: [item ids]} (only obtainable, harmless items)."""
    groups = {g: [] for g in list(POCKET_GROUP.values()) + ["TMs"]}
    tm_ok = {m["itemNo"] for m in machines if TM_FIRST <= m["itemNo"] <= TM_LAST and m["machineNo"] == m["itemNo"] - TM_FIRST + 1}
    for x in items:
        n = x["no"]
        if n in NEVER_POOL or x["price"] <= 0:
            continue
        if 2 <= n <= PLAIN_MAX and x["fld_pocket"] in POCKET_GROUP:
            groups[POCKET_GROUP[x["fld_pocket"]]].append(n)
        elif n in tm_ok and x["fld_pocket"] == 5:
            groups["TMs"].append(n)
    return {g: sorted(v) for g, v in groups.items() if v}

class Slot:
    """One randomizable floor item: 'arg' is the {argType, data} dict holding the item id as float bits."""
    def __init__(self, kind, script, arg, item):
        self.kind, self.script, self.arg, self.item = kind, script, arg, item
    @property
    def label(self): return self.script

def _num(arg):
    if arg.get("argType") != ARG_FLOAT: return None
    v = i2f(arg["data"])
    return int(v) if v == v and v == int(v) and 0 <= v < 100000 else None

def find_slots(fld_tree, hide_tree):
    """Returns (slots, skipped) where skipped = [(kind, label, why)] for scripts that look like items but are not safe to touch."""
    slots, skipped = [], []
    for s in (fld_tree or {}).get("Scripts", []):
        lab, cmds = s["Label"], s["Commands"]
        if not FLD_RE.match(lab): continue
        a = cmds[0]["Arg"] if cmds else []
        if (len(cmds) == 2 and len(a) == 3 and a[0]["data"] == CMD_FLD_ITEM_EVENT and a[0]["argType"] == 0
                and cmds[1]["Arg"] and cmds[1]["Arg"][0]["data"] == CMD_END and _num(a[1]) is not None and _num(a[2]) == 1):
            slots.append(Slot("ball", lab, a[1], _num(a[1])))
        else:
            skipped.append(("ball", lab, "scripted (extra commands)"))
    for s in (hide_tree or {}).get("Scripts", []):
        lab, cmds = s["Label"], s["Commands"]
        if not HIDE_RE.match(lab): continue
        loads = [c["Arg"] for c in cmds if c["Arg"] and c["Arg"][0]["data"] == CMD_LDVAL and len(c["Arg"]) == 3 and c["Arg"][1]["argType"] == ARG_WORK]
        it = [a for a in loads if a[1]["data"] == WORK_ITEM]
        ct = [a for a in loads if a[1]["data"] == WORK_COUNT]
        if not it and not ct:
            continue                                  # empty placeholder script
        if len(it) == 1 and len(ct) == 1 and _num(it[0][2]) is not None and _num(ct[0][2]) == 1:
            slots.append(Slot("hidden", lab, it[0][2], _num(it[0][2])))
        else:
            skipped.append(("hidden", lab, "unexpected layout"))
    return slots, skipped

def plan(slots, pool, mode, rng):
    """Decide the new item of every slot. Returns [(slot, old, new)] for movable slots only (new may equal old)."""
    allowed = {i for v in pool.values() for i in v}
    movable = [s for s in slots if s.item in allowed]
    if mode == "random":
        names = sorted(pool)
        new = [rng.choice(pool[rng.choice(names)]) for _ in movable]   # pick a category first, then an item: no TM / berry flood
    else:
        new = [s.item for s in movable]; rng.shuffle(new)
    return [(s, s.item, n) for s, n in zip(movable, new)]

def apply(changes):
    for s, old, new in changes:
        assert new not in HM_ITEMS
        s.arg["data"] = f2i(new)
        s.item = new

def randomize(ev, item_table, mode, rng, log):
    """ev = Bundle of Dpr/ev_script, item_table = personal_masterdatas ItemTable tree. Returns number of slots changed (0 = nothing done)."""
    if not ev.has(FLD_OBJ) and not ev.has(HIDE_OBJ):
        log("NOT randomized: Dpr/ev_script has no fld_item / hide_item scripts (unexpected file version)")
        return 0
    fld = ev.get(FLD_OBJ) if ev.has(FLD_OBJ) else None
    hide = ev.get(HIDE_OBJ) if ev.has(HIDE_OBJ) else None
    slots, skipped = find_slots(fld, hide)
    n_ball = sum(s.kind == "ball" for s in slots); n_hide = len(slots) - n_ball
    if n_ball < MIN_SLOTS and n_hide < MIN_SLOTS:
        log(f"NOT randomized: only {n_ball} ball / {n_hide} hidden item scripts matched the expected layout (need >= {MIN_SLOTS}); ev_script left alone")
        return 0
    pool = build_pool(item_table["Item"], item_table["WazaMachine"])
    if not pool:
        log("NOT randomized: ItemTable gave an empty safe item pool")
        return 0
    changes = plan(slots, pool, mode, rng)
    apply(changes)
    if fld is not None: ev.mark(FLD_OBJ)
    if hide is not None: ev.mark(HIDE_OBJ)
    moved = [c for c in changes if c[1] != c[2]]
    kept = [s for s in slots if s.item not in {i for v in pool.values() for i in v} and all(s is not c[0] for c in changes)]
    log(f"{len(changes)} of {n_ball + n_hide} floor items randomized ({n_ball} Poke Ball items + {n_hide} hidden items found, mode: {mode}, safe pool {sum(len(v) for v in pool.values())} items)")
    log(f"Left exactly as in the vanilla game: {len(kept)} key-item / HM / Odd Keystone slots and {len(skipped)} scripted slots")
    for s in kept: log(f"  kept {s.label}: {item_name(s.item)}")
    for k, lab, why in skipped: log(f"  kept {lab}: {why}")
    for s, old, new in changes: log(f"  {s.label} [{s.kind}]: {item_name(old)} -> {item_name(new)}")
    return len(moved)
