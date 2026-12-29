#!/usr/bin/env python3
"""PoE2 price check: reads an item copied in-game (Ctrl+C or Ctrl+Alt+C),
searches the official trade site for similar items and suggests a price.

Usage:
  pricecheck.py                 read the item from the clipboard
  pricecheck.py item.txt        read the item from a file ("-" for stdin)
  pricecheck.py --league NAME   search another league (default: Conquerors of Wraeclast)
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API = "https://www.pathofexile.com/api/trade2"
SITE = "https://www.pathofexile.com/trade2/search/poe2"
UA = "poe2-pricecheck/1.0"
CACHE = os.path.expanduser("~/.cache/poe2-pricecheck")
PAUSE = 4  # seconds between trade searches (the site rate-limits)

CATEGORIES = {
    "Gloves": "armour.gloves", "Boots": "armour.boots", "Helmets": "armour.helmet",
    "Body Armours": "armour.chest", "Shields": "armour.shield", "Bucklers": "armour.buckler",
    "Targes": "armour.targe", "Tower Shields": "armour.towershield", "Crest Shields": "armour.crestshield",
    "Foci": "armour.focus", "Quivers": "armour.quiver",
    "Jewels": "jewel", "Rings": "accessory.ring", "Amulets": "accessory.amulet", "Belts": "accessory.belt",
    "One Hand Swords": "weapon.onesword", "Two Hand Swords": "weapon.twosword",
    "One Hand Axes": "weapon.oneaxe", "Two Hand Axes": "weapon.twoaxe",
    "One Hand Maces": "weapon.onemace", "Two Hand Maces": "weapon.twomace",
    "Spears": "weapon.spear", "Flails": "weapon.flail", "Daggers": "weapon.dagger", "Claws": "weapon.claw",
    "Quarterstaves": "weapon.warstaff", "Bows": "weapon.bow", "Crossbows": "weapon.crossbow",
    "Wands": "weapon.wand", "Sceptres": "weapon.sceptre", "Staves": "weapon.staff",
}
RES = {"Fire": 1, "Cold": 1, "Lightning": 1}
LOCAL_DEF = re.compile(
    r"increased (Armour|Evasion|Energy Shield)|to Armour$|to Evasion Rating$|to maximum Energy Shield$")
LOCAL_DMG = re.compile(
    r"^Adds .* (Physical|Fire|Cold|Lightning|Chaos) Damage$|increased Physical Damage$|increased Attack Speed$")
NUM = r"[+-]?\d+(?:\.\d+)?"


# ---------- http ----------

def http(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"User-Agent": UA}
    if data:
        headers["Content-Type"] = "application/json"
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = int(e.headers.get("Retry-After", "20")) + 1
                print(f"  (rate limited by the trade site, waiting {wait}s)")
                time.sleep(wait)
                continue
            sys.exit(f"Trade site error {e.code}: {e.read().decode(errors='replace')[:300]}")
        except urllib.error.URLError as e:
            sys.exit(f"Could not reach the trade site: {e.reason}")
    sys.exit("Still rate limited after 3 tries; try again in a few minutes.")


def norm(text):
    """Stat text -> lookup key: numbers become #, markup and signs dropped."""
    text = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text)
    text = re.sub(NUM, "#", text).replace("+#", "#")
    return re.sub(r"\s*\(Local\)", "", text).strip().lower()


def stat_index():
    path = os.path.join(CACHE, "stats.json")
    if not os.path.exists(path) or time.time() - os.path.getmtime(path) > 7 * 86400:
        os.makedirs(CACHE, exist_ok=True)
        with open(path, "w") as f:
            json.dump(http(f"{API}/data/stats"), f)
    index = {}
    for group in json.load(open(path))["result"]:
        for e in group["entries"]:
            index.setdefault((group["id"], norm(e["text"])), e["id"])
    return index


# ---------- item parsing ----------

def read_item(src):
    if src == "-":
        return sys.stdin.read()
    if src:
        return open(src).read()
    for cmd in (["wl-paste", "-n"], ["xclip", "-o", "-selection", "clipboard"], ["xsel", "-ob"]):
        if shutil.which(cmd[0]):
            return subprocess.run(cmd, capture_output=True, text=True).stdout
    sys.exit("No clipboard tool found (xclip, xsel or wl-paste). Pass a file instead.")


def parse(text):
    lines = [l.strip() for l in text.strip().splitlines()]
    if not lines or not lines[0].startswith("Item Class:"):
        sys.exit("That does not look like a PoE2 item. Hover the item in-game, press Ctrl+C, then run this again.")
    blocks, cur = [], []
    for l in lines:
        if set(l) == {"-"}:
            blocks.append(cur)
            cur = []
        elif l:
            cur.append(l)
    blocks.append(cur)

    head = blocks[0]
    item = {"cls": head[0].split(":", 1)[1].strip(), "rarity": "", "name": head[-1], "base": head[-1],
            "props": {}, "quality": 0, "pdmg": 0, "edmg": 0, "aps": 0, "mods": [], "note": None, "corrupted": False}
    for l in head:
        if l.startswith("Rarity:"):
            item["rarity"] = l.split(":", 1)[1].strip()
    if len(head) >= 4:
        item["name"], item["base"] = head[2], head[3]

    tier = None
    for block in blocks[1:]:
        for l in block:
            if l == "Corrupted":
                item["corrupted"] = True
            elif l.startswith("Note:"):
                item["note"] = l[5:].strip()
            elif m := re.match(r"(Armour|Evasion Rating|Energy Shield|Quality): \+?(\d+)", l):
                if m[1] == "Quality":
                    item["quality"] = int(m[2])
                else:
                    item["props"][m[1]] = int(m[2])
            elif m := re.match(r"(Physical|Fire|Cold|Lightning|Chaos|Elemental) Damage: (.*)", l):
                avg = sum((int(a) + int(b)) / 2 for a, b in re.findall(r"(\d+)-(\d+)", m[2]))
                item["pdmg" if m[1] == "Physical" else "edmg"] += avg
            elif m := re.match(r"Attacks per Second: ([\d.]+)", l):
                item["aps"] = float(m[1])
            elif l.startswith("{"):
                t = re.search(r"\(Tier: (\d+)\)", l)
                kind = re.match(r"\{ (\w+)", l)[1].lower()
                tier = (int(t[1]) if t else None, kind)
            elif re.match(r"^(Requires|Item Level|Sockets|Level|Requirements|Str|Dex|Int)\b", l):
                continue
            elif re.search(r"\d", l) and ":" not in l:
                kind = "explicit"
                if m := re.search(r"\s*\((implicit|rune|enchant|desecrated|fractured)\)$", l):
                    kind, l = m[1], l[:m.start()]
                elif tier and tier[1] in ("implicit", "desecrated", "fractured"):
                    kind = tier[1]
                clean = re.sub(r"\(-?[\d.]+--?[\d.]+\)", "", l).split(" — ")[0].strip()
                nums = [float(n) for n in re.findall(NUM, clean)]
                item["mods"].append({"text": clean, "kind": kind, "value": sum(nums) / len(nums),
                                     "tier": tier[0] if tier else None})
    return item


def build_filters(item, index):
    """Returns (stat filters, defence filters, mods that could not be matched)."""
    life = res = 0
    stats, unknown, inc = [], [], 0
    has_def = bool(item["props"])
    dps = (item["pdmg"] + item["edmg"]) * item["aps"]
    for m in item["mods"]:
        t, v = m["text"], m["value"]
        if m["kind"] in ("rune", "enchant"):
            continue  # the buyer can swap these
        if m["kind"] == "implicit" and (has_def or dps):
            continue  # comes with the base type, so it does not set this item apart
        if has_def and LOCAL_DEF.search(t):
            if "increased" in t:
                inc += v
            continue  # covered by the armour/evasion/energy shield numbers
        if dps and LOCAL_DMG.search(t):
            continue  # covered by the weapon's damage per second
        if re.search(r"to maximum Life$", t):
            life += v
        elif r := re.search(r"to (Fire|Cold|Lightning) Resistance$", t):
            res += v
        elif t.endswith("to all Elemental Resistances"):
            res += 3 * v
        else:
            sid = index.get((m["kind"], norm(t))) or index.get(("explicit", norm(t)))
            if sid:
                stats.append({"id": sid, "value": {"min": round(v * 0.9, 2)}, "_label": t, "_tier": m["tier"]})
            else:
                unknown.append(t)
    if life:
        stats.append({"id": "pseudo.pseudo_total_life", "value": {"min": int(life * 0.9)},
                      "_label": f"+{life:g} total life"})
    if res:
        stats.append({"id": "pseudo.pseudo_total_elemental_resistance", "value": {"min": int(res * 0.9)},
                      "_label": f"+{res:g}% total elemental resistance"})

    # The trade site compares defences at 20% quality, so scale ours up to match.
    scale = (1 + inc / 100 + 0.20) / (1 + inc / 100 + item["quality"] / 100)
    keys = {"Armour": "ar", "Evasion Rating": "ev", "Energy Shield": "es"}
    defs = {keys[k]: v * max(scale, 1) for k, v in item["props"].items()}
    if dps:
        defs["dps"] = dps
        if item["pdmg"] * item["aps"] >= 0.6 * dps:
            defs["pdps"] = item["pdmg"] * item["aps"]  # mostly physical: buyers search by physical dps
    return stats, defs, unknown


# ---------- searching ----------

def search(item, stats, defs, league, mode, def_factor):
    clean = [{k: v for k, v in s.items() if not k.startswith("_")} for s in stats]
    group = {"type": "and", "filters": clean if mode else []}
    if 0 < mode < len(stats):
        group = {"type": "count", "filters": clean, "value": {"min": mode}}
    filters = {
        "type_filters": {"filters": {"rarity": {"option": "nonunique"}}},
        "misc_filters": {"filters": {"corrupted": {"option": "true" if item["corrupted"] else "false"}}},
        "trade_filters": {"filters": {"collapse": {"option": "true"}}},
    }
    if cat := CATEGORIES.get(item["cls"]):
        filters["type_filters"]["filters"]["category"] = {"option": cat}
    if defs:
        filters["equipment_filters"] = {"filters": {k: {"min": int(v * def_factor)} for k, v in defs.items()}}
    body = {"query": {"status": {"option": "securable"}, "stats": [group], "filters": filters},
            "sort": {"price": "asc"}}
    found = http(f"{API}/search/poe2/{league}", body)
    listings = []
    if found.get("result"):
        time.sleep(1)
        got = http(f"{API}/fetch/{','.join(found['result'][:10])}?query={found['id']}")
        listings = [r for r in got["result"] if r and r["listing"].get("price")]
    return found.get("total", 0), found.get("id"), listings


def strip_markup(t):
    return re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", t)


def price(l):
    p = l["listing"]["price"]
    return f"{p['amount']:g} {p['currency']}"


def show(listings):
    now = datetime.now(timezone.utc)
    for l in listings:
        it = l["item"]
        props = ", ".join(f"{strip_markup(p['name']).split('|')[-1]} {p['values'][0][0]}"
                          for p in it.get("properties", []) if p.get("values"))
        try:
            age = (now - datetime.fromisoformat(l["listing"]["indexed"].replace("Z", "+00:00"))).days
            age = "today" if age == 0 else f"{age}d ago"
        except (KeyError, ValueError):
            age = "?"
        print(f"   {price(l):>14}  {it.get('typeLine', '')}  ({props}; listed {age})")
        for key in ("implicitMods", "explicitMods", "fracturedMods", "desecratedMods"):
            for m in it.get(key, []):
                print(f"{'':20}{strip_markup(m['description'] if isinstance(m, dict) else m)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help='item text file, or "-" for stdin (default: clipboard)')
    ap.add_argument("--league", default="Conquerors of Wraeclast")
    args = ap.parse_args()
    args.league = urllib.parse.quote(args.league)

    item = parse(read_item(args.file))
    if item["rarity"] == "Unique":
        print("Note: uniques are priced by name; this tool is built for rare items.")
    stats, defs, unknown = build_filters(item, stat_index())
    if not stats and not defs:
        sys.exit("Found no mods on this item to search for.")

    print(f"\n{item['name']} - {item['base']} ({item['rarity']} {item['cls']})")
    print("Searching for:")
    for k, v in defs.items():
        print(f"   {k.upper()} {v:.0f}" + ("" if "dps" in k else " (at 20% quality)"))
    for s in stats:
        print(f"   {s['_label']}")
    for u in unknown:
        print(f"   (ignored, no trade filter found: {u})")
    if item["cls"] not in CATEGORIES:
        print(f"   (no category filter for '{item['cls']}': searching all item types, treat the result as rough)")

    n = len(stats)
    steps = [(n, 0.9, "As good or better on everything")]
    if n >= 2:
        steps.append((n - 1, 0.9, f"Matching {n - 1} of {n} mods"))
    if n >= 4:
        steps.append((n - 2, 0.8, f"Matching {n - 2} of {n} mods, lower defences"))
    if "dps" in defs:  # for weapons the damage is what sells, so price mainly on that
        steps = ([(n, 0.9, "At least your damage and all your other mods")] if n else []) + [
            (0, 0.9, "At least your damage, any other mods"),
            (0, 1.3, "30% more damage than yours, any other mods")]

    seen, best = set(), None
    for i, (mode, factor, label) in enumerate(steps):
        if i:
            time.sleep(PAUSE)
        total, qid, listings = search(item, stats, defs, args.league, mode, factor)
        new = [l for l in listings if l["id"] not in seen]
        seen.update(l["id"] for l in listings)
        print(f"\n== {label}: {total} listed  {SITE}/{args.league}/{qid}")
        show(new) if new else print("   (nothing new)")
        if listings and best is None:
            best = (i, total, listings)
        if len(seen) >= 8 and "dps" not in defs:
            break

    print("\n== Estimate")
    if best is None:
        print("   No similar items are listed, so there is no price to compare with.")
        print("   List it high and lower the price every few days until someone whispers.")
    else:
        i, total, listings = best
        pick = listings[min(1, len(listings) - 1)]  # second cheapest: the cheapest is often a bait price
        if i == 0:
            conf = "good" if total >= 5 else "rough (few listings)"
            print(f"   Items at least as good as yours start at {price(listings[0])}.")
            print(f"   Suggested price: about {price(pick)}   note: ~b/o {price(pick)}")
            print(f"   Confidence: {conf}. These are asking prices, not sales.")
        else:
            print(f"   Nothing matches everything. The nearest items are listed from {price(listings[0])}"
                  f" to {price(listings[-1])}.")
            print("   They each lack one of your mods or beat yours elsewhere, so compare them by hand:")
            print("   price below the ones that are clearly better than yours. These are asking prices, not sales.")
    if item["note"]:
        print(f"   Your current note: {item['note']}")
    print()


if __name__ == "__main__":
    main()
