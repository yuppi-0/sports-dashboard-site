"""MLB選手の日本語表記 docs/baseball/data/hub/names_mlb.json({id: 名前})を作る。確認できる表記だけを使い、読みは推測しない。
優先順: 日本語版Wikipediaのページ名 → Wikidataの日本語名(tools/wiki/mlb_names_ja.json) → 試合記録にある日本語名。
使い方: python baseball/scripts/build_names.py"""
import glob, gzip, json, os, re, unicodedata

H = "docs/baseball/data/hub/"
JA = re.compile(r"[ぁ-ヿ一-鿿]")
norm = lambda s: re.sub(r"[^a-z]", "", "".join(c for c in unicodedata.normalize("NFKD", s or "") if not "̀" <= c <= "ͯ").lower())
first_last = lambda n: " ".join(x.strip() for x in reversed(n.split(",", 1))) if "," in n else n
clean = lambda t: re.sub(r"\s*[（(].*?[）)]$", "", t or "").strip()
load = lambda f: json.load(gzip.open(f, "rt", encoding="utf-8") if f.endswith(".gz") else open(f, encoding="utf-8"))

def main():
    players = {p["id"]: p["name"] for k in ("pitcher", "batter") for p in load(H + f"mlb_{k}.json")["players"]}
    games = {}
    for kind in ("公式戦", "ポストシーズン"):
        for f in sorted(glob.glob(f"docs/baseball/data/MLB/2026年/{kind}/games/json/2026-*.json*")):
            for v in (load(f).get("highlights") or {}).values():
                for x in v:
                    if isinstance(x, dict) and x.get("player_en") and x.get("player"): games[norm(first_last(x["player_en"]))] = x["player"]
    basic = load("tools/wiki/basic.json").get("mlb", {})
    matched = load("tools/wiki/years_matched.json.gz").get("mlb", {}) if os.path.exists("tools/wiki/years_matched.json.gz") else {}
    data = load("tools/wiki/mlb_names_ja.json") if os.path.exists("tools/wiki/mlb_names_ja.json") else {}
    out, src = {}, {"Wikipedia": 0, "Wikidata": 0, "試合記録": 0}
    for i, en in players.items():
        for label, name in (("Wikipedia", clean((matched.get("pitcher:" + i) or matched.get("batter:" + i) or matched.get(i) or {}).get("title") or (basic.get(i) or {}).get("title"))), ("Wikidata", data.get(i)), ("試合記録", games.get(norm(en)))):
            if name and JA.search(name): out[i] = name; src[label] += 1; break
    json.dump(out, open(H + "names_mlb.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("MLB", len(players), "人のうち日本語表記", len(out), src)

if __name__ == "__main__": main()
