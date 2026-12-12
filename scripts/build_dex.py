#!/usr/bin/env python3
"""Builds the Japanese names and descriptions of abilities and held items (run by hand; NOT part of the daily build):
    python scripts/build_dex.py

  src/names_ja.json     English name (lower case, letters and digits only) -> Japanese name   (read by the daily build to translate the API's names)
  site/data/dex.json    Japanese name -> description, for the abilities and items shown on the page

Sources: PokeAPI CSV tables (the in-game Japanese names and descriptions; the newest game's text is used) and the Showdown Pokedex (Mega Stones that
PokeAPI does not know yet get a name like "ガブリアスナイトＺ" and the text "持たせると、…がメガシンカできる。").
The texts are the in-game ones, except those in src/dex_effects_ja.json (hand-written, with the numbers): changes that only exist in Champions are in neither.
"""
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import CSV_URL, SITE, SRC, get, load_tables, norm, showdown_megas      # noqa: E402


def table(name):
    raw = get(CSV_URL.format(name), binary=True).decode("utf-8")
    return list(csv.DictReader(raw.splitlines()))


def names_and_texts(kind):
    """{norm(English name): (Japanese name, description or None, PokeAPI identifier)} of a kind ('ability' or 'item')"""
    en, ja = {}, {}
    for r in table(f"{kind}_names"):
        if r["local_language_id"] == "9":
            en[r[f"{kind}_id"]] = r["name"]
        elif r["local_language_id"] in ("1", "11"):
            if r[f"{kind}_id"] not in ja or r["local_language_id"] == "11":
                ja[r[f"{kind}_id"]] = r["name"]
    best = {}
    for r in table(f"{kind}_flavor_text"):
        if r["language_id"] not in ("1", "11"):
            continue
        key = (int(r["version_group_id"]), 1 if r["language_id"] == "11" else 0)       # the newest game first; the kanji text is preferred
        if r[f"{kind}_id"] not in best or key > best[r[f"{kind}_id"]][0]:
            best[r[f"{kind}_id"]] = (key, r["flavor_text"].replace("\n", "").replace("\f", "").replace("\u3000", ""))
    ident = {r["id"]: r["identifier"] for r in table("abilities" if kind == "ability" else "items")}
    return {norm(en[i]): (ja[i], best.get(i, (0, None))[1], ident.get(i)) for i in en if i in ja}


def tbl_en(tbl):
    return list(tbl)                                                                    # the keys are normalised English names: fine as they are


def main():
    T = load_tables()
    wanted = json.load(open(SRC / "champions_names.json", encoding="utf-8"))
    hand = json.load(open(SRC / "dex_effects_ja.json", encoding="utf-8"))                # hand-written precise texts win over the in-game ones
    names, dex, missing = {"abilities": {}, "items": {}}, {"abilities": {}, "items": {}}, {"abilities": [], "items": []}
    item_ids = {}                                                                       # for the item pictures (PokeAPI/sprites/items/<identifier>.png)
    for kind, plural in (("ability", "abilities"), ("item", "items")):
        tbl = names_and_texts(kind)
        for en in (tbl_en(tbl) if kind == "ability" else wanted[plural]):              # every ability (small); the items of the dataset
            hit = tbl.get(norm(en))
            if hit:
                names[plural][norm(en)] = hit[0]
                if kind == "item" and hit[2]:
                    item_ids[norm(en)] = hit[2]
                text = hand[plural].get(norm(en)) or hit[1]
                if text:
                    dex[plural][hit[0]] = text
            else:
                missing[plural].append(en)
    for x in showdown_megas():                                                          # Mega Stones (PokeAPI does not have the newest ones)
        stone = x["stone"]
        base_ja = T["en2ja"].get(norm(x["base"]))
        if norm(stone) not in names["items"] and base_ja:
            letter = {"X": "Ｘ", "Y": "Ｙ", "Z": "Ｚ"}.get(x["forme"][-1], "") if "Mega-" in x["forme"] else ""
            ja = base_ja + "ナイト" + letter
            names["items"][norm(stone)] = ja
            dex["items"][ja] = f"持たせると、{base_ja}がメガシンカできる。"
            if stone in missing["items"]:
                missing["items"].remove(stone)
    names["item_ids"] = item_ids
    (SRC / "names_ja.json").write_text(json.dumps(names, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    (SITE / "data" / "dex.json").write_text(json.dumps({"made": time.strftime("%Y-%m-%d"), **dex}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"abilities: {len(dex['abilities'])} texts, items: {len(dex['items'])} texts; without a Japanese name: {missing}")


if __name__ == "__main__":
    main()
