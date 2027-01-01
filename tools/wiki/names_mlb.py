"""MLB選手の日本語表記を、英語版WikipediaからWikidataをたどって集める。GitHub Actions 上で実行する。
野球選手(職業が baseball player)の項目だけを使い、同じ名前で複数いるときは使わない。推測の読みは作らない。"""
import json, re, sys
sys.path.insert(0, "tools/wiki")
from fetch import api, pages

H = "docs/baseball/data/hub/"
BALL = "Q10871364"

def cap(name):
    name = re.sub(r"\s*\([^)]*\)", "", name)
    one = lambda w: ("Mc" + w[2:].capitalize()) if w.startswith("mc") and len(w) > 3 else (w.upper() if len(w) == 2 and w in ("cj", "aj", "jj", "tj", "jp", "dj", "jt") else w[:1].upper() + w[1:])
    return " ".join("-".join(one(x) for x in w.split("-")) for w in name.split())

def main():
    todo = {}
    for kind in ("pitcher", "batter"):
        for p in json.load(open(H + f"mlb_{kind}.json", encoding="utf-8"))["players"]: todo[p["id"]] = cap(p["name"])
    have = json.load(open(H + "names_mlb.json", encoding="utf-8"))
    todo = {i: n for i, n in todo.items() if i not in have}      # 日本語名がまだない選手だけ
    var = {i: [n, n + " (baseball)", n + " Jr.", n + " (pitcher)", n + " (outfielder)", n + " (infielder)", n + " (catcher)"] for i, n in todo.items()}
    got = pages("en.wikipedia.org", sorted({t for v in var.values() for t in v}), prop="pageprops", ppprop="wikibase_item")
    q = {i: list(dict.fromkeys(got[t]["pageprops"]["wikibase_item"] for t in v if t in got and got[t].get("pageprops", {}).get("wikibase_item"))) for i, v in var.items()}
    ids = sorted({x for v in q.values() for x in v}); ent = {}
    for n in range(0, len(ids), 50):
        j = api("www.wikidata.org", action="wbgetentities", ids="|".join(ids[n:n + 50]), props="labels|claims|sitelinks", languages="ja", sitefilter="jawiki")
        ent.update(j.get("entities", {}))
    ja = lambda s: bool(s and re.search(r"[ぁ-ヿ一-鿿]", s))
    out = {}
    for i, v in q.items():
        names = []
        for x in v:
            e = ent.get(x, {})
            if not any(c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id") == BALL for c in e.get("claims", {}).get("P106", [])): continue
            name = (e.get("sitelinks", {}).get("jawiki", {}) or {}).get("title") or (e.get("labels", {}).get("ja", {}) or {}).get("value")
            name = re.sub(r"\s*[（(].*?[）)]$", "", name or "")
            if ja(name): names.append(name)
        if len(set(names)) == 1: out[i] = names[0]
    print("対象", len(todo), "日本語表記が取れた", len(out))
    json.dump(out, open("tools/wiki/mlb_names_ja.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__": main()
