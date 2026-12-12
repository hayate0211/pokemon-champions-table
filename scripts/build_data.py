#!/usr/bin/env python3
"""Builds the data of the site (run once a day by GitHub Actions; standard library only):

  site/data/speed.json     the Speed ranking of the 50 most used Pokemon (Singles ladder) + base stats + types + the 6 most used moves (names) + the type chart
  site/img/pokemon/*.png   the pictures of those Pokemon (only the missing ones are downloaded; they stay in the repository)
  site/img/types/*.png     the 18 type icons (same: downloaded once)

Sources
  usage ranking .... https://championsbattledata.com/api  (one request for the ranking + one per Pokemon for the Mega Stones that are used)
  Mega forms ....... https://play.pokemonshowdown.com/data/pokedex.json (stats, types, required stone)
  names, types, base stats, type chart ... PokeAPI CSV tables (src/pokeapi/, refreshed from GitHub when reachable)
  pictures ......... https://github.com/PokeAPI/sprites

Credit that must stay on the page: "Battle data provided by Pokémon Champions Battle Data (https://championsbattledata.com/)"
"""
import csv
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
SITE = ROOT / "site"
API = "https://championsbattledata.com/api"
N = 50
UA = {"User-Agent": "speedchart-site/1.0 (daily static build)"}
CSV_URL = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/{}.csv"
SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{}.png"
ITEM_SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/items/{}.png"
TYPE_SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/types/generation-ix/scarlet-violet/small/{}.png"

TYPE_ORDER = ["normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison", "ground", "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy"]
TYPE_JA = {"normal": "ノーマル", "fire": "ほのお", "water": "みず", "electric": "でんき", "grass": "くさ", "ice": "こおり", "fighting": "かくとう", "poison": "どく",
           "ground": "じめん", "flying": "ひこう", "psychic": "エスパー", "bug": "むし", "rock": "いわ", "ghost": "ゴースト", "dragon": "ドラゴン", "dark": "あく",
           "steel": "はがね", "fairy": "フェアリー"}
REGION = {"Alola": "アローラ", "Galar": "ガラル", "Hisui": "ヒスイ", "Paldea": "パルデア"}
PREFIX = {"ヒスイ": "hisui", "ガラル": "galar", "アローラ": "alola", "パルデア": "paldea"}
ROTOM = {"ヒート": "heat", "ウォッシュ": "wash", "フロスト": "frost", "スピン": "fan", "カット": "mow"}
SPECIAL = {"Rotom-Wash": "ウォッシュロトム", "Rotom-Heat": "ヒートロトム", "Rotom-Frost": "フロストロトム", "Rotom-Fan": "スピンロトム", "Rotom-Mow": "カットロトム",
           "Floette-Eternal": "フラエッテ(えいえん)", "Greninja-Bond": "ゲッコウガ(きずな)", "Tatsugiri-Droopy": "シャリタツ(たれた)", "Tatsugiri-Stretchy": "シャリタツ(のびた)"}
STAT_IDS = {1: "hp", 2: "atk", 3: "def", 4: "spa", 5: "spd", 6: "spe"}


def get(url, binary=False, retries=3):
    err = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                b = r.read()
            return b if binary else json.loads(b.decode("utf-8"))
        except Exception as e:                      # noqa: BLE001
            err = e
            time.sleep(1.5 * (i + 1))
    raise err


# ---------------------------------------------------------------- PokeAPI tables
def refresh_tables():
    """newer tables from GitHub when reachable (new Pokemon appear there); otherwise the committed copies are used"""
    for name in ("pokemon", "pokemon_stats", "pokemon_types", "types", "type_efficacy", "pokemon_species_names", "move_names", "moves", "move_flag_map"):
        try:
            b = get(CSV_URL.format(name), binary=True)
            if len(b) > 1000:
                (SRC / "pokeapi" / f"{name}.csv").write_bytes(b)
        except Exception as e:                      # noqa: BLE001
            print(f"  (kept the committed {name}.csv: {e})", file=sys.stderr)


def rows(name):
    return list(csv.DictReader(open(SRC / "pokeapi" / f"{name}.csv", encoding="utf-8")))


def load_tables():
    T = {}
    T["poke"] = rows("pokemon")
    T["pid"] = {r["identifier"]: int(r["id"]) for r in T["poke"]}
    T["base"] = {}
    for r in rows("pokemon_stats"):
        T["base"].setdefault(int(r["pokemon_id"]), {})[STAT_IDS[int(r["stat_id"])]] = int(r["base_stat"])
    tid = {int(r["id"]): r["identifier"] for r in rows("types")}
    T["tid"] = tid
    T["types"] = {}
    for r in sorted(rows("pokemon_types"), key=lambda r: int(r["slot"])):
        T["types"].setdefault(int(r["pokemon_id"]), []).append(tid[int(r["type_id"])])
    T["eff"] = {}
    for r in rows("type_efficacy"):
        T["eff"][(tid[int(r["damage_type_id"])], tid[int(r["target_type_id"])])] = int(r["damage_factor"]) / 100
    ja, en = {}, {}
    for r in rows("pokemon_species_names"):
        if r["local_language_id"] == "1":
            ja.setdefault(r["name"], int(r["pokemon_species_id"]))
        elif r["local_language_id"] == "9":
            en[int(r["pokemon_species_id"])] = r["name"]
    T["ja2sp"], T["en"] = ja, en
    T["en2ja"] = {re.sub(r"[^a-z0-9]", "", en[sp].lower()): j for j, sp in ja.items() if sp in en}
    mv = {}
    for r in rows("move_names"):
        mv.setdefault(r["move_id"], {})[r["local_language_id"]] = r["name"]
    T["move_ja"] = {norm(v["9"]): v["1"] for v in mv.values() if "9" in v and "1" in v}      # English move name -> Japanese
    T["move_id"] = {norm(v["9"]): mid for mid, v in mv.items() if "9" in v}                   # English move name -> PokeAPI move id
    T["moves"] = {r["id"]: r for r in rows("moves")}
    T["contact"] = {r["move_id"] for r in rows("move_flag_map") if r["move_flag_id"] == "1"}   # flag 1 = makes contact
    return T


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "").replace(".", "")).strip("-")


def ident(T, name):
    i = slug(name)
    for cand in (i, i + "-male", i + "-disguised", i + "-shield", i.split("-")[0]):
        if cand in T["pid"]:
            return cand
    return None


def species_ja(T, en):
    if en in SPECIAL:
        return SPECIAL[en]
    base, _, form = en.partition("-")
    if form in REGION:
        return REGION[form] + T["en2ja"].get(norm(base), base)
    return T["en2ja"].get(norm(en), en)


def sprite_id(T, name):
    """Japanese name (with Mega / regional prefix) -> PokeAPI pokemon id (form aware); a Mega without a PokeAPI row -> the normal form"""
    n = name.strip().rstrip("?")
    mega = n.startswith("メガ") and n not in T["ja2sp"]          # メガニウム (Meganium) itself starts with メガ
    letter = None
    if mega:
        n = n[2:]
        mm = re.fullmatch(r"(.+?)([XYZ])", n)
        if mm:
            n, letter = mm.group(1), mm.group(2).lower()
    suffix = None
    for jp, en in PREFIX.items():
        if n.startswith(jp):
            n, suffix = n[len(jp):], en
    for jp, en in ROTOM.items():
        if n == jp + "ロトム":
            n, suffix = "ロトム", en
    sid = T["ja2sp"].get(n)
    if not sid:
        return None
    rs = [r for r in T["poke"] if int(r["species_id"]) == sid]
    default = next((r for r in rs if r["is_default"] == "1"), rs[0])
    ident_ = default["identifier"]
    if mega:
        m = next((r for r in rs if letter and r["identifier"].endswith("-mega-" + letter)), None) or next((r for r in rs if re.search(r"-mega", r["identifier"])), None)
        return int(m["id"]) if m else int(default["id"])
    if suffix:
        b = re.sub(r"-(male|female|disguised|incarnate|solo|standard|average)$", "", ident_)
        m = next((r for r in rs if r["identifier"] == f"{b}-{suffix}" or r["identifier"].startswith(f"{b}-{suffix}")), None)
        return int(m["id"]) if m else int(default["id"])
    return int(default["id"])


# ---------------------------------------------------------------- Mega forms (Showdown data)
def showdown_megas():
    dex = get("https://play.pokemonshowdown.com/data/pokedex.json")
    out = []
    for v in dex.values():
        forme = str(v.get("forme", ""))
        if not forme.endswith("Mega") and not re.search(r"Mega-[XYZ]$", forme):
            continue
        if not v.get("requiredItem"):
            continue
        out.append({"name": v["name"], "base": v.get("baseSpecies"), "forme": forme, "stone": v["requiredItem"], "ability": next(iter(v.get("abilities", {}).values()), None),
                    "types": [t.lower() for t in v["types"]], "stats": {k: v["baseStats"][k] for k in ("hp", "atk", "def", "spa", "spd", "spe")}})
    return out


def megas_of(base_en, base_ja, sd, used, dsm, NJ):
    """Mega forms of one ranked species that exist in Champions: their stone is used in the ladder statistics, or the Champions dataset lists the form.
    (Forms with the same letter and the same Speed, e.g. the three Tatsugiri forms, are shown once.)"""
    key = base_en.split("-")[0]
    out, seen = [], set()
    for x in sd:
        if x["base"] != key:
            continue
        m = re.search(r"Mega-([XYZ])$", x["forme"])
        letter = m.group(1) if m else ""
        spe = x["stats"]["spe"]
        if (x["stone"] in used or (key, letter) in dsm) and (letter, spe) not in seen:
            seen.add((letter, spe))
            out.append({"rank": 0, "name": "メガ" + re.sub(r"\(.*\)", "", base_ja) + letter, "en": x["name"], "types": x["types"], "base": x["stats"], "mega": True, "items_en": [x["stone"]],
                        "abilities": [ja_name(NJ, "abilities", x["ability"])] if x["ability"] else [], "items": [ja_name(NJ, "items", x["stone"])]})
    return out


def ja_name(NJ, kind, en):
    """Japanese name of an ability / item from src/names_ja.json (made by scripts/build_dex.py); the English name when it is not there yet"""
    return NJ[kind].get(norm(en)) or en


def usage(T, sid):
    """(mega stones that are used, the 6 most used moves in Japanese, abilities and the 3 most used items in English) of one species - from the one request we make per species anyway"""
    try:
        d = get(f"{API}/battle/Singles/{sid}")
    except Exception as e:                          # noqa: BLE001
        print(f"  (no usage data for {sid}: {e})", file=sys.stderr)
        return set(), [], [], []
    ranked = lambda cat: sorted((r for r in d["rows"] if r.get("category") == cat), key=lambda r: r.get("rank", 99))
    stones = {r["name"] for r in d["rows"] if r.get("category") == "held_item"}
    mv = ranked("move")[:6]
    # only the ORDER is published, not the percentages
    return (stones, [(r["name"], T["move_ja"].get(norm(r["name"]), r["name"])) for r in mv],
            [r["name"] for r in ranked("ability")], [r["name"] for r in ranked("held_item")[:3]])


# ---------------------------------------------------------------- moves
# The details of the moves (type, power, accuracy, PP, effect text ...) are NOT built here: they are in site/data/moves.json, made by hand with
# scripts/build_moves.py when the game is updated.  Only the names of the most used moves come from the API every day.
CAT_JA = {"physical": "物理", "special": "特殊", "status": "変化"}      # used by build_moves.py


# ---------------------------------------------------------------- pictures
def fetch_png(url, dest):
    if dest.exists() and dest.stat().st_size > 100:
        return True
    try:
        b = get(url, binary=True)
        if len(b) < 100:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b)
        return True
    except Exception:                               # noqa: BLE001
        return False


def picture(T, name):
    """site-relative path of the picture of this Pokemon (downloaded when new); a Mega without a picture yet shows the normal form"""
    pid = sprite_id(T, re.sub(r"\(.*\)", "", name))
    if pid and fetch_png(SPRITE.format(pid), SITE / "img" / "pokemon" / f"{pid}.png"):
        return f"img/pokemon/{pid}.png"
    n = name.strip()
    if n.startswith("メガ") and n not in T["ja2sp"]:
        alt = sprite_id(T, re.sub(r"[XYZ]$", "", n[2:]))
        if alt and fetch_png(SPRITE.format(alt), SITE / "img" / "pokemon" / f"{alt}.png"):
            return f"img/pokemon/{alt}.png"
    return None


# ---------------------------------------------------------------- main
def main():
    refresh_tables()
    T = load_tables()
    known = set(json.load(open(SITE / "data" / "moves.json", encoding="utf-8"))["moves"])
    dex = json.load(open(SITE / "data" / "dex.json", encoding="utf-8"))
    NJ = json.load(open(SRC / "names_ja.json", encoding="utf-8"))
    unknown, unknown_dex, item_en = set(), set(), {}
    rk = get(f"{API}/rankings?format=Singles&limit={N}")
    sd = showdown_megas()
    dsm = {tuple(x) for x in json.load(open(SRC / "dataset_megas.json", encoding="utf-8"))}
    mons, missing = [], []
    for r in rk["rankings"]:
        pid = ident(T, r["name"])
        if not pid:
            missing.append(r["name"])
            continue
        ja = species_ja(T, r["name"])
        stones, mv, abil, items = usage(T, r["showdownId"])
        moves = []
        for en_m, ja_m in mv:
            if ja_m not in known:
                unknown.add(ja_m)
            moves.append(ja_m)
        mons.append({"rank": r["position"], "name": ja, "en": r["name"], "types": T["types"][T["pid"][pid]], "base": T["base"][T["pid"][pid]], "mega": False, "moves": moves,
                     "abilities": [ja_name(NJ, "abilities", a) for a in abil], "items": [ja_name(NJ, "items", i) for i in items]})
        item_en.update({ja_name(NJ, "items", i): i for i in items})
        for x in megas_of(r["name"], ja, sd, stones, dsm, NJ):
            x["moves"] = moves                                      # the API does not separate a Mega from its base form: the base form's moves are shown
            item_en.update({ja_name(NJ, "items", i): i for i in x.get("items_en", [])})
            if not any(y["name"] == x["name"] for y in mons):      # e.g. Greninja and Greninja-Bond share one Mega
                mons.append(x)
        time.sleep(0.15)
    for m in mons:
        m["img"] = picture(T, m["name"])
        m["spe"] = m["base"]["spe"]
    groups = {}
    for m in mons:
        groups.setdefault(m["spe"], []).append(m)
    itemimg = {}                                                                    # item name -> picture (downloaded once; items without a picture show none)
    for ja_i, en_i in item_en.items():
        iid = NJ.get("item_ids", {}).get(norm(en_i))
        if iid and fetch_png(ITEM_SPRITE.format(iid), SITE / "img" / "items" / f"{iid}.png"):
            itemimg[ja_i] = f"img/items/{iid}.png"
    out_rows = [{"spe": s, "mons": [{k: v for k, v in m.items() if k not in ("spe", "items_en")} for m in sorted(g, key=lambda x: x["rank"])]} for s, g in sorted(groups.items(), reverse=True)]
    for t in TYPE_ORDER:
        fetch_png(TYPE_SPRITE.format(next(i for i, n in T["tid"].items() if n == t)), SITE / "img" / "types" / f"{t}.png")
    chart = [[T["eff"].get((a, d), 1) for d in TYPE_ORDER] for a in TYPE_ORDER]
    data = {"updated": time.strftime("%Y-%m-%d", time.gmtime()), "season": rk.get("season"), "n": len(mons), "missing": missing,
            "credit": "Battle data provided by Pokémon Champions Battle Data (https://championsbattledata.com/)",
            "types": [{"id": t, "ja": TYPE_JA[t]} for t in TYPE_ORDER], "chart": chart, "itemimg": itemimg, "rows": out_rows}
    if len(mons) < 40:
        sys.exit("too few Pokemon - refusing to publish a broken table")      # the workflow stops here and the old site stays
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    (SITE / "data" / "speed.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    nopic = [m["name"] for m in mons if not m["img"]]
    for m in mons:
        for kind, key in (("abilities", "abilities"), ("items", "items")):
            unknown_dex |= {n for n in m.get(key, []) if n not in dex[kind]}
    if unknown_dex:
        print(f"  !! abilities / items without a description in site/data/dex.json (the page shows them as 'not registered'): {sorted(unknown_dex)}", file=sys.stderr)
    if unknown:
        print(f"  !! moves without data in site/data/moves.json (the page shows them as 'not registered'): {sorted(unknown)}", file=sys.stderr)
    print(f"{len(mons)} Pokemon in {len(out_rows)} Speed groups; missing: {missing}; without picture: {nopic}")


def stamp_assets():
    """GitHub Pages lets browsers keep a file for 10 minutes (max-age=600), so a phone can keep showing an old app.js after a push.
    Put a mark made from the file's content into the links (app.js?v=...): when the file changes, the link changes, and the browser fetches it again."""
    import hashlib, re
    idx = SITE / "index.html"; html = idx.read_text(encoding="utf-8")
    for name in ("style.css", "app.js"):
        h = hashlib.sha1((SITE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
        html = re.sub(rf'{re.escape(name)}(\?v=\w+)?"', f'{name}?v={h}"', html)
    idx.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
    stamp_assets()
