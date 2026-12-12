#!/usr/bin/env python3
"""Builds site/data/moves.json: type, class, power, accuracy, PP, contact and the effect text of EVERY move of the dataset (its own inChampions flag is not reliable: 9 moves in use were not flagged).

Run it by hand (e.g. when the game is updated and a patch was added to src/champions_patches.json) - it is NOT part of the daily build:
    python scripts/build_moves.py

  src/champions_moves.json     community dataset (April 2026 snapshot): the Champions values of all moves
  src/champions_patches.json   official patches on top of it (power / accuracy / PP)
  src/move_effects_ja.json     hand-written Japanese effect texts (not official); a move without one gets a text made from its numbers (chance, stages ...)
  Showdown moves.json          contact flag and the numbers behind the generated texts (fetched when this script runs)
  PokeAPI CSV (src/pokeapi)    Japanese move names
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import CAT_JA, SITE, SRC, get, load_tables, norm      # noqa: E402

ST = {"atk": "攻撃", "def": "防御", "spa": "特攻", "spd": "特防", "spe": "素早さ", "accuracy": "命中率", "evasion": "回避率"}
SS = {"brn": "やけど", "par": "まひ", "psn": "どく", "tox": "もうどく", "slp": "ねむり", "frz": "こおり"}
BASE_KEYS = {"num", "accuracy", "basePower", "category", "name", "pp", "priority", "flags", "target", "type", "contestType", "zMove", "maxMove", "isNonstandard"}
SIMPLE_KEYS = {"secondary", "secondaries", "self", "boosts", "status", "multihit", "drain", "recoil", "critRatio", "heal", "selfSwitch", "forceSwitch", "selfdestruct", "volatileStatus"}


def boosts(b, who):
    groups = []
    for sign, up, down in ((1, "上げ", "下げ"), (-1, "下げ", "下げ")):
        g = {}
        for k, v in b.items():
            if v * sign > 0:
                g.setdefault(abs(v), []).append(ST[k])
        for n, ks in sorted(g.items()):
            groups.append((ks, n, "上げる" if sign > 0 else "下げる"))
    out = []
    for i, (ks, n, w) in enumerate(groups):
        out.append(f"{'と'.join(ks)}を{n}段階{w if i == len(groups) - 1 else w[:-1]}")
    return who + "の" + "、".join(out)


def auto_text(m):
    """effect text from the numbers of a simple move (chance of a secondary effect, stat changes, recoil ...)"""
    s = []
    secs = m.get("secondaries") or ([m["secondary"]] if m.get("secondary") else [])
    for x in secs:
        c = x.get("chance", 100)
        if "boosts" in x:
            s.append(f"{c}%の確率で、{boosts(x['boosts'], '相手')}")
        if "status" in x:
            s.append(f"{c}%の確率で、相手を{SS[x['status']]}状態にする")
        if x.get("volatileStatus") == "flinch":
            s.append(f"{c}%の確率で、相手をひるませる")
        if x.get("volatileStatus") == "confusion":
            s.append(f"{c}%の確率で、相手をこんらん状態にする")
        if "boosts" in x.get("self", {}):
            s.append(f"{c}%の確率で、{boosts(x['self']['boosts'], '自分')}")
    if m.get("self", {}).get("boosts"):
        s.append("使うと、" + boosts(m["self"]["boosts"], "自分"))
    if m.get("boosts"):
        s.append(boosts(m["boosts"], "自分" if m["target"] == "self" else "相手"))
    if m.get("status"):
        s.append(f"相手を{SS[m['status']]}状態にする")
    if m.get("volatileStatus") == "confusion" and m["category"] == "Status":
        s.append("相手をこんらん状態にする")
    mh = m.get("multihit")
    if mh:
        s.append(f"{mh}回、連続で攻撃する" if isinstance(mh, int) else f"{mh[0]}〜{mh[1]}回、連続で攻撃する")
    if m.get("drain"):
        s.append(f"与えたダメージの{round(100 * m['drain'][0] / m['drain'][1])}%を、自分のHPとして回復する")
    if m.get("recoil"):
        s.append(f"与えたダメージの{round(100 * m['recoil'][0] / m['recoil'][1])}%を、反動で自分も受ける")
    if m.get("heal"):
        s.append("自分の最大HPの" + ("半分" if m["heal"] == [1, 2] else f"{m['heal'][0]}/{m['heal'][1]}") + "を回復する")
    if m.get("critRatio", 1) >= 2:
        s.append("急所に当たりやすい")
    if m.get("selfSwitch"):
        s.append("攻撃したあと、自分は控えのポケモンと交代する")
    if m.get("forceSwitch"):
        s.append("相手を強制的に交代させる")
    if m.get("selfdestruct"):
        s.append("使うと、自分はひんしになる")
    if m["priority"] > 0:
        s.append(f"必ず先制して攻撃できる(優先度+{m['priority']})")
    if m["priority"] < 0:
        s.append(f"後攻になる(優先度{m['priority']})")
    return ("。".join(s) if s else "追加の効果は、ない") + "。"


def is_simple(m):
    bad = set(m) - BASE_KEYS - SIMPLE_KEYS
    vs = m.get("volatileStatus")
    return not bad and (not vs or vs in ("flinch", "confusion"))


def main():
    T = load_tables()
    ch = {norm(x["name"]): x for x in json.load(open(SRC / "champions_moves.json", encoding="utf-8"))}
    for pt in json.load(open(SRC / "champions_patches.json", encoding="utf-8")).get("patches", []):
        for mid, upd in pt.get("moves", {}).items():
            if norm(mid) in ch:
                for k in ("power", "accuracy", "pp"):
                    if k in upd:
                        ch[norm(mid)][k] = upd[k]
    eff = {k: v for k, v in json.load(open(SRC / "move_effects_ja.json", encoding="utf-8")).items() if not k.startswith("_")}
    sd = get("https://play.pokemonshowdown.com/data/moves.json")
    out, nojp, notext = {}, [], []
    for key, x in ch.items():
        ja = T["move_ja"].get(key)
        if not ja:
            nojp.append(x["name"])
            continue
        m = sd.get(key)
        text = eff.get(key)
        if not text and m and is_simple(m):
            text = auto_text(m)
        if not text:
            notext.append(x["name"])
        out[ja] = {"type": x["type"].lower(), "cat": CAT_JA.get(x["category"].lower(), x["category"]), "power": x.get("power") or None,
                   "acc": x.get("accuracy") or None, "pp": x.get("pp") or None,
                   "contact": bool(m and m.get("flags", {}).get("contact")), "desc": text or ""}
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    (SITE / "data" / "moves.json").write_text(json.dumps({"made": time.strftime("%Y-%m-%d"), "moves": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(out)} moves written; without a Japanese name: {nojp}; without an effect text: {notext}")


if __name__ == "__main__":
    main()
