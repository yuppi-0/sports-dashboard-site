"""pool.py で集めたページを、年度別成績の表がまだない選手に結びつけて years_matched.json.gz に足す。
名前の一致が必須。生年月日が違うものは除き、球団と年が重なることを確かめる(数字の食い違いでは落とさない)。
候補が1つに絞れないときは入れない。使い方: python tools/wiki/match_pool.py pool.json.gz"""
import collections, gzip, json, re, sys, unicodedata
sys.path.insert(0, "tools/wiki")
from parse_years import H, NPB, MLB, PIT, BAT, rows, merge, innings, load_json, current

MATCHED = "tools/wiki/years_matched.json.gz"
ALIAS = {"ARI": "AZ", "OAK": "ATH", "CHW": "CWS", "SDP": "SD", "SFG": "SF", "TBR": "TB", "KCR": "KC", "WSN": "WSH", "WAS": "WSH", "横浜": "DeNA", "ダイエー": "ソフトバンク", "大阪近鉄": "近鉄", "FLA": "MIA", "ANA": "LAA"}
team = lambda t: ALIAS.get(t, t)
base = lambda t: re.sub(r"\s*[（(].*?[）)]", "", t or "").strip()

def latin(s):
    s = unicodedata.normalize("NFKD", base(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s))

def kana(s): return re.sub(r"[\s・･.．]", "", unicodedata.normalize("NFKC", s or "")).replace("髙", "高").replace("﨑", "崎")

def main():
    pool = load_json(sys.argv[1]); m = load_json(MATCHED)
    ja = json.load(open(H + "names_mlb.json", encoding="utf-8"))
    by_en, by_ja, by_part = (collections.defaultdict(set) for _ in range(3))
    for t, v in pool.items():
        if v.get("en"): by_en[latin(v["en"])].add(t)
        by_ja[kana(base(t))].add(t)
        for part in re.split(r"[・･]", base(t)): by_part[kana(part)].add(t)
    why = collections.Counter()
    for lg, home in (("npb", NPB), ("mlb", MLB)):
        for kind in ("pitcher", "batter"):
            pit = kind == "pitcher"; wy = json.load(open(H + f"wy_{lg}_{kind}.json", encoding="utf-8"))
            for p in json.load(open(H + f"{lg}_{kind}.json", encoding="utf-8"))["players"]:
                if any(not r.get("own") for r in wy.get(p["id"], {}).get("rows", [])): continue
                short = None      # 登録名が姓だけのとき(頭文字があれば控える)
                if lg == "mlb":
                    names = by_en.get(latin(p["name"]), set()) | (by_ja.get(kana(ja[p["id"]]), set()) if p["id"] in ja else set())
                else:
                    n = unicodedata.normalize("NFKC", p["name"]).strip(); first = re.match(r"^([A-Z])\.\s*(.+)$", n)
                    names = set(by_ja.get(kana(n), set()))
                    if not names and (first or not re.search(r"[ 　]", n)):
                        short = (first[1] if first else None, kana(first[2] if first else n)); names = {t for t in by_part.get(short[1], set()) if kana(re.split(r"[・･]", base(t))[-1]) == short[1]}
                if not names: why[(lg, kind, "同じ名前のページがない")] += 1; continue
                local = {s["y"]: s for s in p["seasons"]}; found = []
                for t in names:
                    v = pool[t]
                    born = bool(v.get("born") and p.get("bd"))
                    if born and v["born"] != p["bd"]: continue
                    if short and short[0] and v.get("en") and not latin(v["en"]).startswith(short[0].lower()): continue
                    by = collections.defaultdict(list)
                    for r in rows(v["text"], PIT if pit else BAT):
                        if r["t"] in home and not r["total"]: by[r["y"]].append(r)
                    if not by: continue
                    overlap = near = 0
                    for y, s in local.items():
                        if y not in by or team(s.get("t")) not in {team(r["t"]) for r in by[y]}: continue
                        overlap += 1; w = merge(by[y], pit)[1]
                        a, b = (innings(w.get("ip")), s.get("ip")) if pit else (w.get("pa"), s.get("pa"))
                        near += a is not None and b is not None and abs(a - b) <= max(3, b * .2)
                    if not overlap and not (born and not short): continue
                    if short and not born and not near: continue      # 姓だけの一致は、成績の近い年も必要
                    found.append(((born, overlap, near), t))
                found.sort(reverse=True)
                if not found: why[(lg, kind, "名前は同じでも、球団と年が合う表がない")] += 1; continue
                if len(found) > 1 and found[0][0] == found[1][0]: why[(lg, kind, "同じ名前の候補を絞れない")] += 1; continue
                t = found[0][1]
                m[lg][kind + ":" + p["id"]] = {"title": t, "born": pool[t]["born"], "text": pool[t]["text"]}; why[(lg, kind, "追加")] += 1
    with gzip.open(MATCHED, "wt", encoding="utf-8") as f: json.dump(m, f, ensure_ascii=False, separators=(",", ":"))
    for k, v in sorted(why.items()): print(*k, v)

if __name__ == "__main__": main()
