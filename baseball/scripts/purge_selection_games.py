"""NPB選抜などの「選抜」チームが絡む試合・選手成績を docs/baseball/data から取り除く（一回限りの掃除用）。
使い方: python3 purge_selection_games.py [--apply]"""
import gzip, json, glob, os, sys

SEL_EXTRA = {"台湾海洋", "台湾山林", "中華民国大学スポーツ総会"}

def is_sel(name):
    n = (name or "").strip()
    return n.endswith("選抜") or n in SEL_EXTRA

def main(apply):
    root = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "baseball", "data", "プロ野球")
    removed_g = removed_c = 0
    for f in glob.glob(root + "/*/*/*/games/json/*.json.gz"):
        d = json.load(gzip.open(f, "rt", encoding="utf-8"))
        ch = False
        for k, v in list(d.items()):
            if isinstance(v, list) and v and isinstance(v[0], dict) and "home" in v[0]:
                nv = [g for g in v if not (is_sel(g.get("home")) or is_sel(g.get("away")))]
                if len(nv) != len(v):
                    removed_g += len(v) - len(nv); d[k] = nv; ch = True
        if ch and apply:
            if all(not v for k, v in d.items() if isinstance(v, list) and k[:2] == "20"):
                os.remove(f)
                ip = os.path.join(os.path.dirname(f), "index.json")
                ix = json.load(open(ip, encoding="utf-8"))
                ix["files"] = [x for x in ix["files"] if x != os.path.basename(f)[:-3]]
                json.dump(ix, open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            else:
                with gzip.open(f, "wt", encoding="utf-8") as o:
                    json.dump(d, o, ensure_ascii=False)
    for f in glob.glob(root + "/*/*/*/*_cards_numeric/*.json.gz"):
        try:
            d = json.load(gzip.open(f, "rt", encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and is_sel(d.get("team")):
            removed_c += 1
            if apply: os.remove(f)
    for ip in glob.glob(root + "/*/*/*/*_cards_numeric/index.json"):
        ix = json.load(open(ip, encoding="utf-8"))
        n0 = len(ix["players"])
        ix["players"] = [p for p in ix["players"] if not is_sel(p.get("team"))]
        if apply and len(ix["players"]) != n0:
            json.dump(ix, open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("games", removed_g, "cards", removed_c, "applied" if apply else "dry-run")

main("--apply" in sys.argv)
