"""年度別成績の表がまだ取れていないNPB選手を、Wikipedia(日本語版)の検索も使って探す。GitHub Actions 上で実行する。
どのページがその選手かは、取ったあとに手元の成績との一致で判定する(ここでは候補の節を集めるだけ)。"""
import json, re, sys, unicodedata
sys.path.insert(0, "tools/wiki")
from fetch import api, pages
from years import sections

H = "docs/baseball/data/hub/"
load = lambda f: json.load(open(f, encoding="utf-8"))
VARIANT = str.maketrans("髙﨑邊邉濵濱德瀨栁𠮷", "高崎辺辺浜浜徳瀬柳吉")

def main():
    todo = {}
    for kind in ("pitcher", "batter"):
        wy = load(H + f"wy_npb_{kind}.json")
        for p in load(H + f"npb_{kind}.json")["players"]:
            w = wy.get(p["id"])
            if not w or all(r.get("own") for r in w["rows"]): todo.setdefault(p["id"], (p["name"], kind))
    print("対象", len(todo), flush=True)
    cand = {}
    for n, (i, (name, kind)) in enumerate(todo.items()):
        base = re.sub(r"[\s　]|[（(].*?[）)]", "", name)
        short = re.sub(r"^[A-Za-zＡ-Ｚａ-ｚ]+[.．・]", "", base)
        titles = []
        for t in dict.fromkeys([base, base.translate(VARIANT), short]):
            titles += [t, t + " (野球)", t + " (投手)", t + " (内野手)", t + " (外野手)", t + " (捕手)"]
        role = "投手" if kind == "pitcher" else "野手"
        j = api("ja.wikipedia.org", action="query", list="search", srsearch=f"{short} プロ野球 {role}", srlimit="8", srprop="")
        titles += [x["title"] for x in j.get("query", {}).get("search", []) if short[:2] in x["title"] or short.translate(VARIANT)[:2] in x["title"].translate(VARIANT)]
        cand[i] = list(dict.fromkeys(titles))
        if n % 50 == 0: print("検索", n, flush=True)
    titles = sorted({t for ts in cand.values() for t in ts})
    print("候補のページ名", len(titles), flush=True)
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
    json.dump(out, open("tools/wiki/years_more.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__": main()
