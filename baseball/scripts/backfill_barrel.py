"""MLB打者カード（seasons[年].overall）と一覧(index.json)に barrel_pct を後付けする。
既存のカードは Barrel% を持たないため、日別の試合JSONから計算して書き足す（export_llm_input_batter の関数を共用）。
使い方: python3 backfill_barrel.py [--apply]"""
import glob, gzip, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from export_llm_input_batter import barrel_pct_from_appearances, _slugify_name

def card_slug(name):
    # 試合JSONは「姓, 名」、カードのファイル名は「名_姓」
    if "," in name:
        last, first = [x.strip() for x in name.split(",", 1)]
        name = f"{first} {last}"
    return _slugify_name(name)

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "baseball", "data", "MLB")

def main(apply):
    for ydir in sorted(glob.glob(ROOT + "/*年/公式戦")):
        year = os.path.basename(os.path.dirname(ydir))[:4]
        apps = {}
        for f in glob.glob(ydir + "/games/json/*.json.gz"):
            d = json.load(gzip.open(f, "rt", encoding="utf-8"))
            for k, v in d.items():
                if not (isinstance(v, list) and v and isinstance(v[0], dict) and "batters" in v[0]):
                    continue
                for g in v:
                    for side in ("home", "away"):
                        for b in (g.get("batters") or {}).get(side, []):
                            apps.setdefault(card_slug(b.get("name", "")), []).append({"player": b})
        cdir = ydir + "/batter_cards_numeric"
        vals = {}
        for slug, ap in apps.items():
            v = barrel_pct_from_appearances(ap)
            if v is not None:
                vals[slug] = v
        done = 0
        for slug, v in vals.items():
            f = f"{cdir}/{slug}.json.gz"
            if not os.path.exists(f):
                continue
            c = json.load(gzip.open(f, "rt", encoding="utf-8"))
            se = (c.get("seasons") or {}).get(year)
            if not se or not isinstance(se.get("overall"), dict):
                continue
            se["overall"]["barrel_pct"] = v
            done += 1
            if apply:
                with gzip.open(f, "wt", encoding="utf-8") as o:
                    json.dump(c, o, ensure_ascii=False, separators=(",", ":"))
        ip = cdir + "/index.json"
        if os.path.exists(ip):
            ix = json.load(open(ip, encoding="utf-8"))
            n = 0
            for p in ix["players"]:
                v = vals.get(p.get("id")) if p.get("id") in vals else vals.get(card_slug(p.get("name", "")))
                if v is not None:
                    p["barrel_pct"] = v; n += 1
            if apply:
                json.dump(ix, open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        else:
            n = 0
        print(year, "cards", done, "/", len(vals), "index", n, "applied" if apply else "dry-run")

main("--apply" in sys.argv)
