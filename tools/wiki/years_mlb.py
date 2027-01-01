"""年度別成績の表がまだ取れていないMLB選手の、日本語版Wikipediaのページを探す。GitHub Actions 上で実行する。
英語版で選手を検索して日本語版へのリンクをたどり、リンクがない選手は日本語版を英語名で検索する。
どのページがその選手かは、取ったあとに手元の成績との一致で判定する(ここでは候補の節を集めるだけ)。"""
import json, re, sys, time
sys.path.insert(0, "tools/wiki")
from fetch import api, pages
from years import sections

H = "docs/baseball/data/hub/"
load = lambda f: json.load(open(f, encoding="utf-8"))
START = time.time()
LIMIT = 4.5 * 3600

def search(host, q, n=3):
    j = api(host, action="query", list="search", srsearch=q, srlimit=str(n), srprop="")
    return [x["title"] for x in j.get("query", {}).get("search", [])]

def save(cand):
    titles = sorted({t for ts in cand.values() for t in ts})
    print("日本語版の候補", len(titles), flush=True)
    got = pages("ja.wikipedia.org", titles, prop="revisions", rvprop="content", rvslots="main")
    out = {"pages": {}, "cand": {}}
    for i, ts in cand.items():
        for t in ts:
            try: page = got[t]; text = page["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError): continue
            sec = sections(text)
            if not sec: continue
            born = re.search(r"\{\{(?:生年月日と年齢|生年月日|[Bb]irth date and age)\|(\d{4})\|(\d+)\|(\d+)", text)
            out["pages"][page["title"]] = {"born": "-".join(f"{int(x):02d}" for x in born.groups()) if born else None, "text": sec}
            if page["title"] not in out["cand"].setdefault(i, []): out["cand"][i].append(page["title"])
    print("候補が見つかった選手", len(out["cand"]), "ページ", len(out["pages"]))
    json.dump(out, open("tools/wiki/years_mlb.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

def main():
    todo = {}
    for kind in ("pitcher", "batter"):
        wy = load(H + f"wy_mlb_{kind}.json")
        for p in load(H + f"mlb_{kind}.json")["players"]:
            w = wy.get(p["id"])
            if not w or all(r.get("own") for r in w["rows"]):
                # 2026年に出ている選手を先に調べる(時間切れになっても、今の選手は残る)
                todo.setdefault(p["id"], (p["name"], p["seasons"][-1]["y"]))
    order = sorted(todo, key=lambda i: -todo[i][1])
    print("対象", len(order), flush=True)
    en = {}
    for n, i in enumerate(order):
        if time.time() - START > LIMIT * .5: print("英語版の検索は時間切れ", n, flush=True); break
        name = re.sub(r"\s*\([^)]*\)", "", todo[i][0])
        en[i] = [t for t in search("en.wikipedia.org", f"{name} baseball") if "list of" not in t.lower()]
        if n % 100 == 0: print("英語版", n, flush=True)
    titles = sorted({t for ts in en.values() for t in ts})
    links = pages("en.wikipedia.org", titles, prop="langlinks", lllang="ja", lllimit="500")
    ja = {t: p["langlinks"][0]["title"] for t, p in links.items() if p.get("langlinks")}
    cand = {i: [ja[t] for t in ts if t in ja] for i, ts in en.items()}
    print("日本語版へのリンクがある選手", sum(bool(v) for v in cand.values()), flush=True)
    for n, i in enumerate(order):
        if cand.get(i): continue
        if time.time() - START > LIMIT: print("日本語版の検索は時間切れ", n, flush=True); break
        name = re.sub(r"\s*\([^)]*\)", "", todo[i][0])
        cand[i] = search("ja.wikipedia.org", f'"{name}" 野球', 3)
        if n % 100 == 0: print("日本語版", n, flush=True)
    save({i: v for i, v in cand.items() if v})

if __name__ == "__main__": main()
