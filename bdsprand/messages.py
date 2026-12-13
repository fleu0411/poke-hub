"""Briefcase starter prompt text (Lake Verity) in the English message bundle.

Demo_Gosanke shows fixed message labels, not the species name of the Pokemon you get:
  english_dp_scenario1 / 8-EV_POKESELECT_02  "Will you choose the Tiny Leaf Pokemon, Turtwig?"
  english_dp_scenario1 / 8-EV_POKESELECT_03  "Will you choose the Chimp Pokemon, Chimchar?"
  english_dp_scenario1 / 8-EV_POKESELECT_04  "Will you choose the Penguin Pokemon, Piplup?"
The species name and the category ("Tiny Leaf Pokemon" ...) are separate coloured words; both are
replaced with the randomized starter's name.
"""
from .bundles import Bundle
from .species import name

MESSAGE_ASSET = "english_dp_scenario1"
# label -> (vanilla species, category text, name text)
BRIEFCASE_LABELS = {
    "8-EV_POKESELECT_02": (387, "Tiny Leaf Pok\u00e9mon", "Turtwig"),
    "8-EV_POKESELECT_03": (390, "Chimp Pok\u00e9mon", "Chimchar"),
    "8-EV_POKESELECT_04": (393, "Penguin Pok\u00e9mon", "Piplup"),
}

def patch_briefcase_text(path, starters):
    """Return (Bundle, notes). starters = [mons for Turtwig slot, Chimchar slot, Piplup slot]."""
    b = Bundle(path)
    if not b.has(MESSAGE_ASSET):
        raise ValueError(f"{path} does not contain {MESSAGE_ASSET}")
    tt = b.get(MESSAGE_ASSET)
    slot = {387: 0, 390: 1, 393: 2}
    notes, done = [], set()
    for lab in tt["labelDataArray"]:
        spec = BRIEFCASE_LABELS.get(lab["labelName"])
        if not spec:
            continue
        old, category, vanilla_name = spec
        new_name = name(starters[slot[old]])
        hit_name = hit_cat = False
        for wd in lab["wordDataArray"]:
            if wd["str"] == vanilla_name:
                wd["str"] = new_name; wd["strWidth"] = -1.0; hit_name = True
            elif wd["str"] == category:
                wd["str"] = "Pok\u00e9mon"; wd["strWidth"] = -1.0; hit_cat = True
        if not hit_name:
            raise ValueError(f"{lab['labelName']}: expected text {vanilla_name!r} not found")
        done.add(lab["labelName"])
        notes.append(f"{lab['labelName']}: {vanilla_name} -> {new_name}" + ("" if hit_cat else " (category text not found)"))
    missing = set(BRIEFCASE_LABELS) - done
    if missing:
        raise ValueError(f"briefcase labels missing: {sorted(missing)}")
    b.mark(MESSAGE_ASSET)
    return b, notes

def label_texts(path):
    b = Bundle(path)
    tt = b.get(MESSAGE_ASSET)
    return {l["labelName"]: "".join(w["str"] for w in l["wordDataArray"]) for l in tt["labelDataArray"]
            if l["labelName"] in BRIEFCASE_LABELS}
