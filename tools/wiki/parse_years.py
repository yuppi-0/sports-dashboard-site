"""years.py で取った「年度別成績」の表を、選手まとめの年度別成績 docs/baseball/data/hub/wy_{リーグ}_{投手|野手}.json にする。
画面の年度別成績は、このWikipedia(日本語版、CC BY-SA 4.0)の値だけを使う。
使い方: python tools/wiki/parse_years.py tools/wiki/years_matched.json.gz  (取り直したときは years_raw.json と、検索で集めた years_more.json などを続けて渡す)"""
import gzip, json, os, re, sys, unicodedata

H = "docs/baseball/data/hub/"
NPB = {"巨人", "阪神", "中日", "DeNA", "横浜", "広島", "ヤクルト", "ソフトバンク", "ダイエー", "日本ハム", "ロッテ", "楽天", "西武", "オリックス", "近鉄", "大阪近鉄", "大洋", "南海", "阪急"}
MLB = set("ATH OAK ATL AZ ARI BAL BOS CHC CIN CLE COL CWS CHW DET HOU KC KCR LAA LAD MIA FLA MIL MIN NYM NYY PHI PIT SD SDP SEA SF SFG STL TB TBR TEX TOR WSH WSN MON ANA".split())
# 表の列(年度・球団より後ろ)。投手は24列、打者は23列
PIT = "g gs cg sho nbb w l s hld wpct bf ip h hr bb ibb hbp so wp bk r er era whip".split()
BAT = "g pa ab r h d2 d3 hr tb rbi sb cs sh sf bb ibb hbp so gdp avg obp slg ops".split()

def clean(line):
    line = re.sub(r"\{\{(?:[Bb]y2|[Bb]y|[Mm]lby|[Nn]pby)\|(\d{4})[^{}]*\}\}", r"\1", line)
    for _ in range(3): line = re.sub(r"\{\{[^{}]*\}\}", "", line)
    return line.replace("'''", "").replace("''", "")

def number(s):
    s = s.split("|")[-1].strip()
    s = re.sub(r"<[^>]+>|[,*†‡\s]", "", s)
    if re.fullmatch(r"-?\d+", s): return int(s)
    if re.fullmatch(r"-?\d*\.\d+", s): return float(s)
    return None

def innings(v):      # 156.1 は 156回1/3
    if v is None: return None
    w = int(v); f = round((v - w) * 10)
    return w + f / 3

def team_name(head):
    m = re.search(r"\[\[([^\]|]+)(?:\|([^\]]*))?\]\]", head)
    if not m: return None
    return re.sub(r"<[^>]+>|\s", "", m[2] or m[1])

# 名前が変わった球団は、表では「横浜DeNA」「ダイエーソフトバンク」「OAKATH」のように続けて書かれるので、年に合う名前にする
RENAMED = {"大洋横浜": ((1992, "大洋"), (9999, "横浜")), "横浜DeNA": ((2011, "横浜"), (9999, "DeNA")), "大洋横浜DeNA": ((1992, "大洋"), (2011, "横浜"), (9999, "DeNA")),
           "南海ダイエー": ((1988, "南海"), (9999, "ダイエー")), "ダイエーソフトバンク": ((2004, "ダイエー"), (9999, "ソフトバンク")), "南海ダイエーソフトバンク": ((1988, "南海"), (2004, "ダイエー"), (9999, "ソフトバンク")),
           "阪急オリックス": ((1988, "阪急"), (9999, "オリックス")), "OAKATH": ((2024, "OAK"), (9999, "ATH")), "FLAMIA": ((2011, "FLA"), (9999, "MIA")), "ANALAA": ((2004, "ANA"), (9999, "LAA")), "MONWSH": ((2004, "MON"), (9999, "WSH"))}
def current(team, year):
    for until, name in RENAMED.get(team, ()):
        if year <= until: return name
    return team

def tables(text):
    for m in re.finditer(r"\{\|.*?\n\s*\|\}", text, re.S): yield m[0]

def rows(text, cols):
    n = len(cols); out = []
    for t in tables(text):
        # 投手成績の表と打撃成績の表を取り違えない(投手の表は列が多いので、後ろの列だけ読むと打撃成績に見えてしまう)
        head = re.sub(r"<[^>]+>|\s", "", t)
        pitching = "投手成績" in head or ("打撃成績" not in head and "防御率" in head)
        if pitching != (cols is PIT): continue
        year = team = None
        for chunk in re.split(r"\n\s*\|-[^\n]*", clean(t))[1:]:
            if re.search(r"^\s*!", chunk, re.M): continue      # 通算の行・見出し
            lines = chunk.split("\n")
            vi = next((i for i, x in enumerate(lines) if x.count("||") >= n - 3), None)
            if vi is None: continue
            cells = lines[vi].lstrip("|").split("||")
            head = "\n".join(lines[:vi])
            if len(cells) > n: head += "\n" + "||".join(cells[:-n]); cells = cells[-n:]
            if len(cells) != n: continue
            total = bool(re.search(r"(^|\|)\s*計\s*($|\n|\|\|)", head))
            link_free = re.sub(r"\[\[[^\]|]*\|", "[[", head)
            y = re.search(r"(?<![\d#])((?:19|20)\d\d)(?!\d)", link_free)
            tm = team_name(head)
            if y: year = int(y[1])
            if tm: team = tm
            if year is None: continue
            v = {k: number(c) for k, c in zip(cols, cells)}
            if v.get("g") is None: continue
            out.append({"y": year, "t": current(team, year), "total": total, "v": v})
    return out

def merge(items, pit):
    """同じ年に複数の球団の行があるときは、1行にまとめる"""
    if len(items) == 1: return items[0]["t"], items[0]["v"]
    tot = [x for x in items if x["total"]]
    parts = [x for x in items if not x["total"]]
    teams = "・".join(dict.fromkeys(x["t"] for x in parts if x["t"]))
    if tot: return teams, tot[0]["v"]
    v = {}
    for k in (PIT if pit else BAT):
        a = [x["v"].get(k) for x in parts if x["v"].get(k) is not None]
        v[k] = sum(a) if a else None
    if pit:
        ip = sum(innings(x["v"]["ip"]) or 0 for x in parts); w = int(ip + 1e-6); v["ip"] = w + round((ip - w) * 3) / 10
        v["era"] = round(v["er"] * 9 / ip, 2) if ip and v.get("er") is not None else None
    else:
        ab, h = v.get("ab") or 0, v.get("h") or 0
        v["avg"] = round(h / ab, 3) if ab else None
        ob = ab + (v.get("bb") or 0) + (v.get("hbp") or 0) + (v.get("sf") or 0)
        v["obp"] = round((h + (v.get("bb") or 0) + (v.get("hbp") or 0)) / ob, 3) if ob else None
        v["slg"] = round((v.get("tb") or 0) / ab, 3) if ab else None
        v["ops"] = round(v["obp"] + v["slg"], 3) if v["obp"] is not None and v["slg"] is not None else None
    return teams, v

def record(y, team, v, pit):
    pct = lambda a, b: round(a / b * 100, 1) if a is not None and b else None
    if pit:
        ip = innings(v.get("ip")); k, bb = pct(v.get("so"), v.get("bf")), pct(v.get("bb"), v.get("bf"))
        r = {"y": y, "t": team, "g": v.get("g"), "w": v.get("w"), "l": v.get("l"), "s": v.get("s"), "hld": v.get("hld"), "ip": None if ip is None else round(ip, 1), "era": v.get("era"),
             "kbb": None if k is None or bb is None else round(k - bb, 1), "k": k, "bb": bb, "so": v.get("so"), "bbn": v.get("bb"), "cg": v.get("cg"), "sho": v.get("sho"),
             "bf": v.get("bf"), "er": v.get("er"), "gs": v.get("gs")}
    else:
        r = {"y": y, "t": team, **{k: v.get(k) for k in ("g", "pa", "ab", "h", "d2", "d3", "hr", "rbi", "sb", "avg", "obp", "slg", "ops", "so", "tb", "hbp", "sf")}, "bbn": v.get("bb"),
             "k": pct(v.get("so"), v.get("pa")), "bb": pct(v.get("bb"), v.get("pa"))}
    return {k: x for k, x in r.items() if x is not None}

CARDS = {"npb": "docs/baseball/data/プロ野球/2026年/1軍/レギュラーシーズン/", "mlb": "docs/baseball/data/MLB/2026年/公式戦/"}

def card_finder(lg, kind):
    base = CARDS[lg] + kind + "_cards_numeric/"
    norm = lambda n: re.sub(r"^h_|[\s_.．]", "", unicodedata.normalize("NFKC", n))
    files = {norm(f[:-8]): f for f in os.listdir(base) if f.endswith(".gz")}
    def find(p):
        f = files.get(norm(p["name"]) if lg == "npb" else norm(p["id"])) or files.get(norm(p["id"]))
        return json.load(gzip.open(base + f, "rt", encoding="utf-8")) if f else {}
    return find

def own_2026(p, card, pit):
    """Wikipediaに2026年の行がないときの、手元の集計の行(own=1)。通算の計算に使う数も、分かる分を足す"""
    s = p["seasons"][-1]
    if s["y"] != 2026: return None
    r = {k: v for k, v in s.items() if v is not None and k not in ("war", "gb", "sw", "r", "pos")}
    if pit:
        r.setdefault("g", card.get("games"))
        r.setdefault("so", card.get("k")); r.setdefault("bbn", card.get("bb"))
        if r.get("era") is not None and r.get("ip") is not None: r["er"] = round(r["era"] * innings_of(r["ip"]) / 9)
        if r.get("so") and r.get("k"): r["bf"] = round(r["so"] / r["k"] * 100)
    else:
        for k, src in (("g", "games"), ("h", "h"), ("ab", "ab"), ("so", "k"), ("bbn", "bb")):
            r.setdefault(k, card.get(src))
        if r.get("ab") is None and r.get("h") is not None and r.get("avg"): r["ab"] = round(r["h"] / r["avg"])
        if r.get("ab") and r.get("slg") is not None: r["tb"] = round(r["slg"] * r["ab"])
    r = {k: v for k, v in r.items() if v is not None}
    r["own"] = 1
    return r

def innings_of(ip):      # 手元の投球回は小数(.3/.7 = 1/3・2/3)
    return round(ip * 3) / 3

def load_json(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="utf-8") as f: return json.load(f)

def matches(p, x, pit, home):
    """検索で集めた候補のページが、その選手本人かを手元の成績との一致で判定する。一致した年数(本人と言えないときは0)"""
    if x.get("born") and p.get("bd") and x["born"] != p["bd"]: return 0
    born = bool(x.get("born") and x["born"] == p.get("bd"))
    by = {}
    for r in rows(x["text"], PIT if pit else BAT):
        if r["t"] in home: by.setdefault(r["y"], []).append(r)
    same = strong = overlap = 0
    for s in p["seasons"]:
        items = [r for r in by.get(s["y"], []) if not r["total"]]
        if not items: continue
        overlap += 1
        _, v = merge(items, pit)
        if pit:
            ok = v.get("ip") is not None and s.get("ip") is not None and abs((innings(v["ip"]) or 0) - s["ip"]) < 0.2
            two = ok and s.get("era") is not None and v.get("era") is not None and abs(v["era"] - s["era"]) < 0.02 and s["ip"] >= 10
        else:
            ok = s.get("pa") is not None and v.get("pa") == s.get("pa")
            two = ok and v.get("hr") == s.get("hr") and s["pa"] >= 30
        same += ok; strong += two
    if not same or same / overlap < 0.7: return 0
    return same if born or same >= 2 or strong else 0

def main():
    raw = load_json(sys.argv[1])
    extra = [load_json(f) for f in sys.argv[2:]]
    used = {"npb": {}, "mlb": {}}
    awards = json.load(open("tools/wiki/awards.json", encoding="utf-8"))
    for lg in ("npb", "mlb"):
        home = NPB if lg == "npb" else MLB
        for kind in ("pitcher", "batter"):
            pit = kind == "pitcher"; out = {}; players = json.load(open(H + f"{lg}_{kind}.json", encoding="utf-8"))["players"]
            find = card_finder(lg, kind)
            for p in players:
                x = raw[lg].get(kind + ":" + p["id"]) or raw[lg].get(p["id"])      # 投手と野手で同じidの別人がいるときは「kind:id」
                if x and x.get("born") and p.get("bd") and x["born"] != p["bd"]: x = None
                if not x or not any(r["t"] in home for r in rows(x["text"], PIT if pit else BAT)):      # 表がない選手は、検索で集めた候補から探す
                    found = {}
                    for e in extra:
                        for t in e["cand"].get(p["id"], []):
                            n = matches(p, e["pages"][t], pit, home)
                            if n: found[t] = (n, e["pages"][t])
                    best = sorted(found.items(), key=lambda kv: -kv[1][0])
                    if best and (len(best) == 1 or best[0][1][0] > best[1][1][0]): x = dict(best[0][1][1], title=best[0][0])
                if x: used[lg][kind + ":" + p["id"] if used[lg].get(p["id"], x)["title"] != x["title"] else p["id"]] = x
                else: x = {"text": "", "title": None}
                by = {}
                for r in rows(x["text"], PIT if pit else BAT):
                    if r["t"] and (r["t"] in home or (r["total"])): by.setdefault(r["y"], []).append(r)
                recs = []
                for y in sorted(by):
                    items = by[y]
                    if all(i["total"] for i in items): continue
                    team, v = merge(items, pit)
                    recs.append(record(y, team, v, pit))
                for r in recs:      # タイトル欄: 同じWikipediaの受賞歴(このリーグの分)
                    got = [n for y, lgx, n in (awards.get(lg, {}).get(p["id"]) or {}).get("aw", []) if y == r["y"] and lgx == lg.upper()]
                    if got: r["aw"] = got
                if p["seasons"][-1]["y"] == 2026 and not any(r["y"] == 2026 for r in recs):
                    o = own_2026(p, find(p), pit)
                    if o: recs.append(o)
                if recs: out[p["id"]] = {"page": x["title"], "rows": recs, **({"born": x["born"]} if x.get("born") else {})}
            json.dump(out, open(H + f"wy_{lg}_{kind}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            now = [p for p in players if p["seasons"][-1]["y"] == 2026]
            # 手元の値との突き合わせ(2021-2025年)
            same = total = 0
            for p in players:
                w = {r["y"]: r for r in out.get(p["id"], {}).get("rows", [])}
                for s in p["seasons"]:
                    if 2021 <= s["y"] <= 2025 and s["y"] in w and not w[s["y"]].get("own"):
                        total += 1
                        same += (abs(w[s["y"]].get("ip", -9) - (s.get("ip") or 0)) < 0.15) if pit else (w[s["y"]].get("pa") == s.get("pa"))
            print(lg, kind, "表あり", len(out), "/", len(players), "| 2026年出場", len(now), "表あり", sum(p["id"] in out for p in now), "2026年の行あり", sum(any(r["y"] == 2026 for r in out.get(p["id"], {}).get("rows", [])) for p in now), "うち手元の値", sum(any(r.get("own") for r in out.get(p["id"], {}).get("rows", [])) for p in now), f"| 手元と一致 {same}/{total}")
    with gzip.open("tools/wiki/years_matched.json.gz", "wt", encoding="utf-8") as f: json.dump(used, f, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__": main()
